import numpy as np

from galaxy.cluster import Clusterer
from galaxy.rawlog import RawLogWriter, hour_key, hour_path, read_hour
from galaxy.schema import Item
from galaxy.text import tokenize


def mk(i, source="bluesky", ts=1764512345.0, text=None, kind="post"):
    return Item(f"{source[:4]}:{i}", source, kind, ts, ts, text if text is not None else f"hello topic {i}",
                "en", f"http://x/{i}", {})


def test_item_json_roundtrip():
    it = mk(1)
    assert Item.from_json(it.to_json()) == it


def test_rawlog_roundtrip(tmp_path):
    w = RawLogWriter(tmp_path)
    a = [mk(i, ts=1764512345.0 + i) for i in range(5)]
    a.append(mk(99, kind="delete", text=""))
    b = [mk(i, "wikipedia", ts=1764512345.0 + i) for i in range(3)]
    for it in a[:3] + b:
        w.write(it)
    w.flush()
    for it in a[3:]:  # second flush appends a second zstd frame to the same file
        w.write(it)
    # an item in the next hour goes to its own file
    nxt = mk(1000, ts=1764512345.0 + 3600)
    w.write(nxt)
    w.flush()
    hour = hour_key(1764512345.0)
    assert hour_path(tmp_path, "bluesky", hour).exists()
    assert list(read_hour(tmp_path, "bluesky", hour)) == a
    assert list(read_hour(tmp_path, "wikipedia", hour)) == b
    assert list(read_hour(tmp_path, "bluesky", hour_key(nxt.ts_ingest))) == [nxt]
    assert list(read_hour(tmp_path, "bluesky", "1999-01-01T00")) == []


def test_tokenize():
    toks = tokenize("Check https://example.com/x @bob.bsky.social the Earthquake in Japón! 42 ab")
    assert toks == ["check", "earthquake", "japón"]


def test_clusterer_warmup_and_assign():
    rng = np.random.default_rng(0)
    centers = rng.normal(size=(8, 32))

    def batch(n):
        v = centers[rng.integers(0, 8, n)] + 0.1 * rng.normal(size=(n, 32))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    cl = Clusterer(k=8, warm_items=300, warm_seconds=60, warm_min=100)
    assert cl.warming and cl.warm_progress(now=0.0) == 0.0
    items = [mk(i, text=f"word{i % 8} common") for i in range(100)]
    assert cl.add(items, batch(100), now=1000.0) is None
    assert cl.warming and 0.3 < cl.warm_progress(now=1000.0) < 0.4
    # time-based warm-up end: >= warm_min items and warm_seconds elapsed
    assert cl.add([mk(1000 + i) for i in range(20)], batch(20), now=1061.0) is None
    assert not cl.warming
    assert cl.warm_progress() == 1.0
    out = cl.add([mk(2000 + i) for i in range(50)], batch(50), now=1062.0)
    assert len(out) == 50 and all(0 <= c < 8 for c in out)
    snap = cl.snapshot(now=1063.0)
    assert len(snap) == 8
    assert np.array(snap[0]["pos"]).shape == (3,)
    pos = np.array([s["pos"] for s in snap])
    assert np.linalg.norm(pos, axis=1).max() <= 100.5
    assert set(snap[0]) == {"c", "pos", "size", "rate", "label", "samples", "mix"}
    assert sum(s["rate"] for s in snap) == 170  # 120 warm-up + 50 new, all within the last 60 s
    # layout stability: a refit after tiny centroid noise must not flip or swap axes
    before = np.array([s["pos"] for s in snap])
    cl.km.cluster_centers_ = cl.km.cluster_centers_ + 1e-3 * rng.normal(size=cl.km.cluster_centers_.shape)
    cl.update_layout(now=2000.0, force=True)
    after = np.array([s["pos"] for s in cl.snapshot(now=2000.0)])
    assert np.abs(after - before).max() < 5.0
