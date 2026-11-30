"""Shared connector plumbing."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import AsyncIterator, Callable, Optional

from ..schema import Item

log = logging.getLogger("galaxy.connectors")

GapSink = Callable[[str, float, float, str], None]


class Connector:
    """A source of Items. `names` lists the Item.source values it can produce."""

    names: tuple[str, ...] = ()
    connected: bool = False

    def __init__(self, gap_sink: Optional[GapSink] = None):
        self.gap_sink = gap_sink

    def record_gap(self, source: str, t_from: float, t_to: float, reason: str) -> None:
        log.warning("gap %s %.1fs: %s", source, t_to - t_from, reason)
        if self.gap_sink:
            try:
                self.gap_sink(source, t_from, t_to, reason)
            except Exception:  # never let gap bookkeeping kill a connector
                log.exception("gap sink failed")

    def stream(self) -> AsyncIterator[Item]:  # pragma: no cover - interface
        raise NotImplementedError


def file_gap_sink(path: Path) -> GapSink:
    def sink(source: str, t_from: float, t_to: float, reason: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"source": source, "from": round(t_from, 3),
                                "to": round(t_to, 3), "reason": reason}) + "\n")

    return sink


def now() -> float:
    return time.time()
