from galaxy.text import tokenize


def test_latin_unchanged():
    assert tokenize("Sunny big world, see https://x.com/a @bob.bsky.social") == ["sunny", "big", "world"]
    assert tokenize("the and you") == []


def test_japanese_bigrams():
    toks = tokenize("昨日は横浜の先まで行ってきた")
    assert "横浜" in toks and "昨日" in toks
    assert all(len(t) == 2 for t in toks)


def test_chinese_bigrams_and_stopwords():
    toks = tokenize("我们今天去了北京天安门")
    assert "北京" in toks and "今天" in toks
    assert tokenize("我们") == []  # stopword bigram dropped
    assert tokenize("这个") == [] and tokenize("什么") == []


def test_japanese_stopword_bigrams_dropped():
    assert tokenize("です") == [] and tokenize("ます") == []
    toks = tokenize("東京です")
    assert "です" not in toks and "東京" in toks


def test_thai_bigrams():
    toks = tokenize("วันนี้อากาศดีมาก")
    assert toks and all(len(t) == 2 for t in toks)
    assert "อา" in toks


def test_single_cjk_char_gives_nothing():
    assert tokenize("猫") == []


def test_mixed_script_text():
    toks = tokenize("Kindleストアで予約開始 avarus")
    assert "kindle" in toks and "avarus" in toks and "予約" in toks and "開始" in toks


def test_hangul_stays_words():
    assert tokenize("안녕하세요 오늘 날씨가 좋습니다") == ["안녕하세요", "날씨가", "좋습니다"]


def test_cjk_attached_to_latin_does_not_make_long_token():
    toks = tokenize("abc日本語def")
    assert "abc" in toks and "def" in toks and "日本" in toks


def test_wikipedia_terms_come_from_the_title_only():
    from galaxy.schema import Item
    from galaxy.text import item_terms
    edit = Item("wiki:x", "wikipedia", "edit", 0.0, 0.0, "Kumamoto Castle — remove unused parameter", "en", None,
                {"title": "Kumamoto Castle"})
    post = Item("b:x", "bluesky", "post", 0.0, 0.0, "Kumamoto quake felt here", "en", None, {})
    assert item_terms(edit) == {"kumamoto", "castle"}
    assert item_terms(post) == {"kumamoto", "quake", "felt"}


def test_script_of():
    from galaxy.text import script_of
    assert [script_of(w) for w in ("trump", "地震", "てる", "москва")] == ["LATIN", "CJK", "CJK", "CYRILLIC"]
