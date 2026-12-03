"""ItemFilter: drops noise before embedding (duplicates, spam, bot floods, too-short posts).

Reasons returned by `check`: "duplicate", "spam", "bot", "short", "nsfw". Every structure is bounded:
the duplicate index holds at most `dup_max_entries` posts for `dup_ttl_s` seconds, the per-account
rate tracker only keeps accounts seen in the last `bot_window_s` seconds (capped at `bot_max_accounts`),
blocked accounts expire after `bot_block_s`, and the removed-share counters are per-second buckets.
"""
from __future__ import annotations

import hashlib
import itertools
import re
import time
from collections import OrderedDict, deque
from typing import Optional

import numpy as np

from .schema import Item
from .text import count_cjk_chars, tokenize

REASONS = ("duplicate", "spam", "bot", "short", "nsfw")

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MENTION_RE = re.compile(r"@[\w.\-]+")
_NON_LETTER_RE = re.compile(r"[\W\d_]+", re.UNICODE)
_HASHTAG_RE = re.compile(r"(?<!\w)#\w+", re.UNICODE)
_EMOJI_RE = re.compile("[\U0001f300-\U0001faff☀-➿⭐⭕️]")
# One non-separator character repeated 30+ times ("!!!!!...", "aaaaa..."); shorter runs ("nooooo") are normal chatter.
_CHAR_REPEAT_RE = re.compile(r"([^\s\-=_*.~#])\1{29,}")
_PROMO_RE = re.compile(
    r"airdrop|follow ?back|\bf4f\b|follow for follow|\bdm (?:me|us) (?:for|to)\b"
    r"|\bt\.me/|join (?:my|our|the) (?:telegram|whatsapp|discord)"
    r"|only ?fans|buy (?:cheap )?followers|guaranteed (?:profit|returns?)"
    r"|free (?:crypto|bitcoin|btc|usdt|eth|nft)s?\b",
    re.IGNORECASE,
)

_ADULT_TEXT_RE = re.compile(
    r"(?<!\w)(?:porn\w*|xxx|nsfw|milfs?|hentai|nudes|onlyfans|fansly|sexting|camgirls?|cam ?girls?"
    r"|blowjobs?|handjobs?|creampies?|gangbangs?|deepthroat\w*|cumshots?|horny|pussy|boobs|titties"
    r"|anal sex|sex ?tapes?|sex ?cams?|dick ?pics?|lewds?|rule ?34)(?!\w)"
    r"|エロ(?!ー)|セフレ",
    re.IGNORECASE,
)
_ADULT_LINK_RE = re.compile(
    r"porn|hentai|nsfw|onlyfans|fansly|xvideos|xhamster|chaturbate|stripchat|camsoda|livejasmin"
    r"|brazzers|redtube|spankbang|rule34|sexcams?|sextapes?"
    r"|(?<![a-z])(?:xxx|milfs?|nudes?)(?![a-z])",
    re.IGNORECASE,
)
_BARE_LINK_RE = re.compile(r"(?<![\w.-])[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}/\S*", re.IGNORECASE)
_NSFW_SCAN_CHARS = 3000
_MAX_META_LINKS = 10

_P = (1 << 31) - 1  # prime modulus for the MinHash permutations; products stay below 2**62
_SHINGLE = 5


def _did_of(item_id: str) -> Optional[str]:
    """`bsky:at://{did}/app.bsky.feed.post/{rkey}` -> did."""
    if not item_id.startswith("bsky:at://"):
        return None
    end = item_id.find("/", 10)
    return item_id[10:end] if end > 10 else None


def normalize(text: str) -> str:
    """Lowercase, strip URLs, @mentions, digits and punctuation, collapse whitespace."""
    text = _MENTION_RE.sub(" ", _URL_RE.sub(" ", text.lower()))
    return _NON_LETTER_RE.sub(" ", text).strip()


