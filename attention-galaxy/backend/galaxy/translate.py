"""On-demand translation of non-English text to English (CPU, CTranslate2 int8, Marian opus-mt).

Measured cost (bench/translate_bench.py, 2 threads, nice 10): ~0.1 CPU-s per post, ~200-300 MB RSS per
loaded model. That is far too much to translate every incoming post (~12 non-English posts/s) but
fine for "translate what a person is looking at": the ~3 sample posts of a selected topic, or a few
label keywords. Call it from the API layer only for those, never from the ingest path.

    tr = Translator()                      # loads nothing
    tr.translate(["Hola mundo"], ["es"])   # -> ["Hello world"]; loads opus-mt-es-en on first use

Rules:
- English (en, en-US, ...) or empty text -> None.
- A dedicated model is used if its language is in DEDICATED and cached locally.
- Otherwise the multilingual catch-all (opus-mt-mul-en) is used, but only for scripts it handles
  acceptably (Latin/Cyrillic/Arabic...). It hallucinates on CJK/Hangul, so those return None
  unless the dedicated model is cached.
- Missing lang (about 11% of Bluesky posts): catch-all, except for CJK/Hangul text, which returns None.
- Output equal to the input (names, URLs, text that was already English) -> None.
- Models are never downloaded here (local_files_only); `python -m galaxy.translate --fetch es de ja ko mul`
  downloads them into the Hugging Face cache (~150 MB each).
- translate() is serialized (one at a time) and blocks 0.1-0.5 s, seconds on a cold model load: call it from a thread (run_in_executor), not the event loop.
"""
from __future__ import annotations

import gc
import os
import re
import threading
import time
from collections import OrderedDict
from typing import Optional

os.environ.setdefault("OMP_NUM_THREADS", "2")

REPO = "gaudi/opus-mt-{}-en-ctranslate2"
DEDICATED = frozenset({"de", "es", "ja", "ko", "fr", "nl", "tr", "ar", "it", "ru", "pl", "uk", "id", "zh", "sv", "fi", "hu", "cs", "vi", "he"})
MUL = "mul"
MAX_CHARS = 300          # longer posts are cut before translating (cost grows with length)
MAX_BATCH = 8
_CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯฀-๿]")  # kana, han, hangul, thai
_URL_ONLY = re.compile(r"^\s*https?://\S*\s*$")


def _norm_lang(lang: Optional[str]) -> Optional[str]:
    if not lang:
        return None
    return lang.lower().replace("_", "-").split("-")[0] or None


class _Model:
    def __init__(self, code: str, path: str, intra_threads: int):
        import ctranslate2
        import sentencepiece as spm
        self.code = code
        self.src = spm.SentencePieceProcessor(model_file=f"{path}/source.spm")
        self.tgt = spm.SentencePieceProcessor(model_file=f"{path}/target.spm")
        self.ct = ctranslate2.Translator(path, device="cpu", compute_type="int8", inter_threads=1, intra_threads=intra_threads)
        self.last_used = time.monotonic()
        self.lock = threading.Lock()

    def run(self, texts: list[str]) -> list[str]:
        out: list[str] = []
        for i in range(0, len(texts), MAX_BATCH):
            chunk = texts[i:i + MAX_BATCH]
            src = [self.src.encode(t[:MAX_CHARS], out_type=str) + ["</s>"] for t in chunk]
            res = self.ct.translate_batch(src, beam_size=1, max_batch_size=MAX_BATCH, max_decoding_length=160,
                                          repetition_penalty=1.1, no_repeat_ngram_size=4)
            out += [self.tgt.decode(r.hypotheses[0]).strip() for r in res]
        self.last_used = time.monotonic()
        return out


