"""Entry point: python -m galaxy.run --live | --replay DIR --hour YYYY-MM-DDTHH --speed N"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import uvicorn

from .api import LazyEmbedder, create_app
from .connectors.base import file_gap_sink
from .connectors.jetstream import JetstreamConnector
from .connectors.wikimedia import WikimediaConnector
from .embed import Embedder
from .rawlog import DEFAULT_RAW_DIR, RawLogWriter
from .replay import ReplayConnector


def build_app(args: argparse.Namespace):
    embedder = LazyEmbedder(Embedder)
    if args.replay:
        conn = [ReplayConnector(Path(args.replay), args.hour, args.speed)]
        return create_app(conn, embedder, mode="replay", rawlog=None)
    raw_dir = Path(args.raw_dir)
    sink = file_gap_sink(raw_dir / "gaps.ndjson")
    conns = [JetstreamConnector(sink), WikimediaConnector(sink)]
    return create_app(conns, embedder, mode="live", rawlog=RawLogWriter(raw_dir))


def main() -> None:
    p = argparse.ArgumentParser(prog="galaxy.run")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--replay", metavar="DIR", help="raw log directory (e.g. data/raw)")
    p.add_argument("--hour", help="UTC hour to replay, YYYY-MM-DDTHH")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    if args.replay and not args.hour:
        p.error("--replay needs --hour")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(build_app(args), host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
