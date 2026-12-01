"""Offline topic evaluation on recorded hours (Phase 4).

Replays the raw log at full speed through the same filter -> embed -> topics path as the server,
with simulated time, and prints what a person needs to judge topic quality:
- every 5 min: live topics, unassigned share, births / merges / retirements
- stability: share of assigned items that went to a topic at least 5 min old
- at checkpoints: the top topics by rate with labels, cohesion and sample texts

Usage (from backend/):
  .venv/bin/python -m bench.topic_eval 2026-11-30T19 [more hours] [--set min_topic_size=15 ...]
Embeddings are cached in ~/.cache/galaxy-eval/ (never /tmp: it is RAM on this machine).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter
from dataclasses import fields
from pathlib import Path

import numpy as np
import zstandard

from galaxy.cluster import Clusterer, TopicParams
from galaxy.embed import Embedder
from galaxy.filters import ItemFilter
from galaxy.schema import Item

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
CACHE = Path.home() / ".cache" / "galaxy-eval"


def load_hour(hour: str) -> list[Item]:
    items = []
    for src in ("bluesky", "wikipedia"):
        p = RAW / src / f"{hour}.ndjson.zst"
        if not p.exists():
            continue
        with open(p, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True) as r:
            buf = b""
            while chunk := r.read(1 << 20):
                buf += chunk
                *lines, buf = buf.split(b"\n")
                for ln in lines:
                    if ln.strip():
                        d = json.loads(ln)
                        if d.get("kind") != "delete":
                            items.append(Item(**d))
    items.sort(key=lambda it: it.ts_ingest)
    return items


def embed_cached(emb, items: list[Item], hour: str) -> np.ndarray:
    name = str(getattr(emb, "model_name", type(emb).__name__)).replace("/", "_")
    key = hashlib.md5("\n".join(it.id for it in items).encode()).hexdigest()[:10]
    path = CACHE / name / f"{hour}-{key}.npy"
    if path.exists():
        return np.load(path)
    t0 = time.time()
    out = []
    for s in range(0, len(items), 256):
        out.append(emb.embed([it.text for it in items[s:s + 256]]))
    X = np.vstack(out).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, X)
    print(f"  embedded {len(items)} items in {time.time() - t0:.0f}s -> {path}")
    return X


def cohesion(t) -> float:
    if not t.vecs:
        return float("nan")
    return float((np.stack(t.vecs) @ t.centroid).mean())


def print_missed(cl, top: int = 20) -> None:
    df = Counter()
    entries = [e for e in cl.buffer if not e.taken]
    for e in entries:
        df.update(e.terms)
    n = max(len(entries), 1)
    rows = []
    for w, c in df.items():
        if c >= cl.p.min_topic_size:
            lift = (c / n) / cl.background.share(w)
            if lift >= 1.5:
                rows.append((c * np.log(lift), c, lift, w))
    rows.sort(reverse=True)
    print(f"  --- distinctive words left in the unassigned buffer ({len(entries)} items): count, lift")
    print("   " + "  ".join(f"{w} {c} x{lift:.0f}" for _, c, lift, w in rows[:top]))


def evaluate(hour: str, params: TopicParams, emb, texts_by_id: dict, show: int = 15) -> dict:
    items = load_hour(hour)
    if not items:
        print(f"{hour}: no data")
        return {}
    filt = ItemFilter()
    kept = [it for it in items if filt.check(it, it.ts_ingest) is None]
    span = items[-1].ts_ingest - items[0].ts_ingest
    print(f"\n=== {hour}: {len(items)} items over {span / 60:.0f} min, {len(kept)} kept after filtering")
    X = embed_cached(emb, kept, hour)
    for it in kept:
        texts_by_id[it.id] = it.text

    cl = Clusterer(params)
    t_start = kept[0].ts_ingest
    i = 0
    next_disc = next_maint = t_start
    window = Counter()
    births = merges = retires = 0
    stable_hits = stable_total = 0
    disc_times = []
    outcome_totals = Counter()
    last_unassigned = float('nan')
    next_report = t_start + 300
    checkpoints = {t_start + span * f for f in (0.33, 0.66, 1.0)}
    while i < len(kept):
        t = kept[i].ts_ingest
        j = i
        while j < len(kept) and kept[j].ts_ingest < t + 0.25 and j - i < 64:
            j += 1
        out = cl.add(kept[i:j], X[i:j], now=t)
        if out is not None:
            by_slot = {tp.slot: tp for tp in cl.topics()}
            for c in out:
                window["unassigned" if c < 0 else "assigned"] += 1
                if c >= 0:
                    stable_total += 1
                    stable_hits += t - by_slot[c].born >= 300
        i = j
        if t >= next_disc and cl.discovery_due(now=t):
            t0 = time.time()
            cl.discover(now=t)
            disc_times.append(time.time() - t0)
            outcome_totals.update(cl.last_outcomes)
            next_disc = t + 1
        if t >= next_maint:
            cl.maintain(now=t)
            next_maint = t + 2
            for e in cl.drain_events():
                births += e["type"] == "born"
                merges += e["type"] == "merged"
                retires += e["type"] == "retired"
        if t >= next_report or i >= len(kept):
            n = window["assigned"] + window["unassigned"]
            print(f"  +{(t - t_start) / 60:4.0f} min  topics {len(cl.topics()):3d}  unassigned "
                  f"{window['unassigned'] / max(n, 1):5.1%}  born {births:3d}  merged {merges:3d}  "
                  f"retired {retires:3d}")
            last_unassigned = window["unassigned"] / max(n, 1)
            window = Counter()
            next_report = t + 300
        for cp in sorted(checkpoints):
            if t >= cp:
                checkpoints.discard(cp)
                snap = sorted(cl.snapshot(now=t), key=lambda s: -s["rate"])[:show]
                by_id = {tp.id: tp for tp in cl.topics()}
                print(f"  --- top topics at +{(t - t_start) / 60:.0f} min (rate/min, size, cohesion, mix b/w)")
                for s in snap:
                    tp = by_id[s["id"]]
                    sample = " | ".join(texts_by_id.get(x, "?")[:60].replace("\n", " ") for x in s["samples"][:2])
                    print(f"   {s['rate']:4.0f} {s['size']:6.0f} {cohesion(tp):.2f} "
                          f"{s['mix']['b']:.1f}/{s['mix']['w']:.1f}  {' · '.join(s['label']) or '-':38.38}  {sample}")
    print("  candidate outcomes:", dict(outcome_totals))
    print_missed(cl)
    final = [(t.size, cohesion(t)) for t in cl.topics() if t.vecs]
    tot = sum(sz for sz, _ in final) or 1.0
    res = {
        "hour": hour,
        # size-weighted mean cohesion of live topics, and the share of topic mass in loose topics
        "wcoh": round(sum(sz * c for sz, c in final) / tot, 3),
        "loose": round(sum(sz for sz, c in final if c < 0.5) / tot, 3),
        "unassigned_last": round(last_unassigned, 3),
        "topics_end": len(cl.topics()),
        "born": births, "merged": merges, "retired": retires,
        "stable_share": round(stable_hits / max(stable_total, 1), 3),
        "discovery_s_p95": round(float(np.percentile(disc_times, 95)), 2) if disc_times else None,
    }
    print("  summary:", res)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("hours", nargs="+")
    ap.add_argument("--set", nargs="*", default=[], help="TopicParams overrides, key=value")
    ap.add_argument("--show", type=int, default=15)
    args = ap.parse_args()
    types = {f.name: f.type for f in fields(TopicParams)}
    kw = {}
    for kv in args.set:
        k, v = kv.split("=", 1)
        kw[k] = v if types[k] in ("str", str) else (int(v) if types[k] in ("int", int) else float(v))
    params = TopicParams(**kw)
    print("params:", params)
    emb = Embedder()
    texts: dict = {}
    for h in args.hours:
        evaluate(h, params, emb, texts, args.show)


if __name__ == "__main__":
    main()
