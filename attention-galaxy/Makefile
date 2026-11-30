PY := $(CURDIR)/backend/.venv/bin/python

.PHONY: api replay web test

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
