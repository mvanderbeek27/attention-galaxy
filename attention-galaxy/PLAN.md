# Attention Galaxy: project outline

*Drafted 2026-11-30. Status: planning, nothing built yet.*

## What it is

A live 3D "galaxy" of what the world is paying attention to right now. Every Bluesky post and Wikipedia edit becomes a particle. Each particle flies from its source into a topic cluster, and clusters swell, brighten and pulse as topics spike. Next to the galaxy, a globe shows the stories that have a location, and a cascade timeline shows how a real event spreads: a quake or news story happens, Wikipedia articles get created or edited, and Bluesky reacts. Everything comes from keyless feeds.

### What makes it more than a pretty stream
- **Live topic discovery:** sentence embeddings plus streaming clustering, so new topics appear without anyone defining them in advance.
- **Spike and novelty detection:** each topic's current rate is compared with its own baseline.
- **Cross-source cascades:** links a GDELT news event or a USGS quake to the Wikipedia and Bluesky activity that follows it, and measures how fast each platform reacts.
- **Edit-war detection:** finds Wikipedia articles with clusters of reverts.

## Data sources (all keyless, measured 2026-11-30)

| Source | How | Measured rate | Used for | Rules |
|---|---|---|---|---|
| Bluesky Jetstream | WebSocket `wss://jetstream.us-east.bsky.network/subscribe?wantedCollections=app.bsky.feed.post` (us-west as fallback) | ~77 events/s, ~48 new posts/s, ~50 KB/s; mostly English, then Japanese, Spanish, German | Main text stream | Live tail open; replay needs auth, so we keep our own log. Honour delete events. |
| Wikimedia EventStreams | SSE `https://stream.wikimedia.org/v2/stream/recentchange` (later possibly also `page-create`, `revision-create`) | ~32 events/s across all wikis (about half are categorize events, which we drop) | Edits and new articles | Descriptive User-Agent required. Reconnect every 15 min with `Last-Event-ID`. Drop `canary` events. |
| GDELT 2.0 | Poll `lastupdate.txt` every 15 min, fetch the Events and GKG files | One batch every 15 min | News events with locations, themes and tone | Open. AWS mirror reported stale, so use gdeltproject.org directly. |
| USGS + EMSC quakes | USGS GeoJSON every minute, EMSC WebSocket | A few per hour | Ground-truth events that start a cascade | Open. CC BY attribution for EMSC. |
| Wikipedia Action API | `prop=coordinates`, 50 titles per request, cached | On demand | Placing edited articles on the globe | Rate limits are tightening in 2026, so cache hard and stay under 3 concurrent requests. |

**Change from the earlier idea:** Wikipedia's anonymous edits no longer carry IP addresses. Since 2025 they show up as temporary accounts like `~2026-62768-55` (seen in the live probe), so we can't place editors on a map. Instead we place edits by the article's own coordinates, which is more meaningful anyway: you see edits about places, not editors' locations.

## Machine budget

This laptop: 12 cores, Intel Iris Xe graphics with no CUDA GPU, 13 GB RAM with only about 2 GB usually free, Python 3.14, Node 26, Docker. That leads to these decisions:
- Embeddings run on the CPU with a small quantized model (ONNX int8 through `fastembed`, or sentence-transformers with ONNX). It must keep up with ~80 items/s plus spikes of 3× or more, so Phase 3 starts with a benchmark.
- No heavy services. DuckDB plus append-only files instead of Postgres, Kafka or ClickHouse. In-process asyncio queues instead of a broker at first.
- The whole backend has a RAM budget of about 1.5 GB.
- The frontend has to hold 60 fps on Iris Xe, which means instanced or point rendering with animation done in shaders, and a hard cap of about 50k live particles.
- Use Python 3.12 through `uv`, because ML wheels can lag behind 3.14. `uv` isn't installed yet (`pacman -S uv`).

## Architecture