class ItemFilter:
    def __init__(
        self,
        *,
        dup_ttl_s: float = 600.0,
        dup_max_entries: int = 20_000,
        dup_min_chars: int = 20,
        dup_jaccard: float = 0.8,
        minhash_perms: int = 64,
        lsh_rows: int = 4,
        bot_max_posts: int = 8,
        bot_window_s: float = 60.0,
        bot_block_s: float = 600.0,
        bot_max_accounts: int = 50_000,
        bot_max_blocked: int = 10_000,
        short_min_tokens: int = 3,
        short_min_letters: int = 20,
        short_min_cjk_chars: int = 4,
        short_wiki_min_letters: int = 3,
        spam_max_hashtags: int = 5,
        spam_hashtag_share: float = 0.5,
        spam_long_post_tag_share: float = 0.15,
        spam_many_hashtags: int = 12,
        spam_link_min_letters: int = 6,
        spam_max_emoji: int = 20,
        history_s: int = 300,
        seed: int = 12345,
    ) -> None:
        if minhash_perms % lsh_rows:
            raise ValueError("minhash_perms must be a multiple of lsh_rows")
        self.dup_ttl_s = dup_ttl_s
        self.dup_max_entries = dup_max_entries
        self.dup_min_chars = dup_min_chars
        # MinHash agreement estimates Jaccard with noise; accept a little under the target so true
        # near-copies are not missed, while LSH + this check still reject clearly different posts.
        self._sig_threshold = max(0.0, dup_jaccard - 0.05)
        self.bot_max_posts = bot_max_posts
        self.bot_window_s = bot_window_s
        self.bot_block_s = bot_block_s
        self.bot_max_accounts = bot_max_accounts
        self.bot_max_blocked = bot_max_blocked
        self.short_min_tokens = short_min_tokens
        self.short_min_letters = short_min_letters
        self.short_min_cjk_chars = short_min_cjk_chars
        self.short_wiki_min_letters = short_wiki_min_letters
        self.spam_max_hashtags = spam_max_hashtags
        self.spam_hashtag_share = spam_hashtag_share
        self.spam_long_post_tag_share = spam_long_post_tag_share
        self.spam_many_hashtags = spam_many_hashtags
        self.spam_link_min_letters = spam_link_min_letters
        self.spam_max_emoji = spam_max_emoji
        self.history_s = history_s

        rng = np.random.default_rng(seed)
        self._perm_a = rng.integers(1, _P, size=minhash_perms, dtype=np.uint64)
        self._perm_b = rng.integers(0, _P, size=minhash_perms, dtype=np.uint64)
        self._bands = minhash_perms // lsh_rows

        # duplicate index
        self._next_id = 0
        self._order: deque[int] = deque()  # entry ids, oldest first
        self._entries: dict[int, tuple[float, int, np.ndarray, list[int]]] = {}
        self._exact: dict[int, int] = {}  # text hash -> entry id
        self._buckets: list[dict[int, list[int]]] = [{} for _ in range(self._bands)]

        # bot tracking
        self._recent: OrderedDict[str, deque[float]] = OrderedDict()  # did -> post times, by last activity
        self._blocked: dict[str, float] = {}  # did -> blocked until
        self._sweep_n = 0

        # removed-share counters: per-second buckets [second, checked, one count per reason]
        self._stats: deque[list[int]] = deque()

    # ---- public -------------------------------------------------------------
    def check(self, item: Item, now: Optional[float] = None) -> Optional[str]:
        if item.kind == "delete":
            return None
        if now is None:
            now = time.time()
        reason = self._classify(item, now)
        self._count(now, reason)
        return reason

    def removed_share(self, now: Optional[float] = None, window_s: float = 60.0) -> dict[str, float]:
        if now is None:
            now = time.time()
        window_s = min(window_s, self.history_s)
        cutoff = now - window_s
        total = 0
        counts = [0] * len(REASONS)
        for b in self._stats:
            if b[0] > cutoff and b[0] <= now:
                total += b[1]
                for i in range(len(REASONS)):
                    counts[i] += b[2 + i]
        return {r: (counts[i] / total if total else 0.0) for i, r in enumerate(REASONS)}

    # ---- internals ----------------------------------------------------------
    def _count(self, now: float, reason: Optional[str]) -> None:
        sec = int(now)
        st = self._stats
        if not st or st[-1][0] != sec:
            if st and sec < st[-1][0]:  # clock went backwards (replay): fold into the newest bucket
                sec = st[-1][0]
            else:
                st.append([sec, 0] + [0] * len(REASONS))
        while st[0][0] <= sec - self.history_s:
            st.popleft()
        b = st[-1]
        b[1] += 1
        if reason is not None:
            b[2 + REASONS.index(reason)] += 1

    def _classify(self, item: Item, now: float) -> Optional[str]:
        text = item.text or ""
        bluesky = item.source == "bluesky"
        if bluesky and self._is_bot(item.id, now):
            return "bot"
        if self._is_nsfw(text, item.meta):
            return "nsfw"
        if bluesky and self._is_spam(text):  # before "short": a bare link is spam, not just short
            return "spam"
        if self._is_short(text, bluesky):
            return "short"
        if bluesky and self._is_duplicate(text, now):
            return "duplicate"
        return None

    # bot
    def _is_bot(self, item_id: str, now: float) -> bool:
        did = _did_of(item_id)
        if did is None:
            return False
        self._expire_accounts(now)
        until = self._blocked.get(did)
        if until is not None:
            if until > now:
                return True
            del self._blocked[did]
        times = self._recent.get(did)
        if times is None:
            times = self._recent[did] = deque(maxlen=self.bot_max_posts + 1)
            if len(self._recent) > self.bot_max_accounts:
                self._recent.popitem(last=False)
        else:
            self._recent.move_to_end(did)
        cutoff = now - self.bot_window_s
        while times and times[0] <= cutoff:
            times.popleft()
        times.append(now)
        if len(times) > self.bot_max_posts:
            if len(self._blocked) >= self.bot_max_blocked:
                self._blocked.pop(min(self._blocked, key=self._blocked.get))
            self._blocked[did] = now + self.bot_block_s
            del self._recent[did]
            return True
        return False

    def _expire_accounts(self, now: float) -> None:
        cutoff = now - self.bot_window_s
        rec = self._recent
        while rec:
            did = next(iter(rec))
            t = rec[did]
            if t and t[-1] > cutoff:
                break
            del rec[did]
        # blocked accounts are few; sweep them occasionally
        self._sweep_n += 1
        if self._blocked and self._sweep_n % 256 == 0:
            for did in [d for d, u in self._blocked.items() if u <= now]:
                del self._blocked[did]

    # short
    def _is_short(self, text: str, bluesky: bool = True) -> bool:
        if not bluesky:
            # Wikipedia text is an article title (+ edit summary): a short title still places by meaning.
            return sum(c.isalpha() for c in text) < self.short_wiki_min_letters
        tokens = tokenize(text)
        if len(tokens) >= self.short_min_tokens:
            return False
        if count_cjk_chars(text) >= self.short_min_cjk_chars:
            return False
        letters = sum(c.isalpha() for c in _MENTION_RE.sub("", _URL_RE.sub("", text)))
        return letters < self.short_min_letters

    # spam
    def _is_spam(self, text: str) -> bool:
        tags = len(_HASHTAG_RE.findall(text))
        bare = _URL_RE.sub(" ", text)
        if tags > self.spam_max_hashtags:
            # A real long post can end in a block of tags; only drop it when tags are a real part of it.
            if tags >= self.spam_many_hashtags or tags >= self.spam_long_post_tag_share * len(bare.split()):
                return True
        if tags >= 4 and tags > self.spam_hashtag_share * len(bare.split()):
            return True
        if _PROMO_RE.search(text):
            return True
        if bare != text:  # has a link: spam when almost nothing else is written
            if sum(c.isalpha() for c in _MENTION_RE.sub("", _HASHTAG_RE.sub("", bare))) < self.spam_link_min_letters:
                return True
        if _CHAR_REPEAT_RE.search(text):
            return True
        if len(_EMOJI_RE.findall(text)) >= self.spam_max_emoji:
            return True
        return False

    # nsfw
    def _is_nsfw(self, text: str, meta) -> bool:
        text = text[:_NSFW_SCAN_CHARS]
        if _ADULT_TEXT_RE.search(text):
            return True
        links = meta.get("links") if isinstance(meta, dict) else None
        meta_links = [x for x in links[:_MAX_META_LINKS] if isinstance(x, str)] if isinstance(links, list) else []
        found = itertools.chain(_URL_RE.findall(text), _BARE_LINK_RE.findall(text), meta_links)
        return any(_ADULT_LINK_RE.search(link) for link in found)

    # duplicate
    def _is_duplicate(self, text: str, now: float) -> bool:
        norm = normalize(text)
        if len(norm) < self.dup_min_chars:
            return False
        self._evict(now)
        h = int.from_bytes(hashlib.blake2b(norm.encode(), digest_size=8).digest(), "little")
        if h in self._exact:
            return True
        sig = self._minhash(norm)
        keys = [hash(row.tobytes()) for row in sig.reshape(self._bands, -1)]
        seen: set[int] = set()
        for band, key in enumerate(keys):
            for eid in self._buckets[band].get(key, ()):
                if eid in seen:
                    continue
                seen.add(eid)
                if np.count_nonzero(self._entries[eid][2] == sig) >= self._sig_threshold * len(sig):
                    return True
        self._insert(h, sig, keys, now)
        return False

    def _minhash(self, norm: str) -> np.ndarray:
        n = len(norm)
        if n <= _SHINGLE:
            shingles = [norm]
        else:
            shingles = {norm[i : i + _SHINGLE] for i in range(n - _SHINGLE + 1)}
        h = np.fromiter((hash(s) % _P for s in shingles), dtype=np.uint64, count=len(shingles))
        sig = ((h[:, None] * self._perm_a + self._perm_b) % _P).min(axis=0)
        return sig.astype(np.uint32)

    def _insert(self, h: int, sig: np.ndarray, keys: list[int], now: float) -> None:
        eid = self._next_id
        self._next_id += 1
        self._entries[eid] = (now, h, sig, keys)
        self._exact[h] = eid
        for band, key in enumerate(keys):
            self._buckets[band].setdefault(key, []).append(eid)
        self._order.append(eid)
        self._evict(now)

    def _evict(self, now: float) -> None:
        cutoff = now - self.dup_ttl_s
        order = self._order
        while order and (len(order) > self.dup_max_entries or self._entries[order[0]][0] <= cutoff):
            eid = order.popleft()
            _, h, _, keys = self._entries.pop(eid)
            if self._exact.get(h) == eid:
                del self._exact[h]
            for band, key in enumerate(keys):
                bucket = self._buckets[band][key]
                bucket.remove(eid)
                if not bucket:
                    del self._buckets[band][key]

    # introspection for tests
    def sizes(self) -> dict[str, int]:
        return {
            "dup_entries": len(self._entries),
            "dup_exact": len(self._exact),
            "dup_bucket_keys": sum(len(b) for b in self._buckets),
            "accounts": len(self._recent),
            "blocked": len(self._blocked),
            "stat_buckets": len(self._stats),
        }
