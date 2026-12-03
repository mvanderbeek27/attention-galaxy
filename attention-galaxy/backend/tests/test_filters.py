import random
import time

from galaxy.filters import REASONS, ItemFilter, normalize
from galaxy.schema import Item

T0 = 1_800_000_000.0
LONG = "The city council voted on Tuesday to approve the new transit plan after months of debate and public comment"


def post(text, did="did:plc:aaa", rkey="r1", ts=T0):
    return Item(
        id=f"bsky:at://{did}/app.bsky.feed.post/{rkey}", source="bluesky", kind="post",
        ts_event=ts, ts_ingest=ts, text=text,
    )


def wiki(text, n=1, ts=T0):
    return Item(id=f"wiki:enwiki:{n}", source="wikipedia", kind="edit", ts_event=ts, ts_ingest=ts, text=text)


def rand_text(rng, words=12):
    return " ".join("".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(rng.randrange(3, 9))) for _ in range(words))


def test_normalize():
    assert normalize("Hello, @bob.bsky.social WORLD 123!! https://x.com/a?b=1") == "hello world"


def test_normal_posts_kept():
    f = ItemFilter()
    texts = [
        LONG,
        "I love this new album, the production is really something else",
        "Anyone know a good ramen place near Shibuya?",
    ]
    for i, t in enumerate(texts):
        assert f.check(post(t, did=f"did:plc:{i}"), now=T0) is None


def test_delete_ignored():
    f = ItemFilter()
    d = post("")
    d.kind = "delete"
    assert f.check(d, now=T0) is None
    assert f.removed_share(now=T0) == {r: 0.0 for r in REASONS}


def test_exact_duplicate():
    f = ItemFilter()
    assert f.check(post(LONG, did="did:plc:a"), now=T0) is None
    assert f.check(post(LONG, did="did:plc:b"), now=T0 + 5) == "duplicate"


def test_duplicate_ignores_urls_mentions_digits_case():
    f = ItemFilter()
    assert f.check(post(LONG + " https://a.com/1", did="did:plc:a"), now=T0) is None
    other = LONG.upper() + " @x.bsky.social 2026 https://b.com/2"
    assert f.check(post(other, did="did:plc:b"), now=T0 + 1) == "duplicate"


def test_near_duplicate_minhash():
    f = ItemFilter()
    a = "Breaking news: the central bank has announced a surprise interest rate cut effective immediately across all markets today"
    b = a.replace("surprise", "sudden")  # a few chars differ, Jaccard well above 0.8
    assert f.check(post(a, did="did:plc:a"), now=T0) is None
    assert f.check(post(b, did="did:plc:b"), now=T0 + 1) == "duplicate"


def test_different_posts_not_duplicates():
    f = ItemFilter()
    assert f.check(post(LONG, did="did:plc:a"), now=T0) is None
    other = "My cat knocked over a plant again this morning and then looked me dead in the eye while doing it"
    assert f.check(post(other, did="did:plc:b"), now=T0 + 1) is None


def test_duplicate_expires():
    f = ItemFilter(dup_ttl_s=600)
    assert f.check(post(LONG, did="did:plc:a"), now=T0) is None
    assert f.check(post(LONG, did="did:plc:b"), now=T0 + 601) is None


def test_wikipedia_never_duplicate():
    f = ItemFilter()
    for n in range(5):
        assert f.check(wiki("Israel — revert vandalism and restore consensus version", n=n), now=T0 + n) is None


def test_wikipedia_short_titles_kept():
    f = ItemFilter()
    assert f.check(wiki("Paris"), now=T0) is None
    assert f.check(wiki("Cognitive science — lf", n=2), now=T0) is None


def test_bot_flood_and_expiry():
    f = ItemFilter()
    res = [f.check(post(f"Distinct message {rand_text(random.Random(i), 6)}", rkey=str(i)), now=T0 + i) for i in range(12)]
    assert res[:8] == [None] * 8
    assert res[8:] == ["bot"] * 4
    # still blocked 5 minutes later, even though the burst window is long gone
    assert f.check(post("A perfectly fine later post about gardening in spring", rkey="z"), now=T0 + 300) == "bot"
    # other accounts unaffected
    assert f.check(post("A perfectly fine post from someone else entirely", did="did:plc:other"), now=T0 + 300) is None
    # block expires after 10 minutes
    assert f.check(post("Another fine post after the block has expired here", rkey="y"), now=T0 + 8 + 601) is None