```
 Jetstream WS ─┐
 Wikimedia SSE ┼─► connectors ─► normalize ─► raw log (hourly .ndjson.zst)
 GDELT poll ───┤      (asyncio)      │
 USGS/EMSC ────┘                     ▼
                              text pipeline: clean → dedupe → language → embed (batched)
                                     │
                                     ▼
                         streaming clusterer ── signals (spikes, novelty, cascades, edit wars)
                                     │                    │
                                     ▼                    ▼
                                DuckDB (items, clusters, per-minute rates, events)
                                     │
                                     ▼
                     FastAPI: WebSocket (item deltas + cluster snapshots), REST (history)
                                     │
                                     ▼
            Vite + React + TypeScript: react-three-fiber galaxy · globe · timeline · panels
```

Repository layout:
```
attention-galaxy/
  backend/   connectors/ pipeline/ clustering/ signals/ api/ replay/ tests/
  frontend/  src/galaxy/ src/globe/ src/timeline/ src/panels/ src/net/
  data/      raw/ (git-ignored)   galaxy.duckdb (git-ignored)
  docs/      PLAN.md, schemas.md, decisions.md
```

## Phases

Each phase has a difficulty marker (D1 trivial to D4 hard), what "done" means, and what can run in parallel. Instead of finishing each layer fully, the plan builds a thin end-to-end slice first (milestone M1), then deepens it.

### Phase 0: Setup (D1)
- `git init`, `uv`, Python 3.12 venv, Vite React-TS app, ruff/pytest/eslint, a Makefile with `make ingest`, `make api`, `make web`, `make replay`.
- A `.env` file holding the User-Agent string (project name plus a contact), stream URLs and retention days.
- **Done when:** `make web` and `make api` both start, and the tests run (empty).

### Phase 1: Connectors and the common item schema (D3)
- One shared `Item` schema: `id, source, ts_event, ts_ingest, text, lang, url, geo?, meta{}`. Write it down in `docs/schemas.md`, since everything downstream depends on it.
- **Jetstream connector:** filter on `app.bsky.feed.post`; handle create and delete; build text from the post body plus link-card title and alt text; drop posts whose self-labels mark adult content; reconnect with backoff and fail over between us-east and us-west; record every gap (reconnects lose data because replay needs auth).
- **Wikimedia connector:** keep `edit` and `new` in namespace 0 (articles) and drop bots; text = page title + edit summary; reconnect with `Last-Event-ID` every 15 min.
- **GDELT poller:** every 15 min; parse Events (CAMEO codes, lat/long, tone) and GKG themes; dedupe by URL.
- **Quake poller:** USGS feed every minute plus the EMSC WebSocket, merged by time and distance.
- **Done when:** a 24-hour unattended run produces all four streams in the raw log, with a gap report and steady memory use.

### Phase 2: Raw log, storage and replay (D2)
- Hourly `.ndjson.zst` files per source (estimate: under 1 GB/day compressed; check this in the 24-hour run), kept 7 days.
- DuckDB tables: `items`, `clusters`, `cluster_rates_1m`, `events`, `cascades`.
- **Replay tool:** feeds a recorded hour back through the pipeline at 1× to 50× speed. This is the most important dev tool: no stream can be replayed after the fact, so every later phase is built and tested against recordings.
- Delete events also remove the post from stored data.
- **Done when:** a recorded hour replays at 20× and produces the same counts as live.

### Phase 3: Text pipeline and embeddings (D3)
- Cleaning (URLs, mentions, emoji runs), length filter, language from Bluesky `langs` or a fast detector, near-duplicate and spam removal (MinHash), and a bot heuristic for repetitive accounts.
- Embedding model: multilingual, small, 384 dimensions (a candidate is `paraphrase-multilingual-MiniLM-L12-v2`, int8 ONNX). About a quarter of posts aren't in English, so multilingual matters.
- **Benchmark first** on recorded data: items/s on this CPU, p95 delay, RAM. If it can't keep 3× headroom, fall back to sampling Bluesky (embed a share, count everything) or an English-only model.
- **Done when:** the pipeline sustains 3× the measured live rate in replay, with p95 embedding delay under 2 s.

