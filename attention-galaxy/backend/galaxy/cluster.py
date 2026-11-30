"""Naive M1 streaming clusterer: MiniBatchKMeans + PCA(3) layout."""
from __future__ import annotations

import logging
import math
import time
from collections import Counter, deque
from typing import Optional

import numpy as np
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import PCA

from .schema import Item
from .text import tokenize

log = logging.getLogger("galaxy.cluster")

HALF_LIFE_S = 1800.0
RATE_WINDOW_S = 60.0
RECENT_ITEMS = 300
RADIUS = 100.0
SRC_CODE = {"bluesky": "b", "wikipedia": "w"}


class _Cluster:
    __slots__ = ("size", "t_size", "stamps", "recent", "samples")

    def __init__(self) -> None:
        self.size = 0.0
        self.t_size = 0.0
        self.stamps: deque[float] = deque()
        self.recent: deque[tuple[str, frozenset]] = deque(maxlen=RECENT_ITEMS)
        self.samples: deque[str] = deque(maxlen=3)

    def add(self, item: Item, tokens: frozenset, now: float) -> None:
        self.size = self.size * 0.5 ** ((now - self.t_size) / HALF_LIFE_S) + 1.0
        self.t_size = now
        self.stamps.append(now)
        self.recent.append((SRC_CODE.get(item.source, "b"), tokens))
        self.samples.append(item.id)

    def decayed_size(self, now: float) -> float:
        return self.size * 0.5 ** (max(now - self.t_size, 0.0) / HALF_LIFE_S)


class Clusterer:
    def __init__(self, k: int = 48, warm_items: int = 2000, warm_seconds: float = 60.0,
                 warm_min: int = 200, layout_interval: float = 10.0, seed: int = 0):
        self.k = k
        self.warm_items = warm_items
        self.warm_seconds = warm_seconds
        self.warm_min = warm_min
        self.layout_interval = layout_interval
        self.km: Optional[MiniBatchKMeans] = None
        self.clusters = [_Cluster() for _ in range(k)]
        self._seed = seed
        self._warm_vecs: list[np.ndarray] = []
        self._warm_items: list[Item] = []
        self._warm_start: Optional[float] = None
        self._pos = np.zeros((k, 3), dtype=np.float64)
        self._pos_scale: Optional[float] = None
        self._pos_prev_basis: Optional[np.ndarray] = None
        self._layout_t = 0.0

    @property
    def warming(self) -> bool:
        return self.km is None

    def warm_progress(self, now: Optional[float] = None) -> float:
        if not self.warming:
            return 1.0
        if self._warm_start is None:
            return 0.0
        now = time.time() if now is None else now
        by_items = len(self._warm_items) / self.warm_items
        by_time = (now - self._warm_start) / self.warm_seconds
        return float(min(1.0, max(by_items, by_time)))

    def add(self, items: list[Item], vecs: np.ndarray, now: Optional[float] = None) -> Optional[list[int]]:
        """Assign a batch. Returns cluster indices, or None while still warming up."""
        now = time.time() if now is None else now
        if self.warming:
            if self._warm_start is None:
                self._warm_start = now
            self._warm_items.extend(items)
            self._warm_vecs.append(vecs)
            n = len(self._warm_items)
            if n >= self.warm_items or (n >= self.warm_min and now - self._warm_start >= self.warm_seconds):
                self._fit_initial(now)
            return None
        labels = self.km.predict(vecs)
        self.km.partial_fit(vecs)
        self._register(items, labels, now)
        return [int(c) for c in labels]

    def _fit_initial(self, now: float) -> None:
        X = np.vstack(self._warm_vecs)
        items = self._warm_items
        km = MiniBatchKMeans(n_clusters=self.k, batch_size=512, n_init=1, random_state=self._seed,
                             max_iter=50, reassignment_ratio=0.01)
        km.fit(X)
        self.km = km
        labels = km.predict(X)
        self._register(items, labels, now)
        self._warm_vecs, self._warm_items = [], []
        log.info("clusterer fitted on %d items", len(items))
        self.update_layout(now, force=True)

    def _register(self, items: list[Item], labels, now: float) -> None:
        for it, c in zip(items, labels):
            self.clusters[int(c)].add(it, frozenset(tokenize(it.text)), now)

    # ---- layout -------------------------------------------------------------
    def update_layout(self, now: float, force: bool = False) -> None:
        if self.km is None or (not force and now - self._layout_t < self.layout_interval):
            return
        self._layout_t = now
        centers = self.km.cluster_centers_
        pca = PCA(n_components=3, random_state=0)
        pos = pca.fit_transform(centers)
        if pos.shape[1] < 3:  # degenerate (tiny k)
            pos = np.hstack([pos, np.zeros((pos.shape[0], 3 - pos.shape[1]))])
        # Whiten: PCA's first axis dominates, which flattens the galaxy into a line.
        pos = pos / np.maximum(pos.std(axis=0, keepdims=True), 1e-9)
        # Keep the layout stable: rotate/flip the new axes to best match the previous layout
        # (orthogonal Procrustes), which fixes sign flips and axis swaps between refits.
        if self._pos_prev_basis is not None:
            u, _, vt = np.linalg.svd(pos.T @ self._pos_prev_basis)
            pos = pos @ (u @ vt)
        self._pos_prev_basis = pos.copy()
        # Scale by a typical distance, not the farthest one, so a single outlier cluster can't
        # squeeze the rest into the middle; then soft-clamp outliers to stay inside RADIUS.
        r = np.linalg.norm(pos, axis=1)
        scale = 0.6 * RADIUS / max(float(np.percentile(r, 80)), 1e-9)
        self._pos_scale = scale if self._pos_scale is None else 0.5 * self._pos_scale + 0.5 * scale
        scaled = pos * self._pos_scale
        r_scaled = np.maximum(np.linalg.norm(scaled, axis=1, keepdims=True), 1e-9)
        self._pos = scaled * (RADIUS * np.tanh(r_scaled / RADIUS) / r_scaled)

    # ---- snapshot -----------------------------------------------------------
    def snapshot(self, now: Optional[float] = None) -> list[dict]:
        now = time.time() if now is None else now
        self.update_layout(now)
        # document frequency of every term across all clusters' recent items (for label scoring)
        global_df: Counter = Counter()
        n_docs = 0
        for cl in self.clusters:
            for _, toks in cl.recent:
                global_df.update(toks)
                n_docs += 1
        out = []
        for c, cl in enumerate(self.clusters):
            cutoff = now - RATE_WINDOW_S
            while cl.stamps and cl.stamps[0] < cutoff:
                cl.stamps.popleft()
            n = len(cl.recent)
            mix = Counter(s for s, _ in cl.recent)
            df: Counter = Counter()
            for _, toks in cl.recent:
                df.update(toks)
            min_df = 2 if n >= 10 else 1
            scored = [(cnt * math.log((n_docs + 1) / (global_df[t] + 1) + 1.0), t)
                      for t, cnt in df.items() if cnt >= min_df]
            scored.sort(key=lambda x: (-x[0], x[1]))
            out.append({
                "c": c,
                "pos": [round(float(v), 2) for v in self._pos[c]],
                "size": round(cl.decayed_size(now), 2),
                "rate": float(len(cl.stamps)),
                "label": [t for _, t in scored[:3]],
                "samples": list(cl.samples),
                "mix": {"b": round(mix["b"] / n, 3) if n else 0.0,
                        "w": round(mix["w"] / n, 3) if n else 0.0},
            })
        return out
