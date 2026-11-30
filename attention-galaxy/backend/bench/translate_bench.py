"""Translation feasibility bench (CPU only, int8 CTranslate2).

Subcommands (run from backend/, always under `nice -n 10`, one at a time):

  mix   [hours...]            language mix of recorded Bluesky hours + non-English posts/s
  run   ENGINE LANG [-n N]    translate N real posts of LANG with ENGINE in THIS process and
                              print one JSON line: load time, posts/s, peak RSS, samples.
                              ENGINE = opus:<xx> (opus-mt-<xx>-en) | opus:mul | nllb
  micro ENGINE LANG           latency of a 3-post click and of single-word label translation
  all                         the whole matrix, one fresh subprocess per cell (so peak RSS
                              is per engine, not cumulative)

Models come from the HF cache (HF_HOME defaults to ~/.cache/huggingface, never /tmp):
  gaudi/opus-mt-<xx>-en-ctranslate2         (Marian, CT2; weights quantized to int8 on load)
  JustFrederik/nllb-200-distilled-600M-ct2-int8
Hard caps: intra_threads=2, OMP_NUM_THREADS=2, inter_threads=1.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import resource
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")

RAW = Path(os.environ.get("GALAXY_RAW", Path(__file__).resolve().parents[2] / "data" / "raw"))
OPUS_REPO = "gaudi/opus-mt-{}-en-ctranslate2"
NLLB_REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"
NLLB_CODES = {
    "ja": "jpn_Jpan", "ko": "kor_Hang", "pt": "por_Latn", "es": "spa_Latn", "de": "deu_Latn",
    "fr": "fra_Latn", "nl": "nld_Latn", "tr": "tur_Latn", "ar": "arb_Arab", "it": "ita_Latn",
    "ru": "rus_Cyrl", "id": "ind_Latn", "ne": "npi_Deva", "hi": "hin_Deva", "zh": "zho_Hans",
    "th": "tha_Thai", "pl": "pol_Latn", "uk": "ukr_Cyrl", "fa": "pes_Arab", "vi": "vie_Latn",
}
MAX_CHARS = 300


def load_hour(hour: str) -> list[dict]:
    import zstandard
    p = RAW / "bluesky" / f"{hour}.ndjson.zst"
    out = []
    with open(p, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True) as r:
        buf = b""
        while chunk := r.read(1 << 20):
            buf += chunk
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                if ln.strip():
                    d = json.loads(ln)
                    if d.get("kind") != "delete":
                        out.append(d)
    return out


def cmd_mix(hours: list[str]) -> None:
    for h in hours:
        its = load_hour(h)
        n = len(its)
        span = max(i["ts_ingest"] for i in its) - min(i["ts_ingest"] for i in its)
        c = Counter((i.get("lang") or "None") for i in its)
        en = sum(k for l, k in c.items() if l.split("-")[0] == "en")
        none = c.get("None", 0)
        non_en = n - en - none
        print(f"{h}: {n} bluesky posts over {span:.0f}s ({n/span:.1f}/s)")
        print(f"  English (en, en-*): {100*en/n:.1f}%   lang missing: {100*none/n:.1f}%   labelled non-English: {100*non_en/n:.1f}%")
        print(f"  labelled non-English: {non_en/span:.1f}/s   + unlabelled: {none/span:.1f}/s")
        for l, k in [x for x in c.most_common() if x[0] != "None" and x[0].split("-")[0] != "en"][:10]:
            print(f"    {l:6s} {k:6d}  {100*k/n:4.1f}% of all posts  {k/span:.2f}/s")
        lens = [len(i["text"]) for i in its if (i.get("lang") or "x").split("-")[0] not in ("en", "x")]
        print(f"  median chars of non-English posts: {statistics.median(lens):.0f}")


SAMPLE_CACHE = Path.home() / ".cache" / "galaxy-translate" / "samples.json"
SAMPLE_LANGS = ("ja", "pt", "es", "de", "ko", "fr")


def build_samples(per_lang: int = 200, seed: int = 7) -> dict[str, list[str]]:
    """Pick real posts per language once and cache them, so bench children stay small (RSS is honest)."""
    items = load_hour("2026-11-30T19")
    out = {}
    for lang in SAMPLE_LANGS:
        texts = [i["text"].strip().replace("\n", " ") for i in items if i.get("lang") == lang]
        texts = [t[:MAX_CHARS] for t in texts if 25 <= len(t) <= 600 and "http" not in t[:20]]
        random.Random(seed).shuffle(texts)
        out[lang] = texts[:per_lang]
    SAMPLE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    SAMPLE_CACHE.write_text(json.dumps(out, ensure_ascii=False))
    return out


def sample_posts(lang: str, n: int) -> list[str]:
    if not SAMPLE_CACHE.exists():
        build_samples()
    return json.loads(SAMPLE_CACHE.read_text())[lang][:n]


def rss_now_mb() -> float:
    with open("/proc/self/status") as f:
        for ln in f:
            if ln.startswith("VmRSS:"):
                return int(ln.split()[1]) / 1024
    return 0.0


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class Engine:
    def __init__(self, name: str, lang: str):
        import ctranslate2
        import sentencepiece as spm
        from huggingface_hub import snapshot_download
        self.name, self.lang = name, lang
        if name == "nllb":
            d = snapshot_download(NLLB_REPO)
            self.sp = spm.SentencePieceProcessor(model_file=f"{d}/sentencepiece.bpe.model")
            self.src_prefix = [NLLB_CODES[lang]]
            self.target_prefix = [["eng_Latn"]]
            self.tgt_sp = self.sp
        else:
            code = name.split(":")[1]
            d = snapshot_download(OPUS_REPO.format(code))
            self.sp = spm.SentencePieceProcessor(model_file=f"{d}/source.spm")
            self.tgt_sp = spm.SentencePieceProcessor(model_file=f"{d}/target.spm")
            self.src_prefix = []
            self.target_prefix = None
        self.tr = ctranslate2.Translator(d, device="cpu", compute_type="int8", inter_threads=1, intra_threads=2)

    def translate(self, texts: list[str], beam: int = 1, batch: int = 8) -> list[str]:
        src = [self.src_prefix + self.sp.encode(t, out_type=str) + ["</s>"] for t in texts]
        tp = self.target_prefix * len(texts) if self.target_prefix else None
        res = self.tr.translate_batch(src, target_prefix=tp, beam_size=beam, max_batch_size=batch,
                                      max_decoding_length=160, repetition_penalty=1.1, no_repeat_ngram_size=4)
        out = []
        for r in res:
            toks = r.hypotheses[0]
            if self.target_prefix:
                toks = toks[1:]
            out.append(self.tgt_sp.decode(toks))
        return out


def cmd_run(engine: str, lang: str, n: int, beams: list[int]) -> dict:
    posts = sample_posts(lang, n)
    rss0 = rss_mb()
    t0 = time.perf_counter()
    eng = Engine(engine, lang)
    eng.translate(posts[:2])  # warm-up
    load_s = time.perf_counter() - t0
    res = {"engine": engine, "lang": lang, "n": len(posts), "load_s": round(load_s, 2),
           "rss_before_mb": round(rss0), "mean_chars": round(statistics.mean(map(len, posts)))}
    for b in beams:
        t = time.perf_counter()
        c = time.process_time()
        outs = eng.translate(posts, beam=b)
        wall = time.perf_counter() - t
        res[f"beam{b}"] = {"posts_per_s": round(len(posts) / wall, 2), "cpu_s_per_post": round((time.process_time() - c) / len(posts), 3)}
        if b == beams[-1]:
            res["samples"] = list(zip(posts[:5], outs[:5]))
    res["peak_rss_mb"] = round(rss_mb())
    res["rss_after_mb"] = round(rss_now_mb())
    return res


def cmd_micro(engine: str, lang: str) -> dict:
    """What strategies (b)/(c) cost: latency of a 3-post click and of single-word label translation."""
    posts = sample_posts(lang, 60)
    rss0 = rss_now_mb()
    eng = Engine(engine, lang)
    rss_loaded = rss_now_mb()
    eng.translate(posts[:2])
    rss_warm = rss_now_mb()
    out = {"engine": engine, "lang": lang, "rss_before": round(rss0), "rss_loaded": round(rss_loaded), "rss_warm": round(rss_warm)}
    # the detail panel: 3 sample posts at once, repeated on fresh posts
    c, t = time.process_time(), time.perf_counter()
    for k in range(0, 45, 3):
        eng.translate(posts[k:k + 3], beam=1, batch=3)
    n = 15
    out["click3_cpu_s"] = round((time.process_time() - c) / n, 3)
    out["click3_wall_s"] = round((time.perf_counter() - t) / n, 3)
    # labels: single words taken from the same posts
    words = sorted({w for p in posts for w in p.replace(",", " ").split() if w.isalpha() and 3 <= len(w) <= 14})[:80]
    c, t = time.process_time(), time.perf_counter()
    batch = []
    for k in range(0, len(words), 20):
        batch += eng.translate(words[k:k + 20], beam=1, batch=20)
    out["word_cpu_s"] = round((time.process_time() - c) / len(words), 4)
    out["word_wall_s"] = round((time.perf_counter() - t) / len(words), 4)
    out["word_samples"] = list(zip(words[:12], batch[:12]))
    out["peak_rss_mb"] = round(rss_mb())
    out["rss_after_mb"] = round(rss_now_mb())
    return out


# (engine, lang) cells; opus:xx only exists for languages whose model is cached.
MATRIX = [
    ("opus:ja", "ja"), ("opus:ko", "ko"), ("opus:es", "es"), ("opus:de", "de"),
    ("opus:mul", "ja"), ("opus:mul", "ko"), ("opus:mul", "pt"), ("opus:mul", "es"), ("opus:mul", "de"),
    ("nllb", "ja"), ("nllb", "ko"), ("nllb", "pt"), ("nllb", "es"), ("nllb", "de"),
]


def cmd_all(n: int) -> None:
    for eng, lang in MATRIX:
        r = subprocess.run(["nice", "-n", "10", sys.executable, "-m", "bench.translate_bench", "run", eng, lang, "-n", str(n)],
                           capture_output=True, text=True, timeout=240, cwd=Path(__file__).resolve().parents[1])
        line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else json.dumps({"engine": eng, "lang": lang, "error": r.stderr[-300:]})
        print(line, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mix"); m.add_argument("hours", nargs="*", default=["2026-11-30T17", "2026-11-30T19"])
    r = sub.add_parser("run"); r.add_argument("engine"); r.add_argument("lang"); r.add_argument("-n", type=int, default=40)
    r.add_argument("--beams", type=int, nargs="+", default=[1, 4])
    u = sub.add_parser("micro"); u.add_argument("engine"); u.add_argument("lang")
    a = sub.add_parser("all"); a.add_argument("-n", type=int, default=40)
    args = ap.parse_args()
    if args.cmd == "mix":
        cmd_mix(args.hours)
    elif args.cmd == "run":
        print(json.dumps(cmd_run(args.engine, args.lang, args.n, args.beams), ensure_ascii=False))
    elif args.cmd == "micro":
        print(json.dumps(cmd_micro(args.engine, args.lang), ensure_ascii=False))
    else:
        cmd_all(args.n)


if __name__ == "__main__":
    main()
