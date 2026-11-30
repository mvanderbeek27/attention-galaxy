"""Batched sentence embeddings with a bounded, drop-oldest queue.

Two backends, chosen by `Embedder(model=...)` (benchmarks and reasons: docs/decisions.md, ## Embedder):
  "potion": model2vec static embeddings `minishlab/potion-multilingual-128M` (256-d, ~100 languages).
  "minilm": fastembed ONNX `paraphrase-multilingual-MiniLM-L12-v2` (384-d, int8), the previous default.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Awaitable, Callable

import numpy as np

from .schema import Item

log = logging.getLogger("galaxy.embed")

DEFAULT_MODEL = os.environ.get("GALAXY_EMBEDDER", "potion")  # "minilm": better topics today, ~2 cores
MINILM_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MINILM_CACHE = "/home/max/.cache/fastembed"  # never /tmp (tmpfs = RAM)
POTION_REPO = "minishlab/potion-multilingual-128M"
POTION_CACHE = "/home/max/.cache/model2vec"
MAX_CHARS = 300  # pipeline cut: Bluesky posts are <= 300 chars anyway, this guards long Wikipedia comments
MINILM_MAX_CHARS = 200  # the transformer's cost grows with length, so it gets a tighter cut
MINILM_SUB_BATCH = 16  # texts of similar length per ONNX call: less padding
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MENTION_RE = re.compile(r"@[\w.\-]+")


def clean_for_embedding(text: str, max_chars: int = MAX_CHARS) -> str:
    text = _URL_RE.sub(" ", text)
    text = _MENTION_RE.sub(" ", text)
    text = " ".join(text.split())
    return (text or "empty")[:max_chars]


class Embedder:
    """embed() is synchronous and returns float32, L2-normalized rows of width `dim`."""

    def __init__(self, model: str = DEFAULT_MODEL, cache_dir: str | None = None, threads: int = 2):
        self.model_name = model
        if model in ("potion", "potion-fp32"):
            self._load_potion(cache_dir or POTION_CACHE, int8=model == "potion")
        elif model == "minilm":
            self._load_minilm(cache_dir or MINILM_CACHE, threads)
        else:
            raise ValueError(f"unknown embedding model {model!r} (use 'potion', 'potion-fp32' or 'minilm')")

    def _load_potion(self, cache_dir: str, int8: bool) -> None:
        # Loads through model2vec's Rust backend (model2vec_rs). model2vec's own Python StaticModel keeps
        # a second copy of the 512 MB matrix and peaks near 2.5 GB while loading.
        from huggingface_hub import snapshot_download
        from model2vec_rs import StaticModel

        path = Path(snapshot_download(POTION_REPO, cache_dir=cache_dir,
                                      allow_patterns=["model.safetensors", "tokenizer.json", "config.json"]))
        if not int8:
            self._m = StaticModel.from_pretrained(str(path))
        else:
            # int8 with one global scale (the output is re-normalized, so the scale drops out):
            # 128 MB instead of 512 MB, memory-mapped from a cache file written on first use.
            npy = path / "embeddings_int8.npy"
            if not npy.exists():
                self._write_int8(path / "model.safetensors", npy)
            self._m = StaticModel.from_arrays((path / "tokenizer.json").read_text(), np.load(npy, mmap_mode="r"),
                                              normalize=True)
        self.dim = int(self._m.dim)
        self._encode = self._encode_potion

    @staticmethod
    def _write_int8(src: Path, dst: Path) -> None:
        from safetensors import safe_open

        with safe_open(str(src), "np") as f:
            sl = f.get_slice("embeddings")
            rows, dim = sl.get_shape()
            step = 50_000
            scale = max(float(np.abs(sl[r:min(r + step, rows)]).max()) for r in range(0, rows, step)) / 127.0
            out = np.lib.format.open_memmap(f"{dst}.{os.getpid()}.tmp.npy", mode="w+", dtype=np.int8, shape=(rows, dim))
            for r in range(0, rows, step):
                out[r:r + step] = np.clip(np.rint(sl[r:min(r + step, rows)] / scale), -127, 127).astype(np.int8)
            out.flush()
            del out
        os.replace(f"{dst}.{os.getpid()}.tmp.npy", dst)

    def _load_minilm(self, cache_dir: str, threads: int) -> None:
        from fastembed import TextEmbedding

        self._m = TextEmbedding(MINILM_NAME, cache_dir=cache_dir, threads=threads)
        self.dim = 384
        self._encode = self._encode_minilm

    def _encode_potion(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self._m.encode(texts), dtype=np.float32)

    def _encode_minilm(self, texts: list[str]) -> np.ndarray:
        # Sort by length and run small sub-batches: the ONNX model pads every text in a
        # call to the longest one, so one long post would otherwise slow the whole batch ~4x.
        texts = [t[:MINILM_MAX_CHARS] for t in texts]
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        vecs = np.empty((len(texts), self.dim), dtype=np.float32)
        for s in range(0, len(order), MINILM_SUB_BATCH):
            idx = order[s:s + MINILM_SUB_BATCH]
            vecs[idx] = np.asarray(list(self._m.embed([texts[i] for i in idx], batch_size=len(idx))),
                                   dtype=np.float32)
        return vecs

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)
        vecs = self._encode(texts)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / np.maximum(norms, 1e-9)


BatchSink = Callable[[list[Item], np.ndarray], Awaitable[None]]


class EmbedPipeline:
    """Collects items (<= max_batch or max_wait_s), embeds in a worker thread, calls sink.

    The queue is bounded: past `max_queue`, the oldest Bluesky items are dropped
    (Wikipedia items only if no Bluesky items are left).
    """

    # A short queue keeps the view near real time: when the CPU can't keep up, the
    # oldest Bluesky posts are dropped (sampled) instead of piling up as lag.
    def __init__(self, embedder, sink: BatchSink, max_batch: int = 64, max_wait_s: float = 0.1,
                 max_queue: int = 150):
        self.embedder = embedder
        self.sink = sink
        self.max_batch = max_batch
        self.max_wait_s = max_wait_s
        self.max_queue = max_queue
        self._q = {"wikipedia": deque(), "bluesky": deque()}
        self._wake = asyncio.Event()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="embed")
        self.dropped = 0
        self._dropped_logged = 0
        self.embedded = 0
        self._submits: deque[float] = deque()
        self._drops: deque[float] = deque()

    def size(self) -> int:
        return len(self._q["wikipedia"]) + len(self._q["bluesky"])

    def submit(self, item: Item) -> None:
        now = time.monotonic()
        self._submits.append(now)
        self._q["wikipedia" if item.source == "wikipedia" else "bluesky"].append(item)
        while self.size() > self.max_queue:
            (self._q["bluesky"] or self._q["wikipedia"]).popleft()
            self.dropped += 1
            self._drops.append(now)
        self._wake.set()

    def share(self, window_s: float = 10.0) -> float:
        """Fraction of submitted items over the last window that were not dropped."""
        cutoff = time.monotonic() - window_s
        for dq in (self._submits, self._drops):
            while dq and dq[0] < cutoff:
                dq.popleft()
        if not self._submits:
            return 1.0
        return round(1.0 - len(self._drops) / len(self._submits), 3)

    def _take(self) -> list[Item]:
        batch: list[Item] = []
        for name in ("wikipedia", "bluesky"):  # wikipedia is rare: never starve it
            q = self._q[name]
            while q and len(batch) < self.max_batch:
                batch.append(q.popleft())
        return batch

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            while True:
                await self._wake.wait()
                deadline = loop.time() + self.max_wait_s
                while self.size() < self.max_batch and loop.time() < deadline:
                    await asyncio.sleep(0.02)
                batch = self._take()
                if self.size() == 0:
                    self._wake.clear()
                if not batch:
                    continue
                texts = [clean_for_embedding(it.text) for it in batch]
                try:
                    vecs = await loop.run_in_executor(self._executor, self.embedder.embed, texts)
                    self.embedded += len(batch)
                    await self.sink(batch, vecs)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    log.exception("embedding batch of %d failed", len(batch))
                if self.dropped - self._dropped_logged >= 100:
                    log.warning("embed queue overflow: %d items dropped so far", self.dropped)
                    self._dropped_logged = self.dropped
        finally:
            self._executor.shutdown(wait=False, cancel_futures=True)
