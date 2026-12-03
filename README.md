# Attention Galaxy

A 3D galaxy of what Bluesky and Wikipedia are talking about right now. Topics are found automatically from the posts and edits themselves, not from a fixed list.

Project page and recorded demo: [maxwell-vanderbeek.me/projects/attention-galaxy](https://maxwell-vanderbeek.me/projects/attention-galaxy/)

## What it does

Every Bluesky post and Wikipedia edit that gets through the filters shows up as a particle. It flies into a cluster of similar posts. Each cluster is a topic with its own colour, shape and label. Topics grow, glow and fade as people talk about them more or less. New topics appear while you watch, and topics that go quiet or overlap are retired or merged.

Topics get a short readable name written by Claude Haiku (for example "Plane-spotting alerts" instead of `icao · flt · flightaware`) when an Anthropic API key is set; without one they keep their keyword labels.

Click a topic to open a panel with its label, posts per minute, the Bluesky and Wikipedia mix, and three sample posts. Posts in other languages can be translated to English on demand. A status chip shows the connection state and how much of the stream is being embedded.

## How it works

```
Jetstream (WebSocket) ─┐
                       ├─> connectors ─> raw log (hourly .ndjson.zst)
Wikimedia SSE ─────────┘        │
                                v
              filters ─> embed ─> topics (assign + discover) ─> FastAPI /ws
                                                                    │
                                           React + three.js galaxy <┘
```

Live feeds, both keyless:

- Bluesky Jetstream, `app.bsky.feed.post` creates and deletes (`connectors/jetstream.py`). It fails over between the us-east and us-west hosts and drops posts with adult self-labels.
- Wikimedia EventStreams `recentchange` over SSE (`connectors/wikimedia.py`). It keeps article edits and new articles, and drops bots, Wikidata and Commons.

Pipeline, all in `attention-galaxy/backend/galaxy/`:

1. `rawlog.py` writes every item to an hourly zstd file, so any hour can be replayed later.
2. `filters.py` removes duplicates (MinHash), spam, bot floods and very short posts.
3. `embed.py` turns text into vectors on the CPU. The default is the model2vec model `potion-multilingual-128M`. A MiniLM ONNX model is available with `GALAXY_EMBEDDER=minilm`. The queue is bounded and drops the oldest items, so a spike thins the stream instead of lagging.
4. `cluster.py` assigns items to topics and discovers new ones.
5. `namer.py` asks Claude Haiku (`claude-haiku-5-5`) for a 2-5 word name when a topic is born and again when its keywords change, off the hot path, at most once per topic per 5 minutes and 60 calls an hour; fading topics are skipped. Calls, tokens and estimated cost are logged and shown in `/api/health`.
6. `api.py` serves a WebSocket (`/ws`) with item deltas and topic snapshots, plus `/api/items`, `/api/translate` and `/api/health`. The message contract is in `attention-galaxy/docs/schemas.md`.
7. The frontend (`frontend/src/net/`, `frontend/src/galaxy/`) draws it with react-three-fiber, with bloom, a Blender-baked nebula backdrop and sprites.

Topic discovery in plain terms:

- A new item joins the nearest live topic if it is close enough and shares one of the topic's anchor words. Otherwise it waits in an unassigned buffer, shown as dust.
- Anchor words are words that many items in a topic use and that are much rarer in recent text of the same script. They are what stops a "topic" from being just a language or a mood.
- Every 30 seconds the buffer is reduced with PCA and clustered with HDBSCAN. A group becomes a topic only if most of its items carry an anchor word. The anchors are also the topic's label.
- Each topic sets its own join threshold from how tight its founding members were. This keeps the thresholds independent of the embedding model.
- Topics merge when most of the smaller one would qualify for the bigger. They retire after decaying below a floor and sitting idle. Weights decay with a 30 minute half-life, so the view shows now, not today.

Live and replay modes:

- Live: `galaxy.run --live` connects to both feeds, records them, and serves the galaxy.
- Server replay: `galaxy.run --replay data/raw --hour ...` feeds a recorded UTC hour back through the same pipeline.
- Static replay: `galaxy.export_replay` runs one recorded hour offline on a virtual clock and writes every WebSocket message to a gzipped NDJSON file (text cut to 280 characters). The frontend plays that file back in the browser with speed controls (`frontend/src/net/replay.ts`). No backend, no socket. Setting `VITE_BASE` lets the build live under a sub-path. A copy of this build is served under `/galaxy/` on Max's portfolio site, which plays a recorded hour instead of the live feed.

## Stack

- Backend: Python 3.14, FastAPI, uvicorn, websockets, httpx, model2vec, fastembed, scikit-learn (PCA, HDBSCAN), numpy, zstandard, CTranslate2 (on-demand translation), anthropic SDK (topic names).
- Frontend: TypeScript, React 19, three.js, react-three-fiber, drei, postprocessing, Vite, oxlint.
- Assets: nebula and sprites baked in Blender (`attention-galaxy/assets/`).

## Run it locally

Needs Python 3 and Node. The Makefile expects the virtualenv at `attention-galaxy/backend/.venv`.

```bash
cd attention-galaxy
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
(cd frontend && npm install)
```

Live, in two terminals:

```bash
make api    # backend on ws://localhost:8765/ws
make web    # frontend on http://localhost:5173
```

The first run downloads the embedding model. It is cached under `~/.cache`. The galaxy needs about a minute of data before the first topics appear.

No network? `http://localhost:5173/?mock=1` uses a fake feed built into the frontend.

Replay a recorded hour. Live runs write the raw log to `data/raw`, which is git-ignored, so you need to record one first.

```bash
make replay HOUR=2026-11-30T17 SPEED=1
```

Build the static replay (no backend):

```bash
make replay-export HOUR=2026-11-30T21
make replay-build BASE=/galaxy/
```

The repo already holds an exported replay at `attention-galaxy/frontend/replay/replay.ndjson.gz`, so `make replay-build` works without a recording.

Environment variables (all optional):

- `GALAXY_EMBEDDER`: `potion` (default) or `minilm`.
- `GALAXY_THREADS`: cap on BLAS and OpenMP threads, default 2.
- `GALAXY_NICE`: process priority, default 10.
- `GALAXY_RAW`: raw log directory for `bench.translate_bench`.
- `ANTHROPIC_API_KEY` (or an `ant auth login` profile): turns on Claude Haiku topic names, live and in `make replay-export` (which bakes the names into the replay file; `--no-names` skips them).
- `GALAXY_NAMER`: `0` turns topic names off. `GALAXY_NAMER_MODEL` picks the model (default `claude-haiku-5-5`), `GALAXY_NAMER_PER_HOUR` the hourly call cap (default 60; 240 for an export).

The backend is deliberately light on CPU (2 threads, niced, 30 fps render cap), because it was built on a laptop that also runs the browser.

## Tests and benchmarks

```bash
cd attention-galaxy
make test                       # pytest for the backend, then the frontend type-check and build
(cd backend && .venv/bin/python -m pytest -q)   # backend only
```

The backend suite has 95 tests (connectors, filters, text, embedder, clustering, API, replay export, translation, topic names). None of them call the Claude API.

Benchmarks run on recorded data, from `attention-galaxy/backend`:

```bash
.venv/bin/python -m bench.embed_bench --models minilm,potion --rounds 3
.venv/bin/python -m bench.topic_eval 2026-11-30T19
.venv/bin/python -m bench.translate_bench
```

`embed_bench` compares embedder speed, memory and neighbour overlap. `topic_eval` replays an hour at full speed and prints topic counts, stability and the top topics with sample texts.

## Status

Built solo by Max Vanderbeek. The first plan (`attention-galaxy/PLAN.md`) also covers a globe, a cross-source event timeline and edit-war detection. Those are not built. What is here is the live Bluesky and Wikipedia galaxy with topic discovery and replay. The feed survey that picked these sources is in `reports/`.
