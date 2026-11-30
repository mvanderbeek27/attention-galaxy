"""Batched sentence embeddings (fastembed ONNX) with a bounded, drop-oldest queue."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Awaitable, Callable, Optional

import numpy as np

from .schema import Item

log = logging.getLogger("galaxy.embed")

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE_DIR = "/home/max/.cache/fastembed"  # never /tmp (tmpfs = RAM)
MAX_CHARS = 200
SUB_BATCH = 16  # texts of similar length per ONNX call: less padding
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MENTION_RE = re.compile(r"@[\w.\-]+")


def clean_for_embedding(text: str) -> str:
    text = _URL_RE.sub(" ", text)
    text = _MENTION_RE.sub(" ", text)
    text = " ".join(text.split())
    return (text or "empty")[:MAX_CHARS]


class Embedder:
    """Wraps the fastembed model. embed() is synchronous and returns L2-normalized rows."""

    def __init__(self, model_name: str = MODEL_NAME, cache_dir: str = CACHE_DIR, threads: int = 8):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name, cache_dir=cache_dir, threads=threads)

    def embed(self, texts: list[str]) -> np.ndarray:
        # Sort by length and run small sub-batches: the ONNX model pads every text in a
        # call to the longest one, so one long post would otherwise slow the whole batch ~4x.
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        vecs = np.empty((len(texts), 384), dtype=np.float32)
        for s in range(0, len(order), SUB_BATCH):
            idx = order[s:s + SUB_BATCH]
            out = np.asarray(list(self.model.embed([texts[i] for i in idx], batch_size=len(idx))),
                             dtype=np.float32)
            vecs[idx] = out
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
    def __init__(self, embedder, sink: BatchSink, max_batch: int = 64, max_wait_s: float = 0.25,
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
