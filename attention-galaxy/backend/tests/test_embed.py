import asyncio
from pathlib import Path

import numpy as np
import pytest

from galaxy.embed import MAX_CHARS, Embedder, EmbedPipeline, clean_for_embedding
from galaxy.schema import Item

POTION_CACHED = any(Path("/home/max/.cache/model2vec").glob("models--minishlab--potion-multilingual-128M/snapshots/*"))


def mk(i, source="bluesky"):
    return Item(f"{source[:4]}:{i}", source, "post", 1.0, 1.0, f"text {i}", "en", None, {})


def test_clean_strips_urls_mentions_and_cuts():
    assert clean_for_embedding("hi @bob.bsky.social see https://x.co/a  now") == "hi see now"
    assert clean_for_embedding("https://x.co") == "empty"
    assert len(clean_for_embedding("a" * 1000)) == MAX_CHARS


def test_unknown_model_rejected():
    with pytest.raises(ValueError):
        Embedder(model="nope")


@pytest.mark.skipif(not POTION_CACHED, reason="potion model not cached locally")
def test_potion_shape_and_norm():
    emb = Embedder()
    v = emb.embed(["earthquake in Chile", "terremoto en Chile", "", "日本語のテキスト"])
    assert v.shape == (4, emb.dim) and v.dtype == np.float32
    assert np.allclose(np.linalg.norm(v[[0, 1, 3]], axis=1), 1.0, atol=1e-4)
    assert emb.embed([]).shape == (0, emb.dim)
    assert v[0] @ v[1] > v[0] @ v[3]


class SlowEmbedder:
    dim = 4

    def embed(self, texts):
        import time
        time.sleep(0.2)
        return np.ones((len(texts), 4), dtype=np.float32) / 2


async def test_pipeline_drops_oldest_bluesky_first():
    got = []

    async def sink(items, vecs):
        got.extend(it.id for it in items)

    p = EmbedPipeline(SlowEmbedder(), sink, max_batch=8, max_queue=10)
    for i in range(30):
        p.submit(mk(i))
    p.submit(mk(99, "wikipedia"))
    assert p.size() == 10 and p.dropped == 21
    assert p.share() < 1.0
    task = asyncio.create_task(p.run())
    await asyncio.sleep(0.8)
    task.cancel()
    assert "wiki:99" in got  # wikipedia is kept while Bluesky items are available to drop
    assert "blue:0" not in got and "blue:29" in got
