"""Entry point: python -m galaxy.run --live | --replay DIR --hour YYYY-MM-DDTHH --speed N"""
from __future__ import annotations

import os

# Keep the backend a polite neighbour on a laptop. These must be set before numpy, sklearn or
# onnxruntime load: their BLAS/OpenMP pools default to one thread per core, so a single PCA or
# HDBSCAN call fanned out over all 12 cores and fought the browser for CPU.
# GALAXY_THREADS overrides the cap (default 2); GALAXY_NICE the scheduling priority (default 10).
_THREADS = os.environ.get("GALAXY_THREADS", "2")
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
             "RAYON_NUM_THREADS", "TOKENIZERS_PARALLELISM"):
    os.environ.setdefault(_var, "false" if _var == "TOKENIZERS_PARALLELISM" else _THREADS)

import argparse  # noqa: E402
import logging  # noqa: E402
from pathlib import Path  # noqa: E402

import uvicorn  # noqa: E402

from .api import LazyEmbedder, create_app  # noqa: E402
from .connectors.base import file_gap_sink  # noqa: E402
from .connectors.jetstream import JetstreamConnector  # noqa: E402
from .connectors.wikimedia import WikimediaConnector  # noqa: E402
from .embed import Embedder  # noqa: E402
from .namer import namer_from_env  # noqa: E402
from .rawlog import DEFAULT_RAW_DIR, RawLogWriter  # noqa: E402
from .replay import ReplayConnector  # noqa: E402


def build_app(args: argparse.Namespace):
    embedder = LazyEmbedder(Embedder)
    namer = namer_from_env()
    if args.replay:
        conn = [ReplayConnector(Path(args.replay), args.hour, args.speed)]
        return create_app(conn, embedder, mode="replay", rawlog=None, namer=namer)
    raw_dir = Path(args.raw_dir)
    sink = file_gap_sink(raw_dir / "gaps.ndjson")
    conns = [JetstreamConnector(sink), WikimediaConnector(sink)]
    return create_app(conns, embedder, mode="live", rawlog=RawLogWriter(raw_dir), namer=namer)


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
    try:
        os.nice(int(os.environ.get("GALAXY_NICE", "10")))  # interactive apps win when CPU is short
    except (OSError, ValueError) as e:
        logging.getLogger(__name__).warning("could not lower priority: %s", e)
    logging.getLogger(__name__).info("threads capped at %s per pool, nice %d", _THREADS, os.nice(0))
    uvicorn.run(build_app(args), host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
