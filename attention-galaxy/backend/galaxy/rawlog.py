"""Hourly zstd-compressed NDJSON raw log: writer and reader."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

import zstandard

from .schema import Item

log = logging.getLogger("galaxy.rawlog")

# attention-galaxy/backend/galaxy/rawlog.py -> attention-galaxy/data/raw
DEFAULT_RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
FLUSH_INTERVAL_S = 5.0


def hour_key(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H")


def hour_path(raw_dir: Path, source: str, hour: str) -> Path:
    return Path(raw_dir) / source / f"{hour}.ndjson.zst"


class RawLogWriter:
    """Buffers lines per (source, hour); each flush appends one zstd frame per file."""

    def __init__(self, raw_dir: Path = DEFAULT_RAW_DIR):
        self.raw_dir = Path(raw_dir)
        self._buf: dict[tuple[str, str], list[str]] = {}
        self._cctx = zstandard.ZstdCompressor(level=3)
        self.written = 0

    def write(self, item: Item) -> None:
        key = (item.source, hour_key(item.ts_ingest))
        self._buf.setdefault(key, []).append(item.to_json())

    def flush(self) -> None:
        buf, self._buf = self._buf, {}
        for (source, hour), lines in buf.items():
            path = hour_path(self.raw_dir, source, hour)
            path.parent.mkdir(parents=True, exist_ok=True)
            data = self._cctx.compress(("\n".join(lines) + "\n").encode("utf-8"))
            with open(path, "ab") as f:
                f.write(data)
            self.written += len(lines)

    async def run(self, interval: float = FLUSH_INTERVAL_S) -> None:
        try:
            while True:
                await asyncio.sleep(interval)
                try:
                    self.flush()
                except Exception:
                    log.exception("raw log flush failed")
        finally:
            self.flush()


def read_file(path: Path) -> Iterator[Item]:
    """Yield Items from one .ndjson.zst file (all frames); tolerate a truncated tail."""
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as f:
        reader = dctx.stream_reader(f, read_across_frames=True)
        text = io.TextIOWrapper(reader, encoding="utf-8")
        try:
            for line in text:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield Item.from_json(line)
                except (ValueError, KeyError):
                    continue
        except zstandard.ZstdError as e:
            log.warning("truncated raw file %s: %s", path, e)


def read_hour(raw_dir: Path, source: str, hour: str) -> Iterator[Item]:
    path = hour_path(raw_dir, source, hour)
    if path.exists():
        yield from read_file(path)
