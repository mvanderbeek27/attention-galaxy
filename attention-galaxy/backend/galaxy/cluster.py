"""Streaming topics (M2): online assignment, periodic discovery, merge and retire.

How it works (docs/schemas.md section 3 is the wire contract):
- Every embedded item is compared with the live topics' centroids. It joins the most similar
  topic if that similarity clears the topic's own join threshold and the item shares one of the
  topic's anchor words (or is very close, anchor_free_sim); otherwise it waits in the
  unassigned buffer (sent to the view as c = -1, "dust").
- Anchor words are what make a topic a subject rather than a mood or a language: words that at
  least anchor_share of its items use and that are anchor_lift times more common there than in
  recent text of the same script. A candidate becomes a topic only if anchor_cover of its items
  carry one. Anchors are also the label. Wikipedia edits count only their article title.
- Every `discover_interval` seconds the unassigned buffer is clustered (PCA to a few dozen
  dimensions, then HDBSCAN). Each dense group becomes a new topic, unless most of it would
  qualify for an existing topic, in which case it is absorbed there.
- A topic's join threshold is a low percentile of its founding members' similarity to their
  centroid, so tight topics stay tight and loose ones accept looser matches. This also makes
  the thresholds independent of which embedding model is used.
- Two topics merge when most of the smaller one's recent items would qualify for the bigger.
- Topics retire when they have decayed below a floor and been idle for a while. Their slot is
  reused only after `slot_cooldown_s`, so the view can fade the old topic out first.

Discovery is split into prepare_discovery (state -> job, on the event loop), run_discovery_job
(pure compute, safe in a worker thread) and apply_discovery (job + result -> state, on the loop).
"""
from __future__ import annotations

import logging
import math
import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from sklearn.cluster import HDBSCAN
from sklearn.decomposition import PCA

from .schema import Item
from .text import item_terms, script_of

log = logging.getLogger("galaxy.cluster")

HALF_LIFE_S = 1800.0
RATE_WINDOW_S = 60.0
RECENT_ITEMS = 300      # token sets kept per topic for keyword labels
RESERVOIR = 64          # recent member vectors kept per topic for merge tests
RADIUS = 100.0
BACKGROUND_ITEMS = 20000
MAX_ANCHORS = 8
KEPT_SAMPLES = 8
SENT_SAMPLES = 3
SRC_CODE = {"bluesky": "b", "wikipedia": "w"}


@dataclass
class TopicParams:
    k_max: int = 64
    # warm-up: the first discovery runs after warm_items, or warm_seconds with >= warm_min items
    warm_items: int = 1500
    warm_seconds: float = 60.0
    warm_min: int = 300
    discover_interval: float = 30.0
    buffer_max: int = 4000          # unassigned items kept for discovery
    buffer_age_s: float = 900.0
    min_topic_size: int = 12        # HDBSCAN min_cluster_size
    min_samples: int = 5
    # "leaf" over-segments a little and the merge pass joins duplicates; "eom" (HDBSCAN's default)
    # prefers big clusters and was seen joining two clearly separate subjects into one topic.
    selection: str = "leaf"
    # Second detector for what HDBSCAN leaves as noise: HDBSCAN reports nothing when the buffer is
    # one dense group among scattered chatter, which is exactly a newly breaking subject. Items
    # are linked when their similarity is at least (median live-topic threshold) ** novel_power
    # (member-to-member similarity is roughly the square of member-to-centroid similarity);
    # linked groups of min_topic_size or more core items become candidates.
    novel_power: float = 2.0
    # Subtract the mean embedding (fitted once on the warm-up buffer, then frozen) and re-normalize.
    # Static embeddings (model2vec) share a common direction: the average post has cosine ~0.3 with
    # the mean vector, so a topic made of generic chatter gets a centroid near that direction and
    # swallows everything once thresholds loosen. Centering removes that attractor.
    center: bool = True
    reduce_dims: int = 24
    # Tuned for potion (model2vec) with centering on, on the recorded hours 17 and 19 (bench/topic_eval.py).
    # The floor is what keeps topics tight: without it, topics are born tight and then go loose as
    # weakly similar posts join (pct 5 alone: 63% of topic mass in topics with cohesion < 0.5).
    threshold_pct: float = 5.0      # join threshold = this percentile of founders' similarity
    assign_floor: float = 0.45      # never accept a join below this similarity
    min_cohesion: float = 0.55      # reject candidate topics whose mean similarity is lower
    # Adaptive guard against topics made of chatter: a candidate's cohesion (mean similarity of its
    # members to its centroid) must reach the median live topic's join threshold; with no topics
    # yet (warm-up), it must reach warm_cohesion_ratio x the round's median candidate cohesion.
    warm_cohesion_ratio: float = 0.85
    merge_share: float = 0.6
    merge_interval: float = 10.0
    retire_size: float = 3.0
    retire_idle_s: float = 600.0
    fading_idle_s: float = 300.0
    slot_cooldown_s: float = 30.0
    new_state_s: float = 60.0
    layout_interval: float = 10.0
    lr_min: float = 0.01            # centroid learning-rate floor, so old topics can still drift
    anchor_share: float = 0.25
    anchor_lift: float = 15.0
    anchor_cover: float = 0.6
    anchor_free_sim: float = 0.75