class Translator:
    """Lazy, thread-capped, LRU-cached translator. All state is per instance; thread safe."""

    def __init__(self, *, intra_threads: int = 2, max_loaded: int = 2, idle_unload_s: float = 300.0,
                 cache_size: int = 4096, allow_download: bool = False):
        self.intra_threads = intra_threads
        self.max_loaded = max_loaded
        self.idle_unload_s = idle_unload_s
        self.cache_size = cache_size
        self.allow_download = allow_download
        self._models: dict[str, _Model] = {}
        self._missing: set[str] = set()      # codes whose model is not cached locally
        self._cache: OrderedDict[tuple[str, str], Optional[str]] = OrderedDict()
        self._lock = threading.Lock()        # guards _models, _missing, _cache
        self._run_lock = threading.Lock()    # one translation at a time: caps total threads and avoids load/evict races

    # ---- public -------------------------------------------------------------------------------
    def translate(self, texts: list[str], langs: list[Optional[str]]) -> list[Optional[str]]:
        """English translation per text, or None (English, empty, unsupported, or unchanged)."""
        if len(texts) != len(langs):
            raise ValueError("texts and langs must have the same length")
        results: list[Optional[str]] = [None] * len(texts)
        todo: dict[str, list[int]] = {}      # model code -> indices to translate
        for i, (text, lang) in enumerate(zip(texts, langs)):
            code = self._route(text, _norm_lang(lang))
            if code is None:
                continue
            key = (code, text)
            with self._lock:
                if key in self._cache:
                    self._cache.move_to_end(key)
                    results[i] = self._cache[key]
                    continue
            todo.setdefault(code, []).append(i)

        for code, idxs in todo.items():
            uniq = list(dict.fromkeys(texts[i] for i in idxs))
            try:
                with self._run_lock:
                    model = self._get_model(code)
                    if model is None:
                        continue
                    with model.lock:
                        outs = model.run(uniq)
            except Exception:  # load/run failure: skip this language, keep the rest
                with self._lock:
                    self._missing.add(code)
                continue
            by_text = {t: (o if o and o.strip() != t.strip() else None) for t, o in zip(uniq, outs)}
            with self._lock:
                for t, o in by_text.items():
                    self._cache[(code, t)] = o
                    self._cache.move_to_end((code, t))
                while len(self._cache) > self.cache_size:
                    self._cache.popitem(last=False)
            for i in idxs:
                results[i] = by_text[texts[i]]
        self.unload_idle()
        return results

    def unload_idle(self, now: Optional[float] = None) -> int:
        """Drop models idle longer than idle_unload_s, then the least recently used above max_loaded."""
        now = time.monotonic() if now is None else now
        dropped = 0
        with self._lock:
            for code, m in list(self._models.items()):
                if now - m.last_used > self.idle_unload_s and not m.lock.locked():
                    del self._models[code]
                    dropped += 1
            while len(self._models) > self.max_loaded:
                oldest = min((m for m in self._models.values() if not m.lock.locked()), key=lambda m: m.last_used, default=None)
                if oldest is None:
                    break
                del self._models[oldest.code]
                dropped += 1
        if dropped:
            gc.collect()
        return dropped

    def loaded(self) -> list[str]:
        with self._lock:
            return sorted(self._models)

    # ---- internals ----------------------------------------------------------------------------
    def _route(self, text: str, lang: Optional[str]) -> Optional[str]:
        """Which model handles this text, or None to skip."""
        if lang == "en" or not text or not text.strip() or _URL_ONLY.match(text):
            return None
        cjk = bool(_CJK.search(text))
        if lang in DEDICATED and self._available(lang):
            return lang
        if cjk:
            return None                       # catch-all hallucinates on CJK/Hangul
        if lang in ("ja", "ko", "zh", "th"):
            return None
        return MUL if self._available(MUL) else None

    def _available(self, code: str) -> bool:
        with self._lock:
            if code in self._models:
                return True
            if code in self._missing:
                return False
        if self._path(code) is None:
            with self._lock:
                self._missing.add(code)
            return False
        return True

    def _path(self, code: str) -> Optional[str]:
        try:
            from huggingface_hub import snapshot_download
            return snapshot_download(REPO.format(code), local_files_only=not self.allow_download)
        except Exception:
            return None

    def _get_model(self, code: str) -> Optional[_Model]:
        with self._lock:
            m = self._models.get(code)
            if m:
                m.last_used = time.monotonic()
                return m
        path = self._path(code)
        if path is None:
            return None
        self.unload_idle()
        with self._lock:
            # make room before loading: ~200-300 MB each
            while self._models and len(self._models) >= self.max_loaded:
                victim = min(self._models.values(), key=lambda x: x.last_used)
                del self._models[victim.code]
        gc.collect()
        m = _Model(code, path, self.intra_threads)
        with self._lock:
            self._models[code] = m
        return m


_default: Optional[Translator] = None
_default_lock = threading.Lock()


def get_translator() -> Translator:
    """Process-wide shared instance (still loads nothing until the first translate call)."""
    global _default
    with _default_lock:
        if _default is None:
            _default = Translator()
        return _default


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--fetch":
        from huggingface_hub import snapshot_download
        for c in sys.argv[2:]:
            print(snapshot_download(REPO.format(c)))
    else:
        print(__doc__)
