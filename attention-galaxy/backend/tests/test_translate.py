"""Translator tests. Routing/cache/unload logic runs with a fake model; real-model tests are skipped
unless the CT2 opus-mt models are in the local Hugging Face cache."""
from __future__ import annotations

import pytest

from galaxy import translate as T


def _cached(code: str) -> bool:
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(T.REPO.format(code), local_files_only=True)
        return True
    except Exception:
        return False


class FakeModel:
    def __init__(self, code):
        self.code, self.calls, self.last_used = code, [], 0.0
        import threading
        self.lock = threading.Lock()

    def run(self, texts):
        self.calls.append(list(texts))
        return [f"[{self.code}] {t}" for t in texts]


@pytest.fixture
def tr(monkeypatch):
    t = T.Translator(max_loaded=2, idle_unload_s=100, cache_size=3)
    monkeypatch.setattr(t, "_path", lambda code: "/fake/" + code if code in ("es", "de", "ja", "mul") else None)

    def get(code):
        m = t._models.get(code)
        if m is None:
            t.unload_idle()
            while len(t._models) >= t.max_loaded:
                del t._models[min(t._models.values(), key=lambda x: x.last_used).code]
            m = t._models[code] = FakeModel(code)
        import time
        m.last_used = time.monotonic()
        return m
    monkeypatch.setattr(t, "_get_model", get)
    return t


def test_lazy_nothing_loaded():
    assert T.Translator().loaded() == []


def test_english_empty_and_url_are_none(tr):
    out = tr.translate(["hello", "", "  ", "https://x.y/z", "hi"], ["en", "es", "es", "es", "en-US"])
    assert out == [None] * 5 and tr.loaded() == []


def test_length_mismatch(tr):
    with pytest.raises(ValueError):
        tr.translate(["a"], [])


def test_routing(tr):
    out = tr.translate(["hola", "olá", "こんにちは", "no lang", "안녕하세요"], ["es", "pt-BR", "ja", None, "ko"])
    assert out[0] == "[es] hola"
    assert out[1] == "[mul] olá"          # no dedicated pt model -> catch-all
    assert out[2] == "[ja] こんにちは"
    assert out[3] == "[mul] no lang"      # unknown lang -> catch-all
    assert out[4] is None                 # Hangul without a ko model: catch-all would hallucinate


def test_cjk_without_dedicated_model_skipped(tr):
    assert tr.translate(["你好"], [None]) == [None]


def test_cache_and_dedup(tr):
    tr.translate(["hola", "hola", "adios"], ["es"] * 3)
    m = tr._models["es"]
    assert m.calls == [["hola", "adios"]]
    tr.translate(["hola"], ["es"])
    assert len(m.calls) == 1               # served from cache


def test_cache_lru_eviction(tr):
    for w in ["a1", "b2", "c3", "d4"]:
        tr.translate([w], ["es"])
    assert len(tr._cache) == 3 and ("es", "a1") not in tr._cache


def test_max_loaded_evicts_least_recent(tr):
    tr.translate(["hola"], ["es"])
    tr.translate(["hallo"], ["de"])
    tr.translate(["olá"], ["pt"])
    assert len(tr.loaded()) <= 2 and "mul" in tr.loaded()


def test_idle_unload(tr):
    tr.translate(["hola"], ["es"])
    import time
    assert tr.unload_idle(now=time.monotonic() + 1000) == 1
    assert tr.loaded() == []


def test_unchanged_output_is_none(tr, monkeypatch):
    monkeypatch.setattr(FakeModel, "run", lambda self, texts: list(texts))
    assert tr.translate(["Madrid"], ["es"]) == [None]


@pytest.mark.skipif(not _cached("es"), reason="opus-mt-es-en CT2 model not cached")
def test_real_spanish():
    t = T.Translator()
    out = t.translate(["La detección precoz de la demencia puede ayudar a las personas."], ["es"])[0]
    assert out and "dementia" in out.lower()
    assert t.loaded() == ["es"]


@pytest.mark.skipif(not (_cached("mul")), reason="opus-mt-mul-en CT2 model not cached")
def test_real_catchall_unknown_lang():
    out = T.Translator().translate(["Der Hallensprecher rundet das Ganze ab."], [None])[0]
    assert out and "hall" in out.lower()