def test_slow_account_not_bot():
    f = ItemFilter()
    for i in range(30):
        t = f"Slow poster thought {rand_text(random.Random(i), 6)}"
        assert f.check(post(t, rkey=str(i)), now=T0 + i * 10) is None


def test_bot_not_applied_to_wikipedia():
    f = ItemFilter()
    for n in range(20):
        assert f.check(wiki("Some article title here", n=n), now=T0 + n) is None


def test_short():
    f = ItemFilter()
    for i, t in enumerate(["lol", "yes!", "gm", "🔥🔥", "Agreed!"]):
        assert f.check(post(t, did=f"did:plc:{i}"), now=T0) == "short", t


def test_cjk_four_chars_is_enough():
    f = ItemFilter()
    assert f.check(post("今日は晴れ", did="did:plc:a"), now=T0) is None
    assert f.check(post("ありがとう", did="did:plc:b"), now=T0) is None
    assert f.check(post("好的", did="did:plc:c"), now=T0) == "short"


def test_spam_patterns():
    f = ItemFilter()
    spam = [
        "#a #b #c #d #e #f #g",
        "#one #two #three #four",
        "FREE AIRDROP claim your tokens now before it ends, great community",
        "follow back everyone who follows me gets a follow back",
        "dm me for promo and collab rates today",
        "https://spam.example/abc",
        "wow https://spam.example/abc",
        "no" + "o" * 40 + " way that happened to me today",
        "🎉" * 25,
        "Join our telegram for signals https://x.co/now with lots of other words",
        "Check out this signal channel t.me/scamchannel today everyone",
    ]
    for i, t in enumerate(spam):
        assert f.check(post(t, did=f"did:plc:{i}"), now=T0) == "spam", t


def test_spam_conservative():
    f = ItemFilter()
    ok = [
        "Great read on the history of crypto regulation https://example.com/article and why it matters",
        "New painting finished today, oil on canvas, took three weeks #art #painting",
        "Please DM me if you want the recipe, happy to share it with anyone interested",
        "Hahahahahaha that was great, I can't believe it happened again",
        "Tickets for the pre-sale open on Friday, get ready everyone who wants to go",
        "Nooooooo way that just happened to my team again tonight",
    ]
    for i, t in enumerate(ok):
        assert f.check(post(t, did=f"did:plc:{i}"), now=T0) is None, t
    long_post = " ".join(["word"] * 80) + " #a #b #c #d #e #f"
    assert f.check(post(long_post, did="did:plc:long"), now=T0) is None  # tags are a small part of a long post


def test_spam_not_applied_to_wikipedia():
    f = ItemFilter()
    assert f.check(wiki("Airdrop (cryptocurrency) — #a #b #c #d #e #f #g"), now=T0) is None


def test_removed_share():
    f = ItemFilter()
    assert f.removed_share(now=T0) == {r: 0.0 for r in REASONS}
    f.check(post(LONG, did="did:plc:a"), now=T0)
    f.check(post(LONG, did="did:plc:b"), now=T0)  # duplicate
    f.check(post("lol", did="did:plc:c"), now=T0)  # short
    f.check(post("Another perfectly normal post about the weather in town today", did="did:plc:d"), now=T0)
    s = f.removed_share(now=T0 + 1)
    assert set(s) == set(REASONS)
    assert s["duplicate"] == 0.25 and s["short"] == 0.25 and s["spam"] == 0.0 and s["bot"] == 0.0
    # outside the window nothing counts
    assert f.removed_share(now=T0 + 100) == {r: 0.0 for r in REASONS}


def test_memory_bounded():
    f = ItemFilter(dup_max_entries=500, bot_max_accounts=300, history_s=120)
    rng = random.Random(1)
    for i in range(6000):
        ts = T0 + i * 0.1
        f.check(post(rand_text(rng), did=f"did:plc:{i}", rkey=str(i), ts=ts), now=ts)
        if i % 100 == 0:
            sz = f.sizes()
            assert sz["dup_entries"] <= 500
            assert sz["accounts"] <= 300
    sz = f.sizes()
    assert sz["dup_entries"] == 500
    assert sz["dup_exact"] == sz["dup_entries"]
    assert sz["dup_bucket_keys"] <= 500 * f._bands
    assert sz["stat_buckets"] <= 121