class _Entry:
    """One unassigned item waiting in the discovery buffer."""
    __slots__ = ("item", "vec", "t", "taken", "terms")

    def __init__(self, item: Item, vec: np.ndarray, t: float, terms: frozenset):
        self.item, self.vec, self.t, self.taken, self.terms = item, vec, t, False, terms


class _Background:
    def __init__(self, cap: int = BACKGROUND_ITEMS):
        self.cap = cap
        self.docs: deque[tuple[frozenset, frozenset]] = deque()
        self.df: Counter = Counter()
        self.script_docs: Counter = Counter()

    def add(self, terms: frozenset) -> None:
        scripts = frozenset(script_of(w) for w in terms)
        self.docs.append((terms, scripts))
        self.df.update(terms)
        self.script_docs.update(scripts)
        if len(self.docs) > self.cap:
            old, old_scripts = self.docs.popleft()
            _decrement(self.df, old)
            _decrement(self.script_docs, old_scripts)

    def share(self, w: str) -> float:
        return (self.df.get(w, 0) + 1) / (self.script_docs.get(script_of(w), 0) + 1)


def _decrement(counter: Counter, keys: frozenset) -> None:
    for k in keys:
        c = counter[k] - 1
        if c > 0:
            counter[k] = c
        else:
            del counter[k]


def find_anchors(term_sets: list[frozenset], bg: _Background, min_share: float,
                 min_lift: float) -> tuple[list[str], float]:
    n = len(term_sets)
    if not n:
        return [], 0.0
    df: Counter = Counter()
    for s in term_sets:
        df.update(s)
    scored = []
    for w, c in df.items():
        share = c / n
        if share < min_share:
            continue
        lift = share / bg.share(w)
        if lift >= min_lift and lift > 1.0:
            scored.append((share * math.log(lift), w))
    scored.sort(key=lambda x: (-x[0], x[1]))
    anchors = [w for _, w in scored[:MAX_ANCHORS]]
    if not anchors:
        return [], 0.0
    keys = set(anchors)
    cover = sum(1 for s in term_sets if not keys.isdisjoint(s)) / n
    return anchors, cover


class _Topic:
    __slots__ = ("id", "slot", "born", "centroid", "n", "threshold", "size", "t_size", "stamps",
                 "recent", "samples", "vecs", "vec_terms", "last_t", "anchors", "anchor_set")

    def __init__(self, tid: int, slot: int, born: float, centroid: np.ndarray, threshold: float):
        self.id, self.slot, self.born = tid, slot, born
        self.centroid = centroid
        self.threshold = threshold
        self.n = 0
        self.size = 0.0
        self.t_size = born
        self.stamps: deque[float] = deque()
        self.recent: deque[tuple[str, frozenset]] = deque(maxlen=RECENT_ITEMS)
        self.samples: deque[str] = deque(maxlen=KEPT_SAMPLES)
        self.vecs: deque[np.ndarray] = deque(maxlen=RESERVOIR)
        self.vec_terms: deque[frozenset] = deque(maxlen=RESERVOIR)
        self.last_t = born
        self.anchors: list[str] = []
        self.anchor_set: frozenset = frozenset()

    def set_anchors(self, anchors: list[str]) -> None:
        self.anchors = anchors
        self.anchor_set = frozenset(anchors)

    def term_sets(self) -> list[frozenset]:
        return [s for _, s in self.recent]

    def decayed_size(self, now: float) -> float:
        return self.size * 0.5 ** (max(now - self.t_size, 0.0) / HALF_LIFE_S)

    def add(self, item: Item, vec: np.ndarray, t: float, lr_min: float, learn: bool = True,
            terms: Optional[frozenset] = None) -> None:
        self.size = self.decayed_size(t) + 1.0
        self.t_size = max(self.t_size, t)
        self.stamps.append(t)
        terms = item_terms(item) if terms is None else terms
        self.recent.append((SRC_CODE.get(item.source, "b"), terms))
        self.samples.append(item.id)
        self.vecs.append(vec)
        self.vec_terms.append(terms)
        self.last_t = max(self.last_t, t)
        self.n += 1
        if learn:
            lr = max(1.0 / self.n, lr_min)
            c = self.centroid + lr * (vec - self.centroid)
            self.centroid = (c / max(float(np.linalg.norm(c)), 1e-9)).astype(np.float32)


