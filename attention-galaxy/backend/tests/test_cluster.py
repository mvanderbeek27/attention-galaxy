import numpy as np

from galaxy.cluster import Clusterer, TopicParams, _Topic
from galaxy.schema import Item

DIM = 32


def mk(i, text="word common thing", src="bluesky"):
    return Item(f"x:{i}", src, "post", 0.0, 0.0, text, "en", None, {})


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def make_data(rng, centers, n, noise=0.15):
    lab = rng.integers(0, len(centers), n)
    return unit(centers[lab] + noise * rng.normal(size=(n, DIM))).astype(np.float32), lab


def noise(rng, n):
    return unit(rng.normal(size=(n, DIM))).astype(np.float32)


def warmed(rng, centers, params=None):
    """Warm up on 300 topic items plus 100 random ones (real buffers always have background).
    These synthetic vectors have no shared direction, so centering is off (tested on its own below)."""
    cl = Clusterer(params or TopicParams(warm_items=400, warm_min=100, warm_seconds=60, center=False,
                                         anchor_cover=0))
    X, lab = make_data(rng, centers, 300)
    items = [mk(i, text=f"topicword{lab[i]} filler{i}") for i in range(300)]
    items += [mk(500 + i, text=f"random{i} chatter") for i in range(100)]
    assert cl.add(items, np.vstack([X, noise(rng, 100)]), now=1000.0) is None
    assert cl.warming and cl.discovery_due(now=1000.0)
    born = cl.discover(now=1000.0)
    return cl, born


def test_warmup_discovers_topics_and_assigns():
    rng = np.random.default_rng(0)
    centers = unit(rng.normal(size=(6, DIM)))
    cl, born = warmed(rng, centers)
    assert born == 6 and not cl.warming and cl.warm_progress() == 1.0
    ev = cl.drain_events()
    assert [e["type"] for e in ev] == ["born"] * 6 and cl.drain_events() == []

    # new items from known topics join the right topic; random vectors stay unassigned
    X, lab = make_data(rng, centers, 120)
    out = cl.add([mk(1000 + i) for i in range(120)], X, now=1001.0)
    slot_of = {}
    for c, l in zip(out, lab):
        if c >= 0:
            slot_of.setdefault(l, set()).add(c)
    assert sum(c >= 0 for c in out) >= 90  # ~10% of true members fall below the p10 threshold
    assert all(len(s) == 1 for s in slot_of.values())  # one topic per true center
    assert cl.add([mk(2000 + i) for i in range(20)], noise(rng, 20), now=1002.0) == [-1] * 20
    assert cl.unassigned_share(now=1002.0) > 0.1

    snap = cl.snapshot(now=1003.0)
    assert len(snap) == 6
    assert set(snap[0]) == {"c", "id", "born", "state", "pos", "size", "rate", "label", "samples", "mix"}
    assert all(s["state"] == "new" for s in snap)
    assert all(0 <= s["c"] < 64 for s in snap) and len({s["id"] for s in snap}) == 6
    pos = np.array([s["pos"] for s in snap])
    assert pos.shape == (6, 3) and np.linalg.norm(pos, axis=1).max() <= 100.5
    assert any(lbl.startswith("topicword") for s in snap for lbl in s["label"])


def test_new_topic_from_buffer_and_absorb():
    rng = np.random.default_rng(1)
    centers = unit(rng.normal(size=(4, DIM)))
    cl, born = warmed(rng, centers[:3])
    assert born == 3
    cl.drain_events()
    # a new subject appears: items go to the buffer, then the next discovery makes a topic
    X, _ = make_data(rng, centers[3:], 40)
    assert cl.add([mk(3000 + i) for i in range(40)], X, now=1010.0) == [-1] * 40
    assert not cl.discovery_due(now=1020.0) and cl.discovery_due(now=1031.0)
    assert cl.discover(now=1031.0) == 1
    assert [e["type"] for e in cl.drain_events()] == ["born"]
    assert len(cl.topics()) == 4
    left = [e for e in cl.buffer if not e.taken]
    assert sum(e.item.id >= "x:3000" and e.item.id < "x:3040" for e in left) < 10


def test_merge_retire_and_slot_cooldown():
    rng = np.random.default_rng(2)
    centers = unit(rng.normal(size=(3, DIM)))
    cl, _ = warmed(rng, centers)
    cl.drain_events()
    big = max(cl.topics(), key=lambda t: t.size)
    assert len(cl.topics()) == 3
    # a near-duplicate topic of `big` (white-box: discovery would normally absorb it)
    twin = _Topic(999, 10, 1000.0, unit(big.centroid + 0.02 * rng.normal(size=DIM)).astype(np.float32),
                  big.threshold)
    for i, v in enumerate(unit(big.centroid + 0.15 * rng.normal(size=(20, DIM))).astype(np.float32)):
        twin.add(mk(5000 + i), v, 1000.0, 0.01)
    cl.slots[10] = twin
    cl.maintain(now=1005.0)
    ev = cl.drain_events()
    assert ev == [{"type": "merged", "c": 10, "id": 999, "into": big.slot, "into_id": big.id}]
    assert cl.slots[10] is None and len(cl.topics()) == 3
    assert cl._free_slot(now=1010.0) != 10  # cooling down
    # hours later everything has decayed and gone quiet: all topics retire
    cl.maintain(now=1000.0 + 6 * 3600)
    assert {e["type"] for e in cl.drain_events()} == {"retired"}
    assert cl.topics() == []


