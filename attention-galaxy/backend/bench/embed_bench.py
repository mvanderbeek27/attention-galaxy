"""Embedder benchmark on REAL recorded items (never synthetic or repeated text).

Run from attention-galaxy/backend with the shared venv:
    python -m bench.embed_bench --models minilm,potion --rounds 3

Candidates run in separate subprocesses (clean peak-RSS numbers), interleaved round-robin
(minilm, potion, minilm, potion, ...) so that a busy CPU hits them equally. Per candidate it
reports the median over rounds, plus the ratio to the first model listed (the baseline).

Measured: throughput over 64-item batches, peak RSS, simulated queue delay at 60/s and 180/s
(from the measured batch times, see simulate_delay), top-10 neighbour overlap with the baseline,
cross-lingual paraphrase hit rate, and KMeans k=48 cluster keywords.

Caches go to ~/.cache/embed_bench (never /tmp: tmpfs is RAM).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

RAW = Path("/home/max/live-data-project/attention-galaxy/data/raw")
FILES = {"bluesky": RAW / "bluesky/2026-11-30T17.ndjson.zst", "wikipedia": RAW / "wikipedia/2026-11-30T17.ndjson.zst"}
WORK = Path.home() / ".cache/embed_bench"
N_ITEMS, WIKI_SHARE, N_NEIGHBOUR, N_DISTRACT, K = 5000, 0.08, 3000, 500, 48
BATCH = 64
MAX_QUEUE, MAX_WAIT_S = 150, 0.25  # EmbedPipeline defaults

# ~30 paraphrase pairs across en/es/de/fr/pt/ja (a, b).
PAIRS = [
    ("A strong earthquake struck central Chile on Monday morning.", "Un fuerte terremoto sacudió el centro de Chile el lunes por la mañana."),
    ("The central bank raised interest rates by half a point.", "Die Zentralbank hat die Leitzinsen um einen halben Punkt angehoben."),
    ("Heavy rain caused flooding in several towns along the river.", "De fortes pluies ont provoqué des inondations dans plusieurs villes le long de la rivière."),
    ("The national team won the football match two to one.", "A seleção nacional venceu a partida de futebol por dois a um."),
    ("Scientists discovered a new species of frog in the rainforest.", "科学者たちは熱帯雨林で新種のカエルを発見した。"),
    ("The president gave a speech about climate change at the UN.", "El presidente pronunció un discurso sobre el cambio climático en la ONU."),
    ("A new smartphone with a better camera will be released next week.", "Ein neues Smartphone mit besserer Kamera erscheint nächste Woche."),
    ("The museum opens a new exhibition about ancient Egypt.", "Le musée ouvre une nouvelle exposition sur l'Égypte ancienne."),
    ("Thousands of people protested against the new law in the capital.", "Milhares de pessoas protestaram contra a nova lei na capital."),
    ("I love drinking coffee in the morning before work.", "毎朝仕事の前にコーヒーを飲むのが大好きです。"),
    ("The stock market fell sharply after the inflation report.", "La bolsa cayó con fuerza tras el informe de inflación."),
    ("A wildfire is spreading quickly through the forest near the city.", "Ein Waldbrand breitet sich schnell im Wald nahe der Stadt aus."),
    ("The new film won the award for best director at the festival.", "Le nouveau film a remporté le prix du meilleur réalisateur au festival."),
    ("Doctors say the vaccine is safe and effective for children.", "Os médicos dizem que a vacina é segura e eficaz para crianças."),
    ("The train was delayed for two hours because of a technical problem.", "電車は技術的な問題のため2時間遅れた。"),
    ("My cat sleeps all day on the sofa and ignores me.", "Mi gato duerme todo el día en el sofá y me ignora."),
    ("The football club signed a famous striker for a record fee.", "Der Fußballverein hat einen berühmten Stürmer für eine Rekordsumme verpflichtet."),
    ("Police arrested two suspects after the bank robbery.", "La police a arrêté deux suspects après le braquage de la banque."),
    ("The company announced it will lay off ten percent of its workers.", "A empresa anunciou que vai demitir dez por cento dos funcionários."),
    ("A volcano erupted on the island and ash covered the sky.", "火山が島で噴火し、灰が空を覆った。"),
    ("The new software update fixes several security problems.", "La nueva actualización del software corrige varios problemas de seguridad."),
    ("Tomorrow will be sunny with temperatures around twenty degrees.", "Morgen wird es sonnig bei Temperaturen um zwanzig Grad."),
    ("The government plans to build more homes for young families.", "Le gouvernement prévoit de construire plus de logements pour les jeunes familles."),
    ("The singer announced a world tour for next summer.", "A cantora anunciou uma turnê mundial para o próximo verão."),
    ("Students are preparing for the final exams this week.", "学生たちは今週、期末試験の準備をしている。"),
    ("The airline cancelled all flights because of the storm.", "La aerolínea canceló todos los vuelos a causa de la tormenta."),
    ("Researchers developed a battery that charges in five minutes.", "Forscher haben einen Akku entwickelt, der in fünf Minuten geladen ist."),
    ("The recipe calls for flour, eggs, sugar and a little butter.", "La recette demande de la farine, des œufs, du sucre et un peu de beurre."),
    ("The football fans celebrated the victory in the streets all night.", "Os torcedores comemoraram a vitória nas ruas a noite toda."),
    ("The city council approved a plan to ban cars from the old town.", "市議会は旧市街への車の乗り入れを禁止する計画を承認した。"),
]


# ---------------------------------------------------------------- data

def _read_items(path: Path) -> list[dict]:
    import io
    import zstandard

    out = []
    with open(path, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as r:
        for line in io.TextIOWrapper(r, encoding="utf-8"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("kind") != "delete" and (d.get("text") or "").strip():
                out.append(d)
    return out


def build_dataset() -> dict:
    """5,000 real items, ~92% Bluesky / 8% Wikipedia, plus 500 extra Bluesky distractors."""
    WORK.mkdir(parents=True, exist_ok=True)
    cache = WORK / "items.json"
    if cache.exists():
        return json.loads(cache.read_text())
    rng = random.Random(7)
    bsky, wiki = _read_items(FILES["bluesky"]), _read_items(FILES["wikipedia"])
    n_w = min(len(wiki), round(N_ITEMS * WIKI_SHARE))
    n_b = N_ITEMS - n_w
    b = rng.sample(bsky, n_b + N_DISTRACT)
    items = b[:n_b] + rng.sample(wiki, n_w)
    rng.shuffle(items)
    data = {"texts": [d["text"] for d in items], "sources": [d["source"] for d in items],
            "distractors": [d["text"] for d in b[n_b:]], "pool": {"bluesky": len(bsky), "wikipedia": len(wiki)}}
    cache.write_text(json.dumps(data))
    return data


# ---------------------------------------------------------------- worker (one model, one process)

def _rss_mb() -> dict:
    d = {}
    for line in open("/proc/self/status"):
        if line.startswith(("VmRSS", "VmHWM")):
            d[line.split(":")[0]] = int(line.split()[1]) / 1024
    return d


def worker(model: str, rnd: int, threads: int) -> None:
    from galaxy.embed import Embedder, clean_for_embedding

    data = build_dataset()
    texts = [clean_for_embedding(t) for t in data["texts"]]
    pair_texts = [clean_for_embedding(t) for p in PAIRS for t in p]
    distract = [clean_for_embedding(t) for t in data["distractors"]]

    t0 = time.perf_counter()
    emb = Embedder(model=model, threads=threads)
    load_s = time.perf_counter() - t0
    emb.embed(texts[:BATCH])  # warm-up (allocator, ONNX arena)
    rss_loaded = _rss_mb()["VmRSS"]

    batch_times, vecs = [], []
    t0 = time.perf_counter()
    for s in range(0, len(texts), BATCH):
        b = texts[s:s + BATCH]
        t1 = time.perf_counter()
        vecs.append(emb.embed(b))
        batch_times.append((len(b), time.perf_counter() - t1))
    total = time.perf_counter() - t0
    rss = _rss_mb()
    out = {"model": model, "round": rnd, "dim": emb.dim, "load_s": load_s, "items_per_s": len(texts) / total,
           "batch_times": batch_times, "rss_loaded_mb": rss_loaded, "rss_mb": rss["VmRSS"], "peak_rss_mb": rss["VmHWM"]}
    if rnd == 0:  # vectors for the quality checks do not depend on timing: save once per model
        np.save(WORK / f"{model}_items.npy", np.vstack(vecs))
        np.save(WORK / f"{model}_pairs.npy", emb.embed(pair_texts + distract))
    print("RESULT " + json.dumps(out))


# ---------------------------------------------------------------- analysis

def simulate_delay(batch_times: list, rate: float, duration: float = 60.0, seeds: int = 5) -> dict:
    """Replay the EmbedPipeline queue with Poisson arrivals at `rate`/s, using measured batch times.

    A batch of n items costs n * (a measured batch time / its size), drawn at random from the real batch
    times (so slow long-text batches occur as often as in the data). Batching follows EmbedPipeline: take up
    to 64 once 64 are queued or the oldest has waited 0.25 s; single worker; queue capped at MAX_QUEUE with
    drop-oldest. Delay = embedded time - submission time, over embedded items. Pure arithmetic, no sleeping.
    """
    per_item = [t / n for n, t in batch_times]
    delays, submitted, dropped = [], 0, 0
    for seed in range(seeds):
        rng = random.Random(seed)
        arrivals, t = [], 0.0
        while True:
            t += rng.expovariate(rate)
            if t > duration:
                break
            arrivals.append(t)
        submitted += len(arrivals)
        q: list[float] = []
        i, now = 0, 0.0
        while True:
            if not q:
                if i >= len(arrivals):
                    break
                now = max(now, arrivals[i])
            while True:
                while i < len(arrivals) and arrivals[i] <= now:
                    q.append(arrivals[i])
                    i += 1
                    if len(q) > MAX_QUEUE:
                        q.pop(0)
                        dropped += 1
                deadline = q[0] + MAX_WAIT_S
                if len(q) >= BATCH or now >= deadline:
                    break
                now = min(arrivals[i], deadline) if i < len(arrivals) else deadline
            batch, q = q[:BATCH], q[BATCH:]
            now += len(batch) * rng.choice(per_item)
            delays += [now - a for a in batch]
    d = np.array(delays)
    return {"p50": float(np.percentile(d, 50)), "p95": float(np.percentile(d, 95)), "dropped_pct": 100 * dropped / submitted}


def neighbours(v: np.ndarray, k: int = 10) -> np.ndarray:
    s = v @ v.T
    np.fill_diagonal(s, -2)
    return np.argpartition(-s, k, axis=1)[:, :k]


def nn_overlap(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a[:N_NEIGHBOUR], b[:N_NEIGHBOUR]
    na, nb = neighbours(a), neighbours(b)
    return float(np.mean([len(set(x) & set(y)) / 10 for x, y in zip(na, nb)]))


def cross_lingual(v: np.ndarray) -> tuple[float, float]:
    """Share of the 60 pair texts whose nearest neighbour (among all 60 + 500 real posts) is the partner."""
    s = v @ v.T
    np.fill_diagonal(s, -2)
    nn = s.argmax(axis=1)[:2 * len(PAIRS)]
    hits = [nn[i] == (i ^ 1) for i in range(2 * len(PAIRS))]
    # pairs where both directions hit
    both = [hits[2 * j] and hits[2 * j + 1] for j in range(len(PAIRS))]
    return float(np.mean(hits)), float(np.mean(both))


def cluster_report(v: np.ndarray, texts: list[str], model: str, show: int = 10) -> float:
    from collections import Counter
    from math import log

    from sklearn.cluster import KMeans

    from galaxy.text import tokenize

    labels = KMeans(K, n_init=3, random_state=0).fit_predict(v)
    toks = [set(tokenize(t)) for t in texts]
    df = Counter(w for s in toks for w in s)
    n = len(texts)
    members = {c: [i for i in range(n) if labels[i] == c] for c in range(K)}
    rng = random.Random(1)
    print(f"\n  [{model}] KMeans k={K}: top-5 keywords (count x idf) of {show} random clusters")
    cover = []
    for c in sorted(members):
        cnt = Counter(w for i in members[c] for w in toks[i])
        if cnt:
            top = max(cnt, key=lambda w: cnt[w] * log(n / df[w]))
            cover.append(cnt[top] / len(members[c]))
    for c in rng.sample(sorted(members), show):
        cnt = Counter(w for i in members[c] for w in toks[i])
        kw = sorted(cnt, key=lambda w: -cnt[w] * log(n / df[w]))[:5]
        print(f"    c{c:<2} n={len(members[c]):<4} {', '.join(kw)}")
    return float(np.mean(cover))


# ---------------------------------------------------------------- orchestrator

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default="minilm,potion", help="comma list; first is the baseline")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--threads", type=int, default=8, help="ONNX threads for minilm")
    ap.add_argument("--ref2", default="potion-fp32", help="second reference for neighbour overlap")
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    ap.add_argument("--round", type=int, default=0, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.worker:
        return worker(a.worker, a.round, a.threads)

    models = a.models.split(",")
    data = build_dataset()
    print(f"items: {len(data['texts'])} ({data['sources'].count('wikipedia')} wikipedia), pool {data['pool']}, "
          f"load avg {os.getloadavg()}, cpus {os.cpu_count()}")
    res: dict[str, list] = {m: [] for m in models}
    for r in range(a.rounds):
        for m in models:  # interleaved
            p = subprocess.run([sys.executable, "-m", "bench.embed_bench", "--worker", m, "--round", str(r),
                                "--threads", str(a.threads)], capture_output=True, text=True)
            line = next((x for x in p.stdout.splitlines() if x.startswith("RESULT ")), None)
            if not line:
                sys.exit(f"worker {m} failed:\n{p.stderr[-2000:]}")
            res[m].append(json.loads(line[7:]))
            x = res[m][-1]
            print(f"round {r} {m:<8} {x['items_per_s']:7.1f} items/s  peak RSS {x['peak_rss_mb']:6.0f} MB  "
                  f"load {x['load_s']:.1f}s  loadavg {os.getloadavg()[0]:.1f}", flush=True)

    vec = {m: np.load(WORK / f"{m}_items.npy") for m in models}
    pairv = {m: np.load(WORK / f"{m}_pairs.npy") for m in models}
    base = models[0]
    ref2 = a.ref2 if a.ref2 in models else None
    rows = []
    for m in models:
        runs = res[m]
        times = [bt for x in runs for bt in x["batch_times"]]
        d60, d180 = simulate_delay(times, 60), simulate_delay(times, 180)
        hit, both = cross_lingual(pairv[m])
        rows.append({"model": m, "dim": runs[0]["dim"], "ips": statistics.median(x["items_per_s"] for x in runs),
                     "ips_all": [round(x["items_per_s"], 1) for x in runs],
                     "rss": statistics.median(x["rss_mb"] for x in runs), "peak": max(x["peak_rss_mb"] for x in runs),
                     "p95_60": d60["p95"], "p50_60": d60["p50"], "drop60": d60["dropped_pct"],
                     "p95_180": d180["p95"], "p50_180": d180["p50"], "drop180": d180["dropped_pct"],
                     "nn": nn_overlap(vec[m], vec[base]), "nn2": nn_overlap(vec[m], vec[ref2]) if ref2 else None, "hit": hit, "both": both})
    b0 = rows[0]["ips"]
    print("\n| model | dim | items/s (median; rounds) | x base | RSS MB (peak) | delay @60/s p50/p95 s (drop%) |"
          " delay @180/s p50/p95 s (drop%) | top-10 NN overlap vs base | vs ref2 | cross-lingual hit (both dirs) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['model']} | {r['dim']} | {r['ips']:.0f} ({r['ips_all']}) | {r['ips'] / b0:.1f}x | {r['rss']:.0f} ({r['peak']:.0f}) "
              f"| {r['p50_60']:.2f}/{r['p95_60']:.2f} ({r['drop60']:.1f}) | {r['p50_180']:.2f}/{r['p95_180']:.2f} ({r['drop180']:.1f}) "
              f"| {r['nn']:.2f} | {'-' if r['nn2'] is None else format(r['nn2'], '.2f')} | {r['hit']:.0%} ({r['both']:.0%}) |")
    covs = {m: cluster_report(vec[m], data["texts"], m) for m in models}
    print("\ntop-1 keyword coverage (mean share of a cluster's items containing its best keyword): "
          + ", ".join(f"{m} {c:.2f}" for m, c in covs.items()))


if __name__ == "__main__":
    main()
