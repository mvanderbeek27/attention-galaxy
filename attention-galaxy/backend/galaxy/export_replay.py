from __future__ import annotations

import os

_THREADS = os.environ.get("GALAXY_THREADS", "2")
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
             "RAYON_NUM_THREADS", "TOKENIZERS_PARALLELISM"):
    os.environ.setdefault(_var, "false" if _var == "TOKENIZERS_PARALLELISM" else _THREADS)

import argparse  # noqa: E402
import asyncio  # noqa: E402
import gzip  # noqa: E402
import heapq  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import random  # noqa: E402
import types  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Iterator, Optional  # noqa: E402

from . import api, cluster, embed, filters, namer  # noqa: E402
from .embed import Embedder, clean_for_embedding  # noqa: E402
from .namer import TopicNamer, namer_from_env  # noqa: E402
from .rawlog import read_hour  # noqa: E402
from .replay import SOURCES  # noqa: E402
from .schema import Item  # noqa: E402

log = logging.getLogger("galaxy.export")

TICK_S = 0.2
DISCOVERY_EVERY = 5
SNAPSHOT_EVERY = 10
SAMPLE_HOLD_S = 20.0
MAX_TEXT_CHARS = 280
BATCH = 64
EXPORT_NAMES_PER_HOUR = 240


class VirtualClock:
    def __init__(self) -> None:
        self.now = 0.0

    def time(self) -> float:
        return self.now

    monotonic = time


def merged_items(raw_dir: Path, hour: str) -> Iterator[Item]:
    streams = [read_hour(raw_dir, s, hour) for s in SOURCES]
    return heapq.merge(*streams, key=lambda it: it.ts_ingest)


def run_pipeline(raw_dir: Path, hour: str, embedder, keep_every: int,
                 topic_namer: Optional[TopicNamer] = None) -> "Builder":
    clock = VirtualClock()
    for mod in (api, cluster, filters, embed, namer):
        mod.time = types.SimpleNamespace(time=clock.time, monotonic=clock.monotonic)
    random.seed(0)
    hub = api.Hub(api.Config(), [], embedder, "replay", None, topic_namer)
    hub.pipeline.max_queue = 10**9
    builder = Builder(hub, clock, keep_every)
    hub.clients.add(builder)
    items = merged_items(raw_dir, hour)
    nxt = next(items, None)
    if nxt is None:
        raise SystemExit(f"no recorded items for {hour} in {raw_dir}")
    clock.now = nxt.ts_ingest
    tick = 0
    n_in = 0
    while nxt is not None or hub.pipeline.size() or hub.pending:
        tick += 1
        due = clock.now + TICK_S
        while nxt is not None and nxt.ts_ingest <= due:
            clock.now = nxt.ts_ingest
            hub.ingest(nxt)
            n_in += 1
            nxt = next(items, None)
        clock.now = due
        while hub.pipeline.size():
            batch = hub.pipeline._take()
            hub.process_batch(batch, embedder.embed([clean_for_embedding(it.text) for it in batch]))
            hub.pipeline.embedded += len(batch)
        hub.flush_items(clock.now)
        if tick % DISCOVERY_EVERY == 0:
            hub.discovery_tick()
        if tick % SNAPSHOT_EVERY == 0:
            hub.snapshot_tick()
        if tick % 1500 == 0:
            log.info("%d items read, %.0f s of the hour done, %d messages", n_in,
                     clock.now - (builder.start or clock.now), len(builder.body))
    return builder


def _r(v: float, n: int) -> float:
    return round(float(v), n)