def test_blocked_accounts_bounded_and_expire():
    f = ItemFilter(bot_max_blocked=20)
    rng = random.Random(3)
    for k in range(60):
        for i in range(10):
            f.check(post(rand_text(rng), did=f"did:plc:b{k}", rkey=str(i)), now=T0 + k)
    assert 0 < f.sizes()["blocked"] <= 20
    for i in range(600):  # time passes, sweeps run
        f.check(post(rand_text(rng), did=f"did:plc:n{i}", rkey=str(i)), now=T0 + 1000 + i)
    assert f.sizes()["blocked"] == 0


def test_check_is_fast():
    f = ItemFilter()
    rng = random.Random(2)
    items = [post(rand_text(rng, 20), did=f"did:plc:{i}", rkey=str(i), ts=T0 + i * 0.01) for i in range(3000)]
    t = time.process_time()
    for it in items:
        f.check(it, now=it.ts_ingest)
    per = (time.process_time() - t) / len(items)
    assert per < 0.002  # generous for a loaded machine; typical is ~0.3 ms


def test_nsfw_text_and_links():
    f = ItemFilter()
    leaked = (
        "My screen time is up 200% since I found this streaming platform.\n\nNo ads. No popups. "
        "Just clean HD streaming that works on every device.\n\nYou're welcome:\nhttps://pornlevels.com/top/best-milf-videos"
    )
    nsfw = [
        leaked,
        "Found a streaming site with zero ads, no signup, instant HD playback: streamhub.example/top/best-milf-videos",
        "New set is up for subscribers tonight, link in bio #nsfw #lewd",
        "Watch my free show now 👉 camsoda.com/someone",
        "エロ動画まとめはこちら",
    ]
    for i, t in enumerate(nsfw):
        assert f.check(post(t, did=f"did:plc:n{i}"), now=T0) == "nsfw", t
    linked = Item(
        id="bsky:at://did:plc:card/app.bsky.feed.post/r1", source="bluesky", kind="post",
        ts_event=T0, ts_ingest=T0, text="Totally normal streaming site with great engineering behind it",
        meta={"links": ["https://www.xvideos.example/video/1"]},
    )
    assert f.check(linked, now=T0) == "nsfw"
    assert f.check(wiki("Pornhub — /* History */ copyedit"), now=T0) == "nsfw"


def test_nsfw_conservative():
    f = ItemFilter()
    kept = [
        "Essex and Sussex county councils both voted against the new housing targets today",
        "The analysis of the new budget shows a shortfall of around two billion dollars",
        "Order number CR XXXX is a placeholder until the parts arrive from the supplier",
        "Graduated summa cum laude from the university after four very long years of study",
        "Reading about Jerome Powell and the latest Federal Reserve rate decision this week",
    ]
    for i, t in enumerate(kept):
        assert f.check(post(t, did=f"did:plc:k{i}"), now=T0) is None, t


def test_nsfw_link_words_need_boundaries_and_bad_meta_is_ignored():
    f = ItemFilter()
    kept = [
        "New rules for the county council are in this story https://www.nytimes.com/2026/sexy-new-law",
        "Milford town meeting tonight about the school budget: milford.gov/meetings/2026",
    ]
    for i, t in enumerate(kept):
        assert f.check(post(t, did=f"did:plc:b{i}"), now=T0) is None, t
    for i, meta in enumerate([None, {"links": "https://xvideos.example"}, {"links": [None, 3]}]):
        it = post(LONG + f" variant number {i} with more words", did=f"did:plc:m{i}")
        it.meta = meta
        assert f.check(it, now=T0) != "nsfw"


def test_bare_link_scan_is_fast_on_long_dotted_text():
    f = ItemFilter()
    t0 = time.perf_counter()
    f.check(wiki("a." * 20000), now=T0)
    f.check(wiki("a-" * 20000 + "/"), now=T0)
    assert time.perf_counter() - t0 < 0.5