### Phase 4: Streaming topic clustering (D4, the core research)
- **Online assignment:** compare each embedding with live cluster centroids; join the nearest above a similarity threshold, otherwise go to an "unassigned" buffer.
- **Periodic discovery:** every ~60 s, run HDBSCAN on the unassigned buffer (last ~20k items) to create new clusters; merge clusters whose centroids converge; retire clusters that decay below a floor.
- **Time decay:** cluster weights decay with a half-life of about 30 min, so the galaxy shows "now" rather than "today".
- **Labels:** c-TF-IDF keywords per cluster in v1. An optional LLM label or summary later (needs an Anthropic API key, a decision for you).
- **Evaluation** on recorded hours: topic coherence, how stable cluster identities stay minute to minute, and a manually checked sample of 50 clusters. Write down the tuned thresholds and why in `docs/decisions.md`.
- **Done when:** on three different recorded hours, most top-20 clusters are clearly one topic and identities don't churn.

### Phase 5: Signals (D3 to D4)
- **Spikes:** per-cluster rate per minute against its own EWMA baseline, with a Poisson surprise score; flag sustained spikes, not single bursts.
- **Novelty:** a newly formed cluster that grows fast (the "something just happened" signal).
- **Edit wars:** repeated reverts on the same article within a window. Check whether `revision-create` exposes revert fields before relying on it; otherwise detect undo/rollback from edit summaries and tags.
- **Cascades:** link a GDELT event or quake to Wikipedia pages created or edited and Bluesky clusters that follow it, using shared entities, place names and timing. Store reaction lags per platform. This is the most original analysis in the project.
- **Done when:** replaying a recorded hour that contains a known event (wait for a real quake or news spike and record it) produces a correct cascade with lags.

### Phase 6: Live API (D2)
- FastAPI WebSocket with two message kinds: **item deltas** (`id, source, cluster, ts, lang`; text sent on demand, capped at about 150 items/s with sampling above that) and **cluster snapshots** every 2 s (position, size, label, spike score, colour key).
- REST endpoints for history (rates for one cluster, sample items, cascade details).
- Write the message schema down so the frontend can be built against replayed mock data in parallel.
- **Done when:** a scripted client receives a steady stream during replay at 20×.

### Phase 7: The galaxy view (D4)
- react-three-fiber scene; particles as one instanced mesh or points with a custom shader (position computed on the GPU from spawn time, source gate and target cluster, so the CPU only sends start/end and time).
- **Stable layout:** reduce cluster centroids to 3D with UMAP on a rolling sample, align each refit to the previous one (Procrustes) and ease positions with springs, so clusters drift instead of jumping. This is the hardest visual problem.
- Each source has its own "gate" (Bluesky, Wikipedia, News, Quakes) on the edge of the galaxy, and particles flow from gate to cluster.
- Cluster labels with troika-three-text, shown only for the top clusters; orbit camera with fly-to on click.
- **Done when:** 30 minutes of 20× replay holds 60 fps on Iris Xe with up to 50k particles, and clusters drift smoothly.

### Phase 8: Globe, cascade timeline and panels (D3)
- **Globe:** three-globe or deck.gl GlobeView showing Wikipedia edits that have coordinates, GDELT events and quakes, with arcs from an event to the clusters it set off.
- **Cascade timeline:** for a selected event, swimlanes per platform showing when each reacted.
- **Detail panel** for a cluster or event: label, rate sparkline, sample posts and edits (text hidden behind a click), related Wikipedia pages and the cascade.
- **Filters:** source, language, time window; a replay scrubber for the last hour.
- **Done when:** a recorded cascade can be explored from the galaxy to the globe to the timeline to the posts without reloading.

### Phase 9: UX and performance pass (D3)
- Run a design review against the UX notes below and Nielsen's heuristics; colour-blind check; reduced-motion mode; profile frame time and the WebSocket backlog.
- **Done when:** the review's findings are fixed or written up as accepted trade-offs.

### Phase 10: Hardening and operations (D2)
- systemd user services for ingest and the API, with memory caps; retention cleanup; a health view (per-source rate, last event, gaps, embedding delay, queue depth); alerts when a source goes quiet.
- **Done when:** it survives a 72-hour run and a laptop sleep/wake without manual restarts.

### Phase 11: Stretch (optional)
- LLM labels and one-line summaries per cluster (needs an Anthropic key and adds cost).
- Nostr relays as another open source.
- Public deployment. That needs a server instead of the laptop and a check of Bluesky's and Wikimedia's terms for redistributing content.
- Short "recap" exports of a cascade as a video.