class Builder:
    def __init__(self, hub: api.Hub, clock: VirtualClock, keep_every: int):
        self.hub = hub
        self.clock = clock
        self.keep_every = keep_every
        self.start: Optional[float] = None
        self.body: list[str] = []
        self.samples: dict[str, dict] = {}
        self.keys: dict[str, str] = {}
        self.held: dict[int, tuple[float, list[str]]] = {}
        self.item_counter = 0
        self.stats = {"items_in": 0, "items_kept": 0}

    def push(self, text: str) -> bool:
        msg = json.loads(text)
        if self.start is None:
            if msg["type"] != "clusters":
                return True
            self.start = self.clock.now
        ms = int(round((self.clock.now - self.start) * 1000))
        if msg["type"] == "items":
            flat = self.items(msg)
            if flat:
                self.body.append(json.dumps([ms, "i", flat], separators=(",", ":")))
        elif msg["type"] == "clusters":
            self.body.append(json.dumps([ms, "c", self.clusters(msg)], ensure_ascii=False, separators=(",", ":")))
        else:
            self.body.append(json.dumps([ms, "s", self.status(msg)], separators=(",", ":")))
        return True

    def key_for(self, item_id: str) -> Optional[str]:
        k = self.keys.get(item_id)
        if k is not None:
            return k
        it = self.hub.buffer.get(item_id)
        if it is None:
            return None
        k = format(len(self.keys), "x")
        self.keys[item_id] = k
        self.samples[k] = {"s": "b" if it.source == "bluesky" else "w", "x": it.text[:MAX_TEXT_CHARS],
                           "l": it.lang, "u": it.url, "t": int(it.ts_event)}
        return k

    def items(self, msg: dict) -> list[int]:
        flat: list[int] = []
        for it in msg["items"]:
            self.stats["items_in"] += 1
            self.item_counter += 1
            if self.item_counter % self.keep_every:
                continue
            flat += [0 if it["src"] == "b" else 1, it["c"]]
        self.stats["items_kept"] += len(flat) // 2
        return flat

    def clusters(self, msg: dict) -> dict:
        t0 = self.start
        now = self.clock.now
        out = []
        for c in msg["clusters"]:
            held = self.held.get(c["id"])
            if held is None or now - held[0] >= SAMPLE_HOLD_S:
                keys = [k for k in (self.key_for(i) for i in c["samples"]) if k is not None]
                if keys or held is None:
                    held = (now, keys)
                    self.held[c["id"]] = held
            row = {"c": c["c"], "id": c["id"], "born": _r(c["born"] - t0, 1), "state": c["state"],
                   "pos": [_r(v, 2) for v in c["pos"]], "size": _r(c["size"], 1),
                   "rate": _r(c["rate"], 2), "label": c["label"], "samples": held[1],
                   "mix": {k: _r(v, 2) for k, v in c["mix"].items()}}
            if c.get("name"):
                row["name"] = c["name"]
            out.append(row)
        return {"type": "clusters", "t": _r(msg["t"] - t0, 1), "clusters": out, "events": msg["events"]}

    def status(self, msg: dict) -> dict:
        return {"type": "status", "t": _r(msg["t"] - self.start, 1), "mode": "replay",
                "sources": {k: {"connected": True, "rate": _r(v["rate"], 1), "last_ts": None}
                            for k, v in msg["sources"].items()},
                "lag_ms": msg["lag_ms"], "embed_queue": 0, "embed_share": 1, "warming": False,
                "warm_progress": 1, "topics": msg["topics"],
                "unassigned_share": _r(msg["unassigned_share"], 2),
                "removed_share": {k: _r(v, 2) for k, v in msg["removed_share"].items()}}


def translate_samples(samples: dict[str, dict]) -> int:
    from .translate import get_translator
    todo = [(k, v) for k, v in samples.items() if api.wants_translation(v["x"], v["l"])]
    tr = get_translator()
    done = 0
    for i in range(0, len(todo), 8):
        chunk = todo[i:i + 8]
        outs = tr.translate([v["x"] for _, v in chunk], [v["l"] for _, v in chunk])
        for (_, v), o in zip(chunk, outs):
            if o:
                v["tr"] = {"text": o, "from": v["l"]}
                done += 1
        if (i // 8) % 25 == 0:
            log.info("translated %d/%d", i, len(todo))
    return done


def build_file(b: Builder, hour: str, translate: bool) -> tuple[list[str], dict]:
    samples = b.samples
    translated = translate_samples(samples) if translate else 0
    hour_start = datetime.strptime(hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc).timestamp()
    stats = {**b.stats, "samples": len(samples), "translated": translated}
    if b.hub.namer is not None:
        ns = b.hub.namer.stats()
        stats["names"] = {k: ns[k] for k in ("model", "calls", "input_tokens", "output_tokens")}
    header = {"v": 1, "hour": hour, "start": hour_start, "recorded_start": b.start,
              "duration_ms": json.loads(b.body[-1])[0], "keep_every": b.keep_every, "stats": stats}
    return [json.dumps(header, separators=(",", ":")),
            json.dumps(samples, ensure_ascii=False, separators=(",", ":"))] + b.body, header


def main() -> None:
    p = argparse.ArgumentParser(prog="galaxy.export_replay")
    p.add_argument("--raw", required=True)
    p.add_argument("--hour", required=True, help="UTC hour, YYYY-MM-DDTHH")
    p.add_argument("--out", required=True)
    p.add_argument("--keep-every", type=int, default=1, help="keep every Nth dot (deterministic sampling)")
    p.add_argument("--no-translate", action="store_true")
    p.add_argument("--no-names", action="store_true", help="skip Claude Haiku topic names")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("galaxy.api").setLevel(logging.WARNING)
    try:
        os.nice(int(os.environ.get("GALAXY_NICE", "10")))
    except (OSError, ValueError):
        pass
    loop = asyncio.new_event_loop()
    topic_namer = None if args.no_names else namer_from_env(max_per_hour=EXPORT_NAMES_PER_HOUR,
                                                            runner=loop.run_until_complete)
    try:
        builder = run_pipeline(Path(args.raw), args.hour, Embedder(), max(1, args.keep_every), topic_namer)
    finally:
        if topic_namer is not None:
            loop.run_until_complete(topic_namer.aclose())
        loop.close()
    out, header = build_file(builder, args.hour, not args.no_translate)
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb", compresslevel=9) as f:
        f.write(("\n".join(out) + "\n").encode("utf-8"))
    log.info("wrote %s: %.2f MB, %s", path, path.stat().st_size / 1e6, header)


if __name__ == "__main__":
    main()