def test_layout_stable_under_small_drift():
    rng = np.random.default_rng(3)
    centers = unit(rng.normal(size=(8, DIM)))
    cl, born = warmed(rng, centers)
    assert born == 8
    before = {s["id"]: np.array(s["pos"]) for s in cl.snapshot(now=1001.0)}
    for t in cl.topics():
        t.centroid = unit(t.centroid + 1e-3 * rng.normal(size=DIM)).astype(np.float32)
    cl.update_layout(now=2000.0, force=True)
    after = {s["id"]: np.array(s["pos"]) for s in cl.snapshot(now=2000.0)}
    assert max(np.abs(after[k] - before[k]).max() for k in before) < 5.0


def test_tiny_topic_counts_have_positions():
    rng = np.random.default_rng(4)
    centers = unit(rng.normal(size=(2, DIM)))
    cl, born = warmed(rng, centers)
    assert born == 2
    pos = np.array([s["pos"] for s in cl.snapshot(now=1001.0)])
    assert pos.shape == (2, 3) and np.isfinite(pos).all() and np.abs(pos[0] - pos[1]).sum() > 1.0


def test_noise_buffer_makes_no_topics():
    rng = np.random.default_rng(5)
    centers = unit(rng.normal(size=(5, DIM)))
    cl, born = warmed(rng, centers)
    assert born == 5
    out = cl.add([mk(7000 + i) for i in range(400)], noise(rng, 400), now=1010.0)
    assert out == [-1] * 400
    assert cl.discover(now=1041.0) == 0 and len(cl.topics()) == 5


def test_centering_removes_shared_direction():
    """Like static embeddings, every vector carries one common direction; the frozen warm-up mean removes it."""
    rng = np.random.default_rng(6)
    common = unit(rng.normal(size=DIM))
    centers = unit(rng.normal(size=(4, DIM)))

    def with_common(X):
        return unit(X + 0.8 * common).astype(np.float32)

    cl = Clusterer(TopicParams(warm_items=400, warm_min=100, warm_seconds=60, anchor_cover=0))
    X, lab = make_data(rng, centers, 300)
    items = [mk(i, text=f"topicword{lab[i]} filler{i}") for i in range(300)]
    items += [mk(500 + i, text=f"random{i} chatter") for i in range(100)]
    cl.add(items, with_common(np.vstack([X, noise(rng, 100)])), now=1000.0)
    assert cl.discover(now=1000.0) == 4
    assert float(unit(cl._mean) @ common) > 0.9
    # background posts share the common direction but must stay unassigned
    out = cl.add([mk(2000 + i) for i in range(50)], with_common(noise(rng, 50)), now=1001.0)
    assert sum(c >= 0 for c in out) <= 5
    X2, lab2 = make_data(rng, centers, 80)
    out = cl.add([mk(3000 + i) for i in range(80)], with_common(X2), now=1002.0)
    assert sum(c >= 0 for c in out) >= 60
    assert all(len({c for c, l in zip(out, lab2) if l == k and c >= 0}) <= 1 for k in range(4))


def warmed_with_words(rng, subject, chatter):
    """A big varied background, one subject whose posts share a rare word, one chatter group sharing a common word."""
    cl = Clusterer(TopicParams(warm_items=3200, warm_min=100, warm_seconds=60, center=False))
    bg = [mk(i, text="feel unique" if i % 4 == 0 else "unique other") for i in range(3000)]
    items = bg + [mk(4000 + i, text="quakeword shaking") for i in range(80)]
    items += [mk(5000 + i, text="feel unique") for i in range(80)]
    X = np.vstack([noise(rng, 3000), make_data(rng, subject[None], 80)[0], make_data(rng, chatter[None], 80)[0]])
    cl.add(items, X, now=1000.0)
    return cl, cl.discover(now=1000.0)


def test_topic_needs_shared_distinctive_words():
    rng = np.random.default_rng(7)
    subject, chatter = unit(rng.normal(size=(2, DIM)))
    cl, born = warmed_with_words(rng, subject, chatter)
    assert born == 1
    t = cl.topics()[0]
    assert float(t.centroid @ subject) > 0.9
    assert cl.snapshot(now=1001.0)[0]["label"][0] == "quakeword"


def test_join_needs_an_anchor_word_unless_very_close():
    rng = np.random.default_rng(8)
    subject, chatter = unit(rng.normal(size=(2, DIM)))
    cl, _ = warmed_with_words(rng, subject, chatter)
    X = make_data(rng, subject[None], 40)[0]
    with_word = cl.add([mk(6000 + i, text="quakeword fresh") for i in range(40)], X, now=1002.0)
    t = cl.topics()[0]
    sims = X @ t.centroid
    close = (sims >= cl.p.anchor_free_sim) & (sims >= max(t.threshold, cl.p.assign_floor))
    without = cl.add([mk(7000 + i, text="plain words") for i in range(40)], X, now=1003.0)
    assert sum(c >= 0 for c in with_word) >= 30
    assert 0 < close.sum() < len(close)
    assert [c >= 0 for c in without] == close.tolist()
