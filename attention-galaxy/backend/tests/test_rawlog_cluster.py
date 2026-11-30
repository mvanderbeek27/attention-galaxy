import numpy as np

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
