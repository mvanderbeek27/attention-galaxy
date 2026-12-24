import json

from galaxy.api import Config, Hub
from galaxy.export_replay import Builder, VirtualClock
from galaxy.schema import Item


class NoEmbedder:
    def embed(self, texts):
        raise AssertionError


def make_builder(keep_every=1, source="wikipedia"):
    hub = Hub(Config(), [], NoEmbedder(), "replay", None)
    for i in range(4):
        hub.buffer[f"bsky:{i}"] = Item(f"bsky:{i}", source, "post", 1.0, 1.0, f"post {i}", "en", f"http://x/{i}", {})
    clock = VirtualClock()
    return Builder(hub, clock, keep_every), clock


def cluster_msg(t, samples):
    return json.dumps({"type": "clusters", "t": t, "events": [], "clusters": [
        {"c": 3, "id": 7, "born": t - 5, "state": "live", "pos": [1.234, 2.345, 3.456], "size": 10.26,
         "rate": 1.234, "label": ["a"], "samples": samples, "mix": {"b": 0.756, "w": 0.244}}]})


def test_messages_before_first_clusters_are_dropped_and_times_are_relative():
    b, clock = make_builder()
    clock.now = 100.0
    b.push(json.dumps({"type": "status", "t": 100.0, "sources": {}, "lag_ms": 0, "topics": 0,
                       "unassigned_share": 0, "removed_share": {}}))
    assert b.body == []
    clock.now = 110.0
    b.push(cluster_msg(110.0, ["bsky:0"]))
    clock.now = 110.4
    b.push(json.dumps({"type": "items", "t": 110.4, "items": [{"id": "x", "src": "w", "c": -1, "ts": 1, "lang": None}]}))
    ms, kind, msg = json.loads(b.body[0])
    assert (ms, kind) == (0, "c")
    assert msg["t"] == 0 and msg["clusters"][0]["born"] == -5 and msg["clusters"][0]["pos"] == [1.23, 2.35, 3.46]
    assert json.loads(b.body[1]) == [400, "i", [1, -1]]
    assert b.samples["0"]["x"] == "post 0"


def test_bluesky_text_and_links_are_never_stored():
    b, clock = make_builder(source="bluesky")
    clock.now = 100.0
    b.push(cluster_msg(100.0, ["bsky:0", "bsky:1"]))
    assert b.samples == {}
    assert json.loads(b.body[0])[2]["clusters"][0]["samples"] == []


def test_samples_are_held_between_refreshes():
    b, clock = make_builder()
    clock.now = 0.0
    b.push(cluster_msg(0.0, ["bsky:0"]))
    clock.now = 5.0
    b.push(cluster_msg(5.0, ["bsky:1"]))
    clock.now = 25.0
    b.push(cluster_msg(25.0, ["bsky:2"]))
    held = [json.loads(line)[2]["clusters"][0]["samples"] for line in b.body]
    assert held == [["0"], ["0"], ["1"]]


def test_keep_every_samples_items_deterministically():
    b, clock = make_builder(keep_every=2)
    clock.now = 0.0
    b.push(cluster_msg(0.0, []))
    items = [{"id": str(i), "src": "b", "c": i, "ts": 1, "lang": None} for i in range(6)]
    b.push(json.dumps({"type": "items", "t": 0.2, "items": items}))
    assert json.loads(b.body[-1])[2] == [0, 1, 0, 3, 0, 5]