## Milestones

| Milestone | Phases | What you can see |
|---|---|---|
| **M1: thin slice** | 0, 1 (Bluesky + Wikipedia only), 2 (log only), 3 (unbenchmarked), naive k-means, 6, 7 (plain points) | Real posts as dots grouping into rough topics in 3D, end to end |
| **M2: real topics** | 3 benchmarked, 4 | Stable, meaningful clusters with keyword labels |
| **M3: signals** | 1 (GDELT, quakes), 5 | Spikes pulse; novelty and edit-war alerts; first cascades |
| **M4: full experience** | 7 polished, 8 | Gate-to-cluster flow, globe, cascade timeline, panels |
| **M5: solid** | 9, 10 | 60 fps, a 72-hour unattended run, UX review done |

**Parallel work:** once the `Item` schema and the WebSocket message schema are fixed (end of M1), the backend (Phases 4 and 5) and the frontend (Phases 7 and 8, against replayed data) can be built in parallel in separate git worktrees.

## UX design notes (from the Laws of UX in the vault)

- **Overview first, details on demand:** the galaxy shows the whole picture, click a cluster to zoom, and the panel gives details. That follows Shneiderman's information-seeking mantra ([[shneiderman-golden-rules]]) and [[progressive-disclosure]]. Post text stays behind a click because it's the heaviest and riskiest content.
- **Only the top ~7 clusters get labels;** the rest are unlabelled glowing dots, to keep [[cognitive-load]] down within the limits of [[millers-law]] and [[working-memory]].
- **One highlight at a time for spikes.** A spiking cluster gets a distinct pulse and colour ([[von-restorff-effect]]), but we never let several flash at once, because competing changes cause change blindness ([[selective-attention]]). Spikes are signalled by shape and motion as well as colour, which keeps them accessible.
- **Particles from one source fly together** from their gate, so motion itself shows where data comes from (common fate in [[gestalt-principles]]). Source is shown by shape plus colour ([[law-of-similarity]]).
- **Responsiveness:** camera moves and clicks answer within 100 ms, and a status chip shows "live · 2 s behind" or "replaying 14:05", following the response-time limits in [[ux-numbers]], the [[doherty-threshold]] and the visibility-of-status heuristic ([[nielsen-usability-heuristics]]).
- **Camera controls** work like Google Earth and familiar 3D viewers: drag to orbit, scroll to zoom, double-click to fly to ([[jakobs-law]]).
- **Trade-off we accept:** a 3D galaxy is harder to read precisely than a 2D chart. The panel's 2D sparklines and ranked list carry the exact numbers, and the 3D view carries the overview and the motion ([[aesthetic-usability-effect]] helps here, but shouldn't hide that).

## Risks and how we handle them

| Risk | Handling |
|---|---|
| Embedding can't keep up on the CPU | Benchmark in Phase 3; sample Bluesky; smaller model; batch on idle |
| Clusters jump or churn, making the view look random | Time decay, merge rules, Procrustes-aligned layout, springs; measure identity stability in Phase 4 |
| Stream gaps (Jetstream has no anonymous replay) | Record everything; log gaps; fail over between us-east and us-west |
| Feeds change or tighten (both are tightening access in 2026) | Connectors isolated behind the `Item` schema; config for headers and keys; health alerts |
| RAM pressure (about 2 GB free) | 1.5 GB budget, bounded queues, memory caps in systemd, DuckDB on disk |
| Offensive or adult content in the visual | Drop self-labelled posts; text hidden behind a click; keyword blocklist for labels |
| Privacy and terms | Honour deletes; no per-user profiling or handle display by default; descriptive User-Agent; personal, non-commercial use unless the terms are checked |
| GDELT stops updating (no 2026 confirmation found) | Treat as optional; quakes and Wikipedia new pages still anchor cascades |

## Decisions for you
1. **LLM labels:** keep keyword-only labels (fully keyless, free), or add Claude labels later (needs an API key, small ongoing cost)?
2. **Local only or deployable:** local-only keeps it simple; deploying changes the hosting and terms work.
3. **Name:** "Attention Galaxy" is a working title.