@dataclass
class DiscoveryJob:
    entries: list
    X: np.ndarray
    params: TopicParams = field(repr=False, default_factory=TopicParams)
    pair_threshold: Optional[float] = None  # for the novelty pass; None while there are no topics


@dataclass
class Candidate:
    idx: np.ndarray          # row indices into the job's entries
    centroid: np.ndarray
    threshold: float
    cohesion: float


def run_discovery_job(job: DiscoveryJob) -> list[Candidate]:
    """Pure compute (no shared state): dense groups in the unassigned buffer."""
    p, X = job.params, job.X
    n = len(X)
    if n < 2 * p.min_topic_size:
        return []
    dims = min(p.reduce_dims, n - 1, X.shape[1])
    Z = PCA(n_components=dims, random_state=0).fit_transform(X) if dims < X.shape[1] else X
    labels = HDBSCAN(min_cluster_size=p.min_topic_size, min_samples=p.min_samples,
                     cluster_selection_method=p.selection, copy=True).fit_predict(Z)
    groups = [np.flatnonzero(labels == lab) for lab in set(labels.tolist()) - {-1}]
    if job.pair_threshold is not None:
        rest = np.flatnonzero(labels == -1)
        groups += [rest[g] for g in _linked_groups(X[rest], job.pair_threshold, p)]
    out = [_candidate(X, idx, p) for idx in groups]
    out.sort(key=lambda cand: -len(cand.idx))
    return out


def _candidate(X: np.ndarray, idx: np.ndarray, p: TopicParams) -> Candidate:
    c = X[idx].mean(axis=0)
    c = (c / max(float(np.linalg.norm(c)), 1e-9)).astype(np.float32)
    sims = X[idx] @ c
    return Candidate(idx, c, float(np.percentile(sims, p.threshold_pct)), float(sims.mean()))


def _linked_groups(X: np.ndarray, thr: float, p: TopicParams, block: int = 512) -> list[np.ndarray]:
    """Connected groups of core items (>= min_samples neighbours at similarity >= thr)."""
    n = len(X)
    if n < p.min_topic_size:
        return []
    nbrs: list[np.ndarray] = []
    for s in range(0, n, block):  # blocks keep the similarity matrix small (n up to buffer_max)
        S = X[s:s + block] @ X.T
        for r in range(S.shape[0]):
            S[r, s + r] = -1.0
            nbrs.append(np.flatnonzero(S[r] >= thr))
    core = np.array([len(nb) >= p.min_samples for nb in nbrs])
    parent = np.arange(n)

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a in np.flatnonzero(core):
        for b in nbrs[a]:
            if core[b]:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb
    comps: dict[int, list[int]] = {}
    for a in np.flatnonzero(core):
        comps.setdefault(find(a), []).append(int(a))
    return [np.array(m) for m in comps.values() if len(m) >= p.min_topic_size]


