"""Bluesky Jetstream connector (app.bsky.feed.post create/delete)."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Optional

import websockets

from ..schema import USER_AGENT, Item
from .base import Connector, GapSink, now

log = logging.getLogger("galaxy.jetstream")

HOSTS = ["jetstream.us-east.bsky.network", "jetstream.us-west.bsky.network"]
COLLECTION = "app.bsky.feed.post"
MAX_LINKS = 10
BAD_LABELS = {"porn", "sexual", "nudity", "graphic-media", "gore"}


def _labels(record: dict) -> set[str]:
    labels = record.get("labels")
    if not isinstance(labels, dict):
        return set()
    vals = labels.get("values") or []
    return {v.get("val") for v in vals if isinstance(v, dict) and v.get("val")}


def _collect_embed(embed: Any, parts: list[str], depth: int = 0) -> None:
    """Append link-card title and image alt texts; tolerant of odd nesting."""
    if not isinstance(embed, dict) or depth > 3:
        return
    ext = embed.get("external")
    if isinstance(ext, dict) and ext.get("title"):
        parts.append(str(ext["title"]))
    imgs = embed.get("images")
    if isinstance(imgs, list):
        for im in imgs:
            if isinstance(im, dict) and im.get("alt"):
                parts.append(str(im["alt"]))
    if isinstance(embed.get("alt"), str):  # app.bsky.embed.video
        parts.append(embed["alt"])
    if isinstance(embed.get("media"), dict):  # app.bsky.embed.recordWithMedia
        _collect_embed(embed["media"], parts, depth + 1)


def collect_links(record: dict) -> list[str]:
    links: list[str] = []
    for facet in record.get("facets") or []:
        if not isinstance(facet, dict):
            continue
        for feature in facet.get("features") or []:
            if isinstance(feature, dict) and isinstance(feature.get("uri"), str):
                links.append(feature["uri"])
    embed = record.get("embed")
    for holder in (embed, embed.get("media") if isinstance(embed, dict) else None):
        ext = holder.get("external") if isinstance(holder, dict) else None
        if isinstance(ext, dict) and isinstance(ext.get("uri"), str):
            links.append(ext["uri"])
    return list(dict.fromkeys(links))[:MAX_LINKS]


def build_text(record: dict) -> str:
    parts: list[str] = []
    text = record.get("text")
    if isinstance(text, str):
        parts.append(text)
    _collect_embed(record.get("embed"), parts)
    return "\n".join(p.strip() for p in parts if p and p.strip())


def parse_message(msg: dict, ts_ingest: Optional[float] = None) -> Optional[Item]:
    """Turn one Jetstream message into an Item, or None if it is filtered out."""
    if not isinstance(msg, dict) or msg.get("kind") != "commit":
        return None
    commit = msg.get("commit")
    did = msg.get("did")
    if not isinstance(commit, dict) or not did or commit.get("collection") != COLLECTION:
        return None
    op = commit.get("operation")
    rkey = commit.get("rkey")
    if op not in ("create", "delete") or not rkey:
        return None
    ts_ingest = ts_ingest if ts_ingest is not None else now()
    ts_event = (msg.get("time_us") or ts_ingest * 1e6) / 1e6
    iid = f"bsky:at://{did}/{COLLECTION}/{rkey}"
    url = f"https://bsky.app/profile/{did}/post/{rkey}"
    if op == "delete":
        return Item(iid, "bluesky", "delete", ts_event, ts_ingest, "", None, url, {})
    record = commit.get("record")
    if not isinstance(record, dict) or _labels(record) & BAD_LABELS:
        return None
    text = build_text(record)
    if not text:
        return None
    langs = record.get("langs")
    lang = langs[0] if isinstance(langs, list) and langs and isinstance(langs[0], str) else None
    links = collect_links(record)
    return Item(iid, "bluesky", "post", ts_event, ts_ingest, text, lang, url, {"links": links} if links else {})


class JetstreamConnector(Connector):
    names = ("bluesky",)

    def __init__(self, gap_sink: Optional[GapSink] = None, hosts: Optional[list[str]] = None):
        super().__init__(gap_sink)
        self.hosts = hosts or HOSTS

    async def stream(self) -> AsyncIterator[Item]:
        backoff = 1.0
        host_i = 0
        gap_start: Optional[float] = None
        reason = ""
        while True:
            host = self.hosts[host_i % len(self.hosts)]
            url = f"wss://{host}/subscribe?wantedCollections={COLLECTION}"
            got_message = False
            try:
                async with websockets.connect(
                    url, additional_headers={"User-Agent": USER_AGENT},
                    max_size=2**24, ping_interval=20, ping_timeout=30,
                    open_timeout=15, compression=None,
                ) as ws:
                    log.info("connected to %s", host)
                    async for raw in ws:
                        if not got_message:
                            got_message = True
                            self.connected = True
                            backoff = 1.0
                            if gap_start is not None:
                                self.record_gap("bluesky", gap_start, now(), reason)
                                gap_start = None
                        try:
                            msg = json.loads(raw)
                        except ValueError:
                            continue
                        item = parse_message(msg)
                        if item is not None:
                            yield item
                reason = "disconnect: closed by server"
            except asyncio.CancelledError:
                raise
            except Exception as e:  # network or protocol errors
                reason = f"disconnect: {type(e).__name__}: {e}"[:200]
            self.connected = False
            if gap_start is None:
                gap_start = now()
            log.warning("jetstream %s down (%s); retry in %.0fs", host, reason, backoff)
            host_i += 1  # fail over to the other region
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30.0)
