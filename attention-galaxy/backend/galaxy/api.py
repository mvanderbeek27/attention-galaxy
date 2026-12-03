"""FastAPI app: ingest -> embed -> cluster -> WebSocket broadcast (docs/schemas.md section 3, 4)."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import random
import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
from fastapi import FastAPI, Query, WebSocket
from fastapi.responses import JSONResponse

from .cluster import SRC_CODE, Clusterer, TopicParams, run_discovery_job
from .connectors.base import Connector
from .embed import EmbedPipeline
from .filters import ItemFilter
from .namer import TopicNamer
from .rawlog import RawLogWriter
from .schema import Item
from .translate import get_translator

log = logging.getLogger("galaxy.api")


@dataclass
class Config:
    topics: TopicParams = field(default_factory=TopicParams)
    items_interval: float = 0.2
    snapshot_interval: float = 2.0
    max_items_per_s: float = 150.0
    buffer_size: int = 20000
    client_queue: int = 100
    rate_window_s: float = 10.0


class LazyEmbedder:
    """Loads the model on first use (inside the embed worker thread), so startup is instant."""

    def __init__(self, factory: Callable[[], object]):
        self._factory = factory
        self._inst = None

    def embed(self, texts: list[str]) -> np.ndarray:
        if self._inst is None:
            self._inst = self._factory()
        return self._inst.embed(texts)


class Client:
    def __init__(self, maxsize: int):
        self.q: asyncio.Queue[Optional[str]] = asyncio.Queue(maxsize=maxsize)
        self.dropped = False

    def push(self, msg: str) -> bool:
        try:
            self.q.put_nowait(msg)
            return True
        except asyncio.QueueFull:
            self.dropped = True
            with contextlib.suppress(asyncio.QueueEmpty, asyncio.QueueFull):
                self.q.get_nowait()
                self.q.put_nowait(None)  # sentinel: sender stops, socket closes
            return False


class Hub:
    def __init__(self, cfg: Config, connectors: list[Connector], embedder, mode: str,
                 rawlog: Optional[RawLogWriter], namer: Optional[TopicNamer] = None):
        self.cfg = cfg
        self.connectors = connectors
        self.mode = mode
        self.rawlog = rawlog
        self.clusterer = Clusterer(cfg.topics)
        self.filter = ItemFilter()
        self.pipeline = EmbedPipeline(embedder, self._on_batch)
        self.buffer: dict[str, Item] = {}
        self._buffer_order: deque[str] = deque()
        self.pending: list[tuple[Item, int]] = []
        self.clients: set[Client] = set()
        self.rates = {"bluesky": deque(), "wikipedia": deque()}
        self.last_ts = {"bluesky": None, "wikipedia": None}
        self.lag_ms = 0
        self.latest_clusters: Optional[str] = None
        self.n_ingested = 0
        self._tokens = 0.0
        self._tokens_t: Optional[float] = None
        self.namer = namer
        if namer is not None:
            namer.lookup = self.sample_text

    # ---- ingest -------------------------------------------------------------
    def ingest(self, item: Item) -> None:
        if self.accept(item):
            self.pipeline.submit(item)

    def accept(self, item: Item) -> bool:
        if self.rawlog is not None:
            self.rawlog.write(item)
        self.last_ts[item.source] = item.ts_event
        if item.kind == "delete":
            self.buffer.pop(item.id, None)
            return False
        self.n_ingested += 1
        now = time.time()
        self.rates.setdefault(item.source, deque()).append(now)
        # Spam, near-duplicates, bot floods and too-short posts never reach the embedder; the raw
        # log above still has them, so a replay re-filters with whatever rules are current.
        if self.filter.check(item, now) is not None:
            return False
        self.buffer[item.id] = item
        self._buffer_order.append(item.id)
        while len(self._buffer_order) > self.cfg.buffer_size:
            self.buffer.pop(self._buffer_order.popleft(), None)
        return True

    async def _on_batch(self, items: list[Item], vecs: np.ndarray) -> None:
        self.process_batch(items, vecs)

    def process_batch(self, items: list[Item], vecs: np.ndarray) -> None:
        keep = [i for i, it in enumerate(items) if it.id in self.buffer]  # skip deleted posts
        if len(keep) != len(items):
            items = [items[i] for i in keep]
            vecs = vecs[keep]
        if not items:
            return
        assign = self.clusterer.add(items, vecs)
        if assign is not None:
            self.pending.extend(zip(items, assign))

    # ---- messages -----------------------------------------------------------
    def _broadcast(self, msg: dict) -> str:
        text = json.dumps(msg, ensure_ascii=False, separators=(",", ":"))
        for c in list(self.clients):
            if not c.push(text):
                log.warning("dropping slow websocket client")
                self.clients.discard(c)
        return text

    def build_status(self) -> dict:
        now = time.time()
        sources = {}
        for name in ("bluesky", "wikipedia"):
            dq = self.rates.setdefault(name, deque())
            while dq and dq[0] < now - self.cfg.rate_window_s:
                dq.popleft()
            sources[name] = {
                "connected": any(c.connected for c in self.connectors if name in c.names),
                "rate": round(len(dq) / self.cfg.rate_window_s, 2),
                "last_ts": self.last_ts[name],
            }
        st = {"type": "status", "t": round(now, 3), "mode": self.mode, "sources": sources,
              "lag_ms": int(self.lag_ms), "embed_queue": self.pipeline.size(),
              "embed_share": self.pipeline.share(),
              "warming": self.clusterer.warming,
              "warm_progress": round(self.clusterer.warm_progress(now), 3),
              "topics": len(self.clusterer.topics()),
              "unassigned_share": self.clusterer.unassigned_share(now),
              "removed_share": self.filter.removed_share(now)}
        for c in self.connectors:  # replay only: the recorded time of the current item
            if getattr(c, "original_t", None) is not None:
                st["replay_t"] = c.original_t
        return st

    def sample_text(self, item_id: str) -> Optional[str]:
        it = self.buffer.get(item_id)
        return it.text if it is not None else None

    def build_clusters(self, events: Optional[list] = None) -> dict:
        now = time.time()
        clusters = self.clusterer.snapshot(now)
        if self.namer is not None:
            self.name_clusters(clusters, now)
        return {"type": "clusters", "t": round(now, 3), "clusters": clusters, "events": events or []}

    def name_clusters(self, clusters: list[dict], now: float) -> None:
        topics = {t.id: t for t in self.clusterer.topics()}
        self.namer.observe(((c["id"], c["label"], list(topics[c["id"]].samples), c["size"],
                             c["state"] != "fading")
                            for c in clusters if c["id"] in topics), now)
        for c in clusters:
            name = self.namer.names.get(c["id"])
            if name:
                c["name"] = name

    def initial_messages(self) -> list[str]:
        msgs = []
        if not self.clusterer.warming:
            if self.latest_clusters is None:
                self.latest_clusters = json.dumps(self.build_clusters(), ensure_ascii=False,
                                                  separators=(",", ":"))
            msgs.append(self.latest_clusters)  # events are only for live animation: none here
        msgs.append(json.dumps(self.build_status(), separators=(",", ":")))
        return msgs

    def publish_clusters(self) -> None:
        msg = self.build_clusters(self.clusterer.drain_events())
        self._broadcast(msg)
        msg["events"] = []  # new clients get the state without stale animation hints
        self.latest_clusters = json.dumps(msg, ensure_ascii=False, separators=(",", ":"))

    # ---- periodic tasks -----------------------------------------------------
    async def items_loop(self) -> None:
        """Every ~200 ms send pending items, capped at max_items_per_s on average.

        A token bucket (burst = 1 s worth) lets a whole embedding batch through at once;
        only a sustained excess is randomly sampled down.
        """
        while True:
            await asyncio.sleep(self.cfg.items_interval)
            self.flush_items(time.time())

    def flush_items(self, now: float) -> None:
        rate = self.cfg.max_items_per_s
        if self._tokens_t is None:
            self._tokens, self._tokens_t = rate, now
        self._tokens = min(rate, self._tokens + (now - self._tokens_t) * rate)
        self._tokens_t = now
        if not self.pending:
            return
        batch, self.pending = self.pending, []
        if len(batch) > self._tokens:
            batch = random.sample(batch, int(self._tokens))
        self._tokens -= len(batch)
        if not batch:
            return
        self.lag_ms = statistics.median((now - it.ts_event) * 1000 for it, _ in batch)
        if not self.clients:
            return
        self._broadcast({
            "type": "items", "t": round(now, 3),
            "items": [{"id": it.id, "src": SRC_CODE.get(it.source, "b"), "c": c,
                       "ts": it.ts_event, "lang": it.lang} for it, c in batch],
        })

    async def snapshot_loop(self) -> None:
        while True:
            await asyncio.sleep(self.cfg.snapshot_interval)
            self.snapshot_tick()

    def snapshot_tick(self) -> None:
        try:
            if not self.clusterer.warming:
                self.clusterer.maintain()
                self.publish_clusters()
            self._broadcast(self.build_status())
        except Exception:
            log.exception("snapshot failed")

    async def discovery_loop(self) -> None:
        """Find new topics in the unassigned buffer; the clustering runs in a worker thread."""
        while True:
            await asyncio.sleep(1.0)
            try:
                if not self.clusterer.discovery_due():
                    continue
                job = self.clusterer.prepare_discovery()
                if job is None:
                    continue
                t0 = time.time()
                cands = await asyncio.to_thread(run_discovery_job, job)
                self.finish_discovery(job, cands, t0)
            except Exception:
                log.exception("discovery failed")

    def discovery_tick(self) -> None:
        try:
            if not self.clusterer.discovery_due():
                return
            job = self.clusterer.prepare_discovery()
            if job is None:
                return
            t0 = time.time()
            self.finish_discovery(job, run_discovery_job(job), t0)
        except Exception:
            log.exception("discovery failed")

    def finish_discovery(self, job, cands, t0: float) -> None:
        born = self.clusterer.apply_discovery(job, cands)
        if born:  # announce new topics now, before any of their items go out
            self.publish_clusters()
        log.info("discovery: %d items, %d candidates (%s), %d new topics, %d live, %.1fs",
                 len(job.entries), len(cands), dict(self.clusterer.last_outcomes), born,
                 len(self.clusterer.topics()), time.time() - t0)

    async def consume(self, conn: Connector) -> None:
        try:
            async for item in conn.stream():
                self.ingest(item)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("connector %s crashed", type(conn).__name__)


def wants_translation(text: str, lang: Optional[str]) -> bool:
    """Skip English, and untagged text that is mostly ASCII letters (almost always English): the
    catch-all model would paraphrase it into a fake 'translation'."""
    if lang:
        return not lang.lower().startswith("en")
    letters = [ch for ch in text if ch.isalpha()]
    return bool(letters) and sum(ch.isascii() for ch in letters) / len(letters) < 0.8


def create_app(connectors: list[Connector], embedder, mode: str = "live",
               rawlog: Optional[RawLogWriter] = None, cfg: Optional[Config] = None,
               namer: Optional[TopicNamer] = None) -> FastAPI:
    cfg = cfg or Config()
    hub = Hub(cfg, connectors, embedder, mode, rawlog, namer)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        tasks = [asyncio.create_task(hub.pipeline.run()),
                 asyncio.create_task(hub.items_loop()),
                 asyncio.create_task(hub.snapshot_loop()),
                 asyncio.create_task(hub.discovery_loop())]
        if rawlog is not None:
            tasks.append(asyncio.create_task(rawlog.run()))
        if namer is not None:
            tasks.append(asyncio.create_task(namer.run()))
        tasks += [asyncio.create_task(hub.consume(c)) for c in connectors]
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="Attention Galaxy", lifespan=lifespan)
    app.state.hub = hub

    @app.get("/api/health")
    async def health():
        if hub.namer is None:
            return {"ok": True}
        return {"ok": True, "namer": hub.namer.stats()}

    @app.get("/api/items")
    async def get_items(ids: str = Query("")):
        out = []
        for i in ids.split(","):
            it = hub.buffer.get(i.strip())
            if it is not None:
                out.append({"id": it.id, "source": it.source, "text": it.text, "lang": it.lang,
                            "url": it.url, "ts_event": it.ts_event})
        return {"items": out}

    @app.get("/api/translate")
    async def translate_items(ids: str = Query("")):
        """English translations of the given items (only what a person is reading: the detail panel's
        samples). On demand only: translating every incoming post would cost more than a core."""
        wanted = list(dict.fromkeys(i.strip() for i in ids.split(",") if i.strip()))[:3]  # the panel shows 3
        found = [it for it in (hub.buffer.get(i) for i in wanted) if it is not None]
        todo = [it for it in found if wants_translation(it.text, it.lang)]
        if not todo:
            return {"translations": {}}
        try:
            out = await asyncio.to_thread(get_translator().translate, [it.text for it in todo],
                                          [it.lang for it in todo])
        except Exception:
            # Not an empty 200: the panel caches an empty answer as "no translation" for good.
            log.exception("translation failed")
            return JSONResponse({"error": "translation failed"}, status_code=503)
        return {"translations": {it.id: {"text": tr, "from": it.lang}
                                 for it, tr in zip(todo, out) if tr}}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        client = Client(cfg.client_queue)
        for m in hub.initial_messages():
            client.push(m)
        hub.clients.add(client)

        async def reader():
            while True:
                if (await ws.receive())["type"] == "websocket.disconnect":
                    return

        async def writer():
            while True:
                m = await client.q.get()
                if m is None:
                    return
                await ws.send_text(m)

        tasks = [asyncio.create_task(reader()), asyncio.create_task(writer())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            # No awaits here on the normal path: the client is already gone.
            for t in tasks:
                t.cancel()
            hub.clients.discard(client)
        if client.dropped:  # we gave up on a slow client: close its socket
            with contextlib.suppress(Exception):
                await ws.close()

    return app