class Clusterer:
    def __init__(self, params: Optional[TopicParams] = None):
        self.p = params or TopicParams()
        self.slots: list[Optional[_Topic]] = [None] * self.p.k_max
        self._slot_free_since = [-math.inf] * self.p.k_max
        self._next_id = 1
        self.buffer: deque[_Entry] = deque(maxlen=self.p.buffer_max)
        self._warm_start: Optional[float] = None
        self._warm_seen = 0
        self._has_topics = False
        self._last_discovery = -math.inf
        self._last_merge = -math.inf
        self._events: list[dict] = []
        self._outcomes: deque[tuple[float, bool]] = deque()  # (t, assigned) for unassigned_share
        self._pos_by_id: dict[int, np.ndarray] = {}
        self._basis_by_id: dict[int, np.ndarray] = {}
        self._pos_scale: Optional[float] = None
        self._layout_t = -math.inf
        self._mean: Optional[np.ndarray] = None  # frozen embedding mean (see TopicParams.center)
        self.background = _Background()
        self.last_outcomes: Counter = Counter()

    # ---- state --------------------------------------------------------------
    @property
    def warming(self) -> bool:
        return not self._has_topics

    def topics(self) -> list[_Topic]:
        return [t for t in self.slots if t is not None]

    def warm_progress(self, now: Optional[float] = None) -> float:
        if not self.warming:
            return 1.0
        if self._warm_start is None:
            return 0.0
        now = time.time() if now is None else now
        by_items = self._warm_seen / self.p.warm_items
        by_time = (now - self._warm_start) / self.p.warm_seconds if self._warm_seen >= self.p.warm_min else 0.0
        return float(min(0.99, max(by_items, by_time)))

    def unassigned_share(self, now: Optional[float] = None) -> float:
        now = time.time() if now is None else now
        while self._outcomes and self._outcomes[0][0] < now - RATE_WINDOW_S:
            self._outcomes.popleft()
        if not self._outcomes:
            return 0.0
        return round(sum(1 for _, a in self._outcomes if not a) / len(self._outcomes), 3)

    def drain_events(self) -> list[dict]:
        ev, self._events = self._events, []
        return ev

    # ---- online assignment --------------------------------------------------
    def add(self, items: list[Item], vecs: np.ndarray, now: Optional[float] = None) -> Optional[list[int]]:
        """Assign a batch. Returns slots (-1 = unassigned), or None while warming up."""
        now = time.time() if now is None else now
        vecs = self._centered(np.asarray(vecs, dtype=np.float32))
        terms = [item_terms(it) for it in items]
        if self.warming:
            if self._warm_start is None:
                self._warm_start = now
            self._warm_seen += len(items)
            for it, v, ts in zip(items, vecs, terms):
                self.buffer.append(_Entry(it, v, now, ts))
                self.background.add(ts)
            return None
        if not items:
            return []
        alive = self.topics()
        out = []
        if alive:
            ok, sims = self._qualifies(alive, vecs, terms)
            best = np.where(ok, sims, -np.inf).argmax(axis=1)
            has = ok[np.arange(len(items)), best]
        else:
            best = np.zeros(len(items), dtype=int)
            has = np.zeros(len(items), dtype=bool)
        for i, (it, v, ts) in enumerate(zip(items, vecs, terms)):
            if has[i]:
                t = alive[int(best[i])]
                t.add(it, v, now, self.p.lr_min, terms=ts)
                out.append(t.slot)
            else:
                self.buffer.append(_Entry(it, v, now, ts))
                self.background.add(ts)
                out.append(-1)
            self._outcomes.append((now, bool(has[i])))
        return out

    def _qualifies(self, topics: list[_Topic], vecs: np.ndarray,
                   terms: list[frozenset]) -> tuple[np.ndarray, np.ndarray]:
        C = np.stack([t.centroid for t in topics])
        thr = np.array([max(t.threshold, self.p.assign_floor) for t in topics], dtype=np.float32)
        sims = vecs @ C.T
        ok = sims >= thr[None, :]
        if self.p.anchor_cover > 0:
            for i, j in zip(*np.nonzero(ok & (sims < self.p.anchor_free_sim))):
                ok[i, j] = not topics[j].anchor_set.isdisjoint(terms[i])
        return ok, sims

    def _centered(self, vecs: np.ndarray) -> np.ndarray:
        if self._mean is None:
            return vecs
        y = vecs - self._mean
        return (y / np.maximum(np.linalg.norm(y, axis=-1, keepdims=True), 1e-9)).astype(np.float32)

    def _fit_center(self) -> None:
        """Freeze the mean of the warm-up buffer and move the buffered vectors into centered space."""
        if not self.p.center or self._mean is not None or not self.buffer:
            return
        self._mean = np.stack([e.vec for e in self.buffer]).mean(axis=0).astype(np.float32)
        Y = self._centered(np.stack([e.vec for e in self.buffer]))
        for e, y in zip(self.buffer, Y):
            e.vec = y

    # ---- discovery ----------------------------------------------------------
    def discovery_due(self, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        if self.warming:
            if self._warm_start is None:
                return False
            if self._warm_seen < self.p.warm_min:
                return False
            first = self._last_discovery == -math.inf
            ready = self._warm_seen >= self.p.warm_items or now - self._warm_start >= self.p.warm_seconds
            # if a warm-up discovery found nothing, retry on the normal interval
            return ready and (first or now - self._last_discovery >= self.p.discover_interval)
        return now - self._last_discovery >= self.p.discover_interval

    def prepare_discovery(self, now: Optional[float] = None) -> Optional[DiscoveryJob]:
        now = time.time() if now is None else now
        self._fit_center()
        self._last_discovery = now
        while self.buffer and (self.buffer[0].taken or self.buffer[0].t < now - self.p.buffer_age_s):
            self.buffer.popleft()
        entries = [e for e in self.buffer if not e.taken]
        if len(entries) < 2 * self.p.min_topic_size:
            return None
        alive = self.topics()
        pair = None
        if alive:
            med = float(np.median([max(t.threshold, self.p.assign_floor) for t in alive]))
            pair = max(med, 0.0) ** self.p.novel_power
        return DiscoveryJob(entries, np.stack([e.vec for e in entries]), self.p, pair)

    def apply_discovery(self, job: DiscoveryJob, cands: list[Candidate], now: Optional[float] = None) -> int:
        """Turn candidates into topics (or absorb them). Returns the number of topics born."""
        now = time.time() if now is None else now
        born = 0
        made_room = False
        floor = self._cohesion_floor(cands)
        outcomes = self.last_outcomes = Counter()
        for cand in cands:
            members = [job.entries[i] for i in cand.idx if not job.entries[i].taken]
            if len(members) < self.p.min_topic_size:
                outcomes["small"] += 1
                continue
            if cand.cohesion < floor:
                outcomes["loose"] += 1
                continue
            M = np.stack([e.vec for e in members])
            target, fits = self._absorber(M, [e.terms for e in members])
            if target is not None:
                for e, fit in zip(members, fits):
                    if fit:
                        target.add(e.item, e.vec, e.t, self.p.lr_min, terms=e.terms)
                        e.taken = True
                outcomes["absorbed"] += 1
                continue
            anchors, cover = self._anchors([e.terms for e in members])
            if self.p.anchor_cover > 0:
                if cover < self.p.anchor_cover:
                    outcomes["no_shared_words"] += 1
                    continue
                members = [e for e in members if not set(anchors).isdisjoint(e.terms)]
                if len(members) < self.p.min_topic_size:
                    outcomes["small"] += 1
                    continue
                cand = _candidate(np.stack([e.vec for e in members]), np.arange(len(members)), self.p)
            slot = self._free_slot(now)
            if slot is None:
                if not made_room:
                    self._retire_smallest(now, below=len(members))
                    made_room = True
                outcomes["no_slot"] += 1
                continue  # members stay in the buffer for the next round
            t = _Topic(self._next_id, slot, now, cand.centroid,
                       max(cand.threshold, self.p.assign_floor))
            self._next_id += 1
            t.set_anchors(anchors)
            for e in sorted(members, key=lambda e: e.t):
                t.add(e.item, e.vec, e.t, self.p.lr_min, learn=False, terms=e.terms)
                e.taken = True
            self.slots[slot] = t
            self._events.append({"type": "born", "c": slot, "id": t.id})
            outcomes["born"] += 1
            born += 1
        self.buffer = deque((e for e in self.buffer if not e.taken), maxlen=self.p.buffer_max)
        if born:
            if self.warming:
                log.info("first topics formed: %d", born)
            self._has_topics = True
            self.update_layout(now, force=True)
        return born

    def _cohesion_floor(self, cands: list[Candidate]) -> float:
        alive = self.topics()
        if alive:
            ref = float(np.median([max(t.threshold, self.p.assign_floor) for t in alive]))
        elif cands:
            ref = self.p.warm_cohesion_ratio * float(np.median([c.cohesion for c in cands]))
        else:
            ref = 0.0
        return max(self.p.min_cohesion, ref)

    def discover(self, now: Optional[float] = None) -> int:
        """Synchronous prepare + run + apply (tests, offline evaluation)."""
        now = time.time() if now is None else now
        job = self.prepare_discovery(now)
        if job is None:
            return 0
        return self.apply_discovery(job, run_discovery_job(job), now)

    def _absorber(self, M: np.ndarray, terms: list[frozenset]) -> tuple[Optional[_Topic], np.ndarray]:
        """The existing topic most of these items would join, if any, and which of them fit it."""
        alive = self.topics()
        if not alive:
            return None, np.zeros(len(M), dtype=bool)
        ok, _ = self._qualifies(alive, M, terms)
        share = ok.mean(axis=0)
        j = int(share.argmax())
        if share[j] < self.p.merge_share:
            return None, np.zeros(len(M), dtype=bool)
        return alive[j], ok[:, j]

    def _free_slot(self, now: float) -> Optional[int]:
        for s, t in enumerate(self.slots):
            if t is None and now - self._slot_free_since[s] >= self.p.slot_cooldown_s:
                return s
        return None

    def _retire(self, t: _Topic, now: float, event: dict) -> None:
        self.slots[t.slot] = None
        self._slot_free_since[t.slot] = now
        self._pos_by_id.pop(t.id, None)
        self._basis_by_id.pop(t.id, None)
        self._events.append(event)

    def _retire_smallest(self, now: float, below: float) -> None:
        alive = self.topics()
        if len(alive) < self.p.k_max:
            return  # a slot is only cooling down; it frees itself soon
        t = min(alive, key=lambda t: t.decayed_size(now))
        if t.decayed_size(now) < below:
            self._retire(t, now, {"type": "retired", "c": t.slot, "id": t.id})

    # ---- maintenance: merge, retire -----------------------------------------
    def maintain(self, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        for t in self.topics():
            if t.decayed_size(now) < self.p.retire_size and now - t.last_t > self.p.retire_idle_s:
                self._retire(t, now, {"type": "retired", "c": t.slot, "id": t.id})
        if now - self._last_merge >= self.p.merge_interval:
            self._last_merge = now
            self._refresh_anchors()
            if self._merge_pass(now):
                self.update_layout(now, force=True)

    def _anchors(self, term_sets: list[frozenset]) -> tuple[list[str], float]:
        return find_anchors(term_sets, self.background, self.p.anchor_share, self.p.anchor_lift)

    def _refresh_anchors(self) -> None:
        if self.p.anchor_cover <= 0:
            return
        for t in self.topics():
            anchors, _ = self._anchors(t.term_sets())
            if anchors:
                t.set_anchors(anchors)

    def _merge_pass(self, now: float) -> bool:
        alive = self.topics()
        if len(alive) < 2:
            return False
        merged = False
        C = np.stack([t.centroid for t in alive])
        S = C @ C.T
        np.fill_diagonal(S, -np.inf)
        gone: set[int] = set()
        floor = min(max(t.threshold, self.p.assign_floor) for t in alive)
        for i, j in zip(*np.unravel_index(np.argsort(-S, axis=None), S.shape)):
            if S[i, j] == -np.inf or i >= j:
                continue
            a, b = alive[i], alive[j]
            if a.id in gone or b.id in gone:
                continue
            big, small = (a, b) if a.decayed_size(now) >= b.decayed_size(now) else (b, a)
            if S[i, j] < floor:
                break  # sorted: no later pair can clear any topic's threshold
            if S[i, j] < max(big.threshold, self.p.assign_floor):
                continue
            if not small.vecs:
                continue
            vecs = np.stack(small.vecs)
            share = float(self._qualifies([big], vecs, list(small.vec_terms))[0][:, 0].mean())
            if share < self.p.merge_share:
                continue
            self._absorb(big, small, now)
            gone.add(small.id)
            merged = True
        return merged

    def _absorb(self, big: _Topic, small: _Topic, now: float) -> None:
        w_big, w_small = max(big.n, 1), max(small.n, 1)
        c = big.centroid * w_big + small.centroid * w_small
        big.centroid = (c / max(float(np.linalg.norm(c)), 1e-9)).astype(np.float32)
        big.size = big.decayed_size(now) + small.decayed_size(now)
        big.t_size = now
        big.n += small.n
        big.stamps = deque(sorted([*big.stamps, *small.stamps]))
        big.recent.extend(small.recent)
        big.vecs.extend(small.vecs)
        big.vec_terms.extend(small.vec_terms)
        big.last_t = max(big.last_t, small.last_t)
        if self.p.anchor_cover > 0:
            anchors, _ = self._anchors(big.term_sets())
            big.set_anchors(anchors or big.anchors)
        self._retire(small, now, {"type": "merged", "c": small.slot, "id": small.id, "into": big.slot,
                                  "into_id": big.id})

    # ---- layout -------------------------------------------------------------
    def update_layout(self, now: float, force: bool = False) -> None:
        if not force and now - self._layout_t < self.p.layout_interval:
            return
        alive = self.topics()
        self._layout_t = now
        if not alive:
            return
        m = len(alive)
        pos = np.zeros((m, 3))
        n_comp = min(3, m - 1)
        if n_comp > 0:
            C = np.stack([t.centroid for t in alive]).astype(np.float64)
            pos[:, :n_comp] = PCA(n_components=n_comp, random_state=0).fit_transform(C)
            # Whiten: PCA's first axis dominates, which flattens the galaxy into a line.
            pos = pos / np.maximum(pos.std(axis=0, keepdims=True), 1e-9)
            pos[:, n_comp:] = 0.0
        # Keep the layout stable: rotate/flip to best match the previous layout on the topics
        # both share (orthogonal Procrustes), which fixes sign flips and axis swaps.
        common = [i for i, t in enumerate(alive) if t.id in self._basis_by_id]
        if len(common) >= 3:
            prev = np.stack([self._basis_by_id[alive[i].id] for i in common])
            u, _, vt = np.linalg.svd(pos[common].T @ prev)
            pos = pos @ (u @ vt)
        self._basis_by_id = {t.id: pos[i].copy() for i, t in enumerate(alive)}
        # Scale by a typical distance, not the farthest, so one outlier can't squeeze the rest
        # into the middle; then soft-clamp outliers to stay inside RADIUS.
        r = np.linalg.norm(pos, axis=1)
        typical = float(np.percentile(r, 80)) if m >= 2 else 0.0
        if typical > 1e-9:
            scale = 0.6 * RADIUS / typical
            self._pos_scale = scale if self._pos_scale is None else 0.5 * self._pos_scale + 0.5 * scale
        scaled = pos * (self._pos_scale or 1.0)
        r_scaled = np.maximum(np.linalg.norm(scaled, axis=1, keepdims=True), 1e-9)
        final = scaled * (RADIUS * np.tanh(r_scaled / RADIUS) / r_scaled)
        self._pos_by_id = {t.id: final[i] for i, t in enumerate(alive)}

    # ---- snapshot -----------------------------------------------------------
    def _state(self, t: _Topic, now: float) -> str:
        if now - t.born < self.p.new_state_s:
            return "new"
        if now - t.last_t > self.p.fading_idle_s or t.decayed_size(now) < 2 * self.p.retire_size:
            return "fading"
        return "live"

    def snapshot(self, now: Optional[float] = None) -> list[dict]:
        now = time.time() if now is None else now
        self.update_layout(now)
        alive = self.topics()
        out = []
        cutoff = now - RATE_WINDOW_S
        for t in alive:
            while t.stamps and t.stamps[0] < cutoff:
                t.stamps.popleft()
            n = len(t.recent)
            mix = Counter(s for s, _ in t.recent)
            label = t.anchors[:3] or find_anchors(t.term_sets(), self.background, 2 / max(n, 2), 1.0)[0][:3]
            pos = self._pos_by_id.get(t.id, np.zeros(3))
            out.append({
                "c": t.slot,
                "id": t.id,
                "born": round(t.born, 3),
                "state": self._state(t, now),
                "pos": [round(float(v), 2) for v in pos],
                "size": round(t.decayed_size(now), 2),
                "rate": float(len(t.stamps)),
                "label": label,
                "samples": list(t.samples)[-SENT_SAMPLES:],
                "mix": {"b": round(mix["b"] / n, 3) if n else 0.0,
                        "w": round(mix["w"] / n, 3) if n else 0.0},
            })
        return out
