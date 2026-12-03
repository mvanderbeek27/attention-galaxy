import asyncio
import hashlib
import time

import numpy as np
from fastapi.testclient import TestClient

from galaxy.api import Config, create_app
from galaxy.cluster import TopicParams
from galaxy.connectors.base import Connector
from galaxy.schema import Item

K_MAX = 64
DIM = 16


class FakeEmbedder:
    """Deterministic: texts with the same first word get nearby vectors."""

    def embed(self, texts):
        out = []
        for t in texts:
            seed = int(hashlib.md5(t.split()[0].encode()).hexdigest()[:8], 16)
            base = np.random.default_rng(seed).normal(size=DIM)
            v = base + 0.05 * np.random.default_rng(abs(hash(t)) % 2**32).normal(size=DIM)
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32)


class FakeSource(Connector):
    names = ("bluesky", "wikipedia")

    async def stream(self):
        self.connected = True
        i = 0
        while True:
            now = time.time()
            src = "wikipedia" if i % 5 == 0 else "bluesky"
            yield Item(f"{src[:4]}:{i}", src, "post" if src == "bluesky" else "edit", now - 0.5, now,
                       f"topic{i % 6} words about thing {i}", "en", f"http://x/{i}", {})
            if i == 10:  # a delete for an item that is still in the buffer
                yield Item("bsky:del", "bluesky", "delete", now, now, "", None, None, {})
            i += 1
            await asyncio.sleep(0.004)


def test_websocket_flow():
    cfg = Config(topics=TopicParams(warm_items=120, warm_min=50, warm_seconds=30, discover_interval=2.0,
                                    layout_interval=1.0, anchor_cover=0),
                 items_interval=0.1, snapshot_interval=0.3)
    app = create_app([FakeSource()], FakeEmbedder(), mode="live", rawlog=None, cfg=cfg)
    seen = {}
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"ok": True}
        with client.websocket_connect("/ws") as ws:
            first = ws.receive_json()
            assert first["type"] == "status"  # status is sent immediately on connect
            assert set(first) >= {"t", "mode", "sources", "lag_ms", "embed_queue", "warming", "warm_progress"}
            for _ in range(600):
                m = ws.receive_json()
                seen.setdefault(m["type"], m)
                if m["type"] == "items" and "clusters" in seen and not seen["status"]["warming"]:
                    break
                if m["type"] == "status":
                    seen["status"] = m
        status, clusters, items = seen["status"], seen["clusters"], seen["items"]
        assert status["mode"] == "live" and status["warming"] is False and status["warm_progress"] == 1.0
        assert set(status["sources"]) == {"bluesky", "wikipedia"}
        assert set(status["sources"]["bluesky"]) == {"connected", "rate", "last_ts"}
        assert 1 <= len(clusters["clusters"]) <= K_MAX and "events" in clusters
        assert status["topics"] == len(clusters["clusters"]) and 0.0 <= status["unassigned_share"] <= 1.0
        assert set(status["removed_share"]) == {"duplicate", "spam", "bot", "short", "nsfw"}
        c0 = clusters["clusters"][0]
        assert set(c0) == {"c", "id", "born", "state", "pos", "size", "rate", "label", "samples", "mix"}
        assert len(c0["pos"]) == 3 and set(c0["mix"]) == {"b", "w"}
        it = items["items"][0]
        assert set(it) == {"id", "src", "c", "ts", "lang"}
        assert it["src"] in ("b", "w") and -1 <= it["c"] < K_MAX
        assert all(not i["id"].endswith("del") for i in items["items"])

        # REST item lookup from the recent buffer
        got = client.get("/api/items", params={"ids": f"{it['id']},nope"}).json()["items"]
        assert [g["id"] for g in got] == [it["id"]]
        assert set(got[0]) == {"id", "source", "text", "lang", "url", "ts_event"}

        # a new client gets clusters + status immediately
        with client.websocket_connect("/ws") as ws2:
            msgs = [ws2.receive_json(), ws2.receive_json()]
            assert {m["type"] for m in msgs} == {"clusters", "status"}
            assert all(m.get("events", []) == [] for m in msgs)


def test_warming_status_only():
    cfg = Config(topics=TopicParams(warm_items=10**6, warm_min=10**6, warm_seconds=10**6),
                 items_interval=0.1, snapshot_interval=0.2)
    app = create_app([FakeSource()], FakeEmbedder(), cfg=cfg)
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        for _ in range(6):
            m = ws.receive_json()
            assert m["type"] == "status" and m["warming"] is True
            assert 0.0 <= m["warm_progress"] < 1.0


def test_wants_translation():
    from galaxy.api import wants_translation
    assert not wants_translation("hello there", "en") and not wants_translation("hi", "en-US")
    assert wants_translation("Hola mundo", "es")
    assert not wants_translation("plain english with no tag", None)
    assert wants_translation("今日はいい天気ですね", None)


def test_translate_endpoint_only_non_english(monkeypatch):
    import galaxy.api as api

    class FakeTranslator:
        calls = []

        def translate(self, texts, langs):
            self.calls.append(list(langs))
            return [f"EN:{t}" for t in texts]

    fake = FakeTranslator()
    monkeypatch.setattr(api, "get_translator", lambda: fake)
    app = create_app([FakeSource()], FakeEmbedder(), mode="live", rawlog=None, cfg=Config())
    with TestClient(app) as client:
        buf = app.state.hub.buffer
        buf["t:en"] = Item("t:en", "bluesky", "post", 1.0, 1.0, "good morning all", "en", None, {})
        buf["t:es"] = Item("t:es", "bluesky", "post", 1.0, 1.0, "buenos días a todos", "es", None, {})
        # English items never reach the model
        assert client.get("/api/translate", params={"ids": "t:en,nope"}).json() == {"translations": {}}
        assert fake.calls == []
        got = client.get("/api/translate", params={"ids": "t:en,t:es"}).json()["translations"]
        assert got == {"t:es": {"text": "EN:buenos días a todos", "from": "es"}}
        assert fake.calls == [["es"]]

        def boom(texts, langs):
            raise RuntimeError("model failed to load")
        fake.translate = boom
        buf["t:de"] = Item("t:de", "bluesky", "post", 1.0, 1.0, "guten Morgen", "de", None, {})
        assert client.get("/api/translate", params={"ids": "t:de,t:de"}).status_code == 503
