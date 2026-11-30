"""Wikimedia EventStreams (recentchange) connector over SSE."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import AsyncIterator, Optional

import httpx

from ..schema import USER_AGENT, Item
from .base import Connector, GapSink, now

log = logging.getLogger("galaxy.wikimedia")

URL = "https://stream.wikimedia.org/v2/stream/recentchange"
_LANG_RE = re.compile(r"^([a-z][a-z\-]*)\.wikipedia\.org$")
# A reconnect faster than this is the normal ~15 min server-side drop, not a gap.
GAP_THRESHOLD_S = 5.0
# Wikidata/Commons namespace-0 edits are entity ids and tool comments ("wbsetclaim"), not
# articles; they swamp the topic clusters, so they are dropped (deviation from schemas.md).
EXCLUDED_WIKIS = {"wikidatawiki", "commonswiki"}


def parse_event(ev: dict, ts_ingest: Optional[float] = None) -> Optional[Item]:
    if not isinstance(ev, dict) or ev.get("type") not in ("edit", "new"):
        return None
    if ev.get("namespace") != 0 or ev.get("bot"):
        return None
    meta = ev.get("meta") or {}
    if meta.get("domain") == "canary":
        return None
    title = ev.get("title")
    rc_id = ev.get("id")
    wiki = ev.get("wiki")
    if not title or rc_id is None or not wiki or wiki in EXCLUDED_WIKIS:
        return None
    comment = (ev.get("comment") or "").strip()
    text = f"{title} — {comment}" if comment else str(title)
    ts_ingest = ts_ingest if ts_ingest is not None else now()
    ts_event = float(ev.get("timestamp") or ts_ingest)
    m = _LANG_RE.match(ev.get("server_name") or "")
    return Item(
        id=f"wiki:{wiki}:{rc_id}", source="wikipedia", kind=ev["type"],
        ts_event=ts_event, ts_ingest=ts_ingest, text=text,
        lang=m.group(1) if m else None, url=meta.get("uri"),
        meta={"wiki": wiki, "title": title, "bot": False},
    )


class WikimediaConnector(Connector):
    names = ("wikipedia",)

    def __init__(self, gap_sink: Optional[GapSink] = None, url: str = URL):
        super().__init__(gap_sink)
        self.url = url
        self.last_event_id: Optional[str] = None

    async def stream(self) -> AsyncIterator[Item]:
        backoff = 1.0
        down_since: Optional[float] = None
        reason = ""
        timeout = httpx.Timeout(connect=15, read=90, write=15, pool=15)
        async with httpx.AsyncClient(timeout=timeout) as client:
            while True:
                headers = {"User-Agent": USER_AGENT, "Accept": "text/event-stream"}
                if self.last_event_id:
                    headers["Last-Event-ID"] = self.last_event_id
                got_data = False
                try:
                    async with client.stream("GET", self.url, headers=headers) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not got_data:
                                got_data = True
                                self.connected = True
                                backoff = 1.0
                                if down_since is not None:
                                    t = now()
                                    if t - down_since > GAP_THRESHOLD_S:
                                        self.record_gap("wikipedia", down_since, t, reason)
                                    down_since = None
                            if line.startswith("id:"):
                                self.last_event_id = line[3:].strip()
                            elif line.startswith("data:"):
                                try:
                                    ev = json.loads(line[5:])
                                except ValueError:
                                    continue
                                item = parse_event(ev)
                                if item is not None:
                                    yield item
                    reason = "stream ended by server"
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    reason = f"{type(e).__name__}: {e}"[:200]
                self.connected = False
                if down_since is None:
                    down_since = now()
                log.info("wikimedia stream ended (%s); reconnecting in %.0fs", reason, backoff)
                # Normal ~15 min drop: reconnect right away with Last-Event-ID.
                if got_data and reason == "stream ended by server":
                    continue
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30.0)
