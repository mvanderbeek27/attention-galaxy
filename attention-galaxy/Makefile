PY := $(CURDIR)/backend/.venv/bin/python

.PHONY: api replay web test replay-export replay-build

# Live: connect to Bluesky Jetstream + Wikimedia EventStreams, serve ws://localhost:8765/ws
api:
	cd backend && $(PY) -m galaxy.run --live

# Replay a recorded UTC hour: make replay HOUR=2026-11-30T17 [SPEED=1]
# Above ~1x the CPU embedder can't keep up and most posts are dropped (sampled).
SPEED ?= 1
replay:
	cd backend && $(PY) -m galaxy.run --replay ../data/raw --hour $(HOUR) --speed $(SPEED)

# Frontend dev server on http://localhost:5173 (proxies /ws and /api to :8765)
web:
	cd frontend && npm run dev

test:
	cd backend && $(PY) -m pytest -q
	cd frontend && npm run build

# Static recorded replay (no backend). Export one recorded UTC hour, then build dist/ that never opens a socket.
#   make replay-export HOUR=2026-11-30T21 [RAW=/path/to/data/raw] [KEEP_EVERY=1]
#   make replay-build [BASE=/galaxy/]
RAW ?= ../data/raw
KEEP_EVERY ?= 1
BASE ?= /
REPLAY_FILE := frontend/replay/replay.ndjson.gz

replay-export:
	cd backend && $(PY) -m galaxy.export_replay --raw $(RAW) --hour $(HOUR) --out ../$(REPLAY_FILE) --keep-every $(KEEP_EVERY)

replay-build:
	cd frontend && VITE_BASE=$(BASE) VITE_REPLAY_URL=replay.ndjson.gz npm run build
	cp $(REPLAY_FILE) frontend/dist/replay.ndjson.gz
