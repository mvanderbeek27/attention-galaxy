"""Replay a recorded hour at N x real time.

Timing choice: items are merged by their original ts_ingest and emitted so that
original gaps shrink by `speed`. ts_ingest/ts_event are REWRITTEN to wall-clock
time (ts_event keeps its original offset from ts_ingest, divided by speed), so
lag_ms and rates behave exactly as in live mode. The original recorded time is
reported as the extra field `replay_t` in `status`.
"""
from __future__ import annotations

import asyncio
import heapq
import logging
import time
from pathlib import Path
from typing import AsyncIterator, Optional

from .connectors.base import Connector
from .rawlog import read_hour
from .schema import Item

log = logging.getLogger("galaxy.replay")

SOURCES = ("bluesky", "wikipedia")


class ReplayConnector(Connector):
    names = SOURCES

    def __init__(self, raw_dir: Path, hour: str, speed: float = 1.0):
        super().__init__(None)
        self.raw_dir = Path(raw_dir)
        self.hour = hour
        self.speed = max(speed, 0.01)
        self.original_t: Optional[float] = None  # recorded time of the item just emitted

    async def stream(self) -> AsyncIterator[Item]:
        streams = [read_hour(self.raw_dir, s, self.hour) for s in SOURCES]
        merged = heapq.merge(*streams, key=lambda it: it.ts_ingest)
        self.connected = True
        t0_wall = time.time()
        t0_rec: Optional[float] = None
        n = 0
        try:
            for item in merged:
                if t0_rec is None:
                    t0_rec = item.ts_ingest
                due = t0_wall + (item.ts_ingest - t0_rec) / self.speed
                delay = due - time.time()
                if delay > 0:
                    await asyncio.sleep(delay)
                elif n % 200 == 0:
                    await asyncio.sleep(0)  # behind schedule: still yield to the loop
                self.original_t = item.ts_ingest
                rec_lag = item.ts_ingest - item.ts_event
                item.ts_ingest = time.time()
                item.ts_event = item.ts_ingest - rec_lag / self.speed
                n += 1
                yield item
        finally:
            self.connected = False
        log.info("replay of %s finished: %d items", self.hour, n)
