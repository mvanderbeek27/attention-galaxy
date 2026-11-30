PY := $(CURDIR)/backend/.venv/bin/python

.PHONY: api replay web test mock

# Live: connect to Bluesky Jetstream + Wikimedia EventStreams, serve ws://localhost:8765/ws
api:
	cd backend && $(PY) -m galaxy.run --live

# Replay recorded raw logs at 20x: make replay HOUR=2026-11-30T14
replay:
	cd backend && $(PY) -m galaxy.run --replay ../data/raw --hour $(HOUR) --speed 20

# Frontend dev server on http://localhost:5173 (proxies /ws and /api to :8765)
web:
	cd frontend && npm run dev

test:
	cd backend && $(PY) -m pytest -q
	cd frontend && npm run build
