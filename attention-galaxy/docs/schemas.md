# Schemas (M2)

The contract between the backend (`backend/galaxy`) and the frontend (`frontend/`). Change it here first, then in code.

## 1. Item (backend internal, and one line of the raw log)

One normalized event from any source.

```json
{
  "id": "bsky:at://did:plc:abc/app.bsky.feed.post/3kxyz",
  "source": "bluesky",
  "kind": "post",
  "ts_event": 1764512345.123,
  "ts_ingest": 1764512345.456,
  "text": "post body + link card title + image alt text",
  "lang": "en",
  "url": "https://bsky.app/profile/did:plc:abc/post/3kxyz",
  "meta": {}
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | string | Unique. Bluesky: `bsky:` + AT URI (`at://{did}/{collection}/{rkey}`). Wikipedia: `wiki:{wiki}:{rc id}`, e.g. `wiki:enwiki:1834567890`. |
| `source` | `"bluesky"` or `"wikipedia"` | More sources later (`"gdelt"`, `"quake"`). |
| `kind` | string | Bluesky: `"post"` or `"delete"`. Wikipedia: `"edit"` or `"new"`. |
| `ts_event` | float, Unix seconds | When it happened at the source. Bluesky: Jetstream `time_us` / 1e6. Wikipedia: `timestamp`. |
| `ts_ingest` | float, Unix seconds | When we received it. |
| `text` | string | What gets embedded. Bluesky: `record.text`, plus `embed.external.title` and image `alt` texts if present, joined with `\n`. Wikipedia: `title`, plus ` — ` + `comment` if the comment is non-empty. Empty for deletes. |
| `lang` | string or null | Bluesky: first of `record.langs`. Wikipedia: the wiki's language code from `server_name` (`en.wikipedia.org` → `en`), null for wikidata/commons. |
| `url` | string or null | Bluesky: `https://bsky.app/profile/{did}/post/{rkey}`. Wikipedia: `meta.uri`. |
| `meta` | object | Source extras. Wikipedia: `wiki`, `title`, `bot`. Bluesky: `links`, the post's link URIs from facets and link cards, only when it has any. |

### Filtering rules (M1)
- **Bluesky:** subscribe with `wantedCollections=app.bsky.feed.post`. Keep commits with `operation` `create` (`kind: "post"`) and `delete` (`kind: "delete"`). Drop posts whose `record.labels.values[].val` contains any of `porn`, `sexual`, `nudity`, `graphic-media`, `gore`. Drop posts with empty text after building it.
- **Wikipedia:** keep `type` in (`edit`, `new`) with `namespace == 0` and `bot == false`. Drop events whose `meta.domain == "canary"`. Drop everything else (`categorize`, `log`, other namespaces).

## 2. Raw log on disk

`attention-galaxy/data/raw/{source}/{YYYY-MM-DDTHH}.ndjson.zst` (UTC hour of `ts_ingest`). One Item JSON per line, zstd-compressed, written as a stream (a new zstd frame per flush is fine). Deletes are logged too. `data/` is git-ignored.

Gaps go to `data/raw/gaps.ndjson` (plain text, one JSON per line): `{"source": "bluesky", "from": 1764512345.1, "to": 1764512360.9, "reason": "disconnect: ..."}`.

## 3. WebSocket: `ws://localhost:8765/ws` (server → client only)

The frontend dev server proxies `/ws` and `/api` to port 8765, so the frontend connects to `/ws` on its own origin. Every message is one JSON object with a `type`.

### `items`: new items, batched every ~200 ms
```json
{"type": "items", "t": 1764512345.6,
 "items": [{"id": "bsky:at://...", "src": "b", "c": 12, "ts": 1764512345.1, "lang": "en"}]}
```
- `src`: `"b"` Bluesky, `"w"` Wikipedia (short to save bandwidth).
- `c`: the topic's slot, an integer `0..K_MAX-1` (K_MAX = 64), or **`-1` = unassigned**: the item fits no current topic (yet). Unassigned items are real items and are sent like any other; the view draws them as faint dust.
- Capped at 150 items/s in total; above that the server sends a random sample, and the `status` message reports the true rates.
- Deletes, and items removed as spam, duplicates, bot floods or adult content, are not sent.

### `clusters`: topic snapshot, every 2 s
```json
{"type": "clusters", "t": 1764512346.0,
 "clusters": [{"c": 12, "id": 873, "born": 1764511000.0, "state": "live",
               "pos": [x, y, z], "size": 431.2, "rate": 3.4,
               "label": ["earthquake", "japan", "tsunami"], "name": "Japan earthquake and tsunami", "samples": ["bsky:at://...", "wiki:enwiki:..."],
               "mix": {"b": 0.8, "w": 0.2}}],
 "events": [{"type": "born", "c": 30, "id": 912},
            {"type": "merged", "c": 7, "id": 455, "into": 12, "into_id": 873},
            {"type": "retired", "c": 41, "id": 301}]}
```
- The number of topics varies (0 to K_MAX = 64). Topics form when enough similar unassigned items gather, merge when two become near-identical, and retire when they go quiet. **Only live topics are listed**; a slot missing from the list has no topic.
- `c`: slot index `0..63`, used by `items` and by the view's per-slot arrays. A slot is reused for a new topic only after it has been empty for at least 30 s, so the view has time to fade the old one out.
- `id`: unique for the server's lifetime and never reused. If the same slot shows a different `id`, it is a different topic.
- `born`: when the topic formed (Unix seconds).
- `state`: `"new"` (formed in the last 60 s), `"live"`, or `"fading"` (shrinking toward retirement; it may still recover).
- `pos`: 3D position, roughly within a sphere of radius 100. Similar topics are near each other.
- `size`: time-decayed item count (half-life 30 min).
- `rate`: items per minute over the last 60 s.
- `label`: up to 3 keywords: the topic's anchor words (terms most of its items share that are much rarer in recent text of the same script; stopwords removed; CJK text contributes character bigrams; Wikipedia edits count only their title). May be empty.
- `name` (optional): a short English name for the topic (2-5 words, no emoji or quotes) written by Claude Haiku from the label and up to 8 recent posts. Present only once the topic has been named; absent when naming is off (no API key, `GALAXY_NAMER=0`) or failed. Clients show it instead of the joined `label` when present and fall back to `label` otherwise. A topic is named when it is born and renamed only when its label changes a lot (fewer than half of the words shared), at most once per topic per 5 minutes and 60 calls an hour; a fading topic keeps its name but is not (re)named.
- `samples`: up to 3 recent item ids, for the detail panel to fetch text.
- `mix`: share of recent items by source.
- `events`: what happened since the previous `clusters` message. `born`: a new topic appeared in slot `c`. `merged`: the topic in slot `c` was absorbed into the topic in slot `into` (id `into_id`); its dots should move there, and slot `c` is then empty. `retired`: the topic in slot `c` ended (its dots should fade). Events are a hint for animation; the `clusters` list is always the full truth. On connect, `events` is empty.
- Besides every 2 s, a `clusters` message is also sent the moment new topics form, so a new topic is always announced before any of its items arrive.

### `status`: pipeline health, every 2 s
```json
{"type": "status", "t": 1764512346.0, "mode": "live",
 "sources": {"bluesky": {"connected": true, "rate": 47.8, "last_ts": 1764512345.9},
             "wikipedia": {"connected": true, "rate": 9.1, "last_ts": 1764512345.2}},
 "lag_ms": 850, "embed_queue": 12, "embed_share": 1.0, "warming": false, "warm_progress": 1.0,
 "topics": 37, "unassigned_share": 0.31, "removed_share": {"duplicate": 0.06, "spam": 0.01, "bot": 0.02, "short": 0.09, "nsfw": 0.01}}
```
- `mode`: `"live"` or `"replay"`. In replay, `t` is the replayed time.
- `rate`: kept items per second over the last 10 s, after filtering.
- `lag_ms`: median of (time sent − `ts_event`) over the last batch; how far "now" in the view is behind reality.
- `embed_queue`: items waiting to be embedded (capped at 150 so the view stays near real time).
- `embed_share`: share of kept items over the last 10 s that were embedded rather than dropped. Below 1 means the CPU can't keep up and Bluesky posts are being sampled; the status chip shows it.
- `replay_t` (replay mode only): the recorded time of the item currently being replayed. `t` stays wall-clock time.
- `topics`: number of live topics.
- `unassigned_share`: share of embedded items over the last 60 s that joined no topic.
- `removed_share`: share of kept items over the last 60 s removed before embedding, by reason (`duplicate`: near-copy of a recent item; `spam`: spam patterns; `bot`: one account posting too much too fast; `short`: too little text to place by meaning, such as "lol" or "yes!"; `nsfw`: adult content the author didn't self-label, found by explicit words in the text or adult sites in its links).
- `warming`: `true` until the clusterer has seen enough items to form its first topics (about 60 s). While warming, the server sends only `status` messages (with `"warming": true` and `"warm_progress": 0.0..1.0`), no `items` or `clusters`.

On connect, the server immediately sends the latest `clusters` and `status` messages so a new client doesn't wait 2 s for something to draw.

## 4. REST

- `GET /api/items?ids=a,b,c` → `{"items": [{"id", "source", "text", "lang", "url", "ts_event"}]}` for ids still in the server's recent-items buffer (last 20,000). Missing ids are omitted.
- `GET /api/translate?ids=a,b,c` → `{"translations": {"<id>": {"text": "<English>", "from": "<lang or null>"}}}` for up to 3 ids (duplicates dropped). Only items that were translated appear: English items, untagged mostly-ASCII text, languages without a cached model and unchanged output are left out. A translator error returns HTTP 503 (retry later), never an empty 200. On demand only (the detail panel's samples): it runs opus-mt models on the CPU, ~0.1 CPU-s per post, so translating every incoming post would cost more than a core. The first request in a language takes ~1 s while its model loads.
- `GET /api/health` → `{"ok": true}`, plus `"namer": {"model", "state", "calls", "failures", "input_tokens", "output_tokens", "cost_usd", "named", "waiting"}` when topic naming is set up. `state` is `"on"`, `"paused"` (backing off after an error) or `"off: <reason>"`; `cost_usd` is the running estimate since the server started.

## 5. Static replay file (no backend)

`python -m galaxy.export_replay --raw data/raw --hour 2026-11-30T21 --out frontend/replay/replay.ndjson.gz` (`make replay-export HOUR=...`) runs the pipeline over one recorded hour on a virtual clock, as fast as the CPU allows, and taps the messages section 3 describes. Gzip, one JSON value per line, time 0 = the first `clusters` message (the warm-up is cut):

1. Header: `{"v":1,"hour","start","recorded_start","duration_ms","keep_every","stats"}`.
2. Sample posts, keyed by a short id that the `samples` lists in `clusters` refer to: `{"<key>": {"s":"b"|"w","x":text,"l":lang,"u":url,"t":unix s,"tr":{"text","from"}?}}`. `tr` is the English translation made at export time (the same rules as `/api/translate`), so the detail panel needs no backend. The exporter stores Wikipedia samples only: Bluesky post text and links are never written to the file.
3. Messages: `[ms,"i",[src,slot,src,slot,...]]` (src 0 Bluesky, 1 Wikipedia; only what the scene draws), `[ms,"c",<clusters>]` and `[ms,"s",<status>]`, with `t` and `born` in seconds since time 0. A cluster carries `name` as in section 3 when the export had an API key: the export names topics on its virtual clock and waits for each answer, so the names are baked into the file and the browser never calls the API. Without a key (or with `--no-names`) the file has no names and the header's `stats.names` is absent or shows 0 calls.

`VITE_REPLAY_URL=replay.ndjson.gz VITE_BASE=/galaxy/ npm run build` (`make replay-build BASE=/galaxy/`) builds a static `dist/` whose `ReplayFeed` (`src/net/replay.ts`) plays the file instead of opening `/ws`: 1x or 4x, looping with topic ids offset per loop, and seekable from the timeline (section 6). The frontend fetches nothing else at startup.

## 6. Timeline (frontend only)

Every feed exposes a `TimelineSource` (`src/net/timeline.ts`) that the bottom bar (`src/panels/Timeline.tsx`) draws: drag or click to seek, N/P to jump between events, arrows for 10 s (Shift: 60 s).

- **Replay:** the whole file is seekable. Seeking resets the scene and refills it from the last `clusters` and `status` before that point plus the items of the 10 minutes before it, the same way playback opens. Events are found once, at load, over every `clusters` message.
- **Live and mock:** `LiveHistory` (`src/net/history.ts`) records every message for 30 minutes in the replay entry format (items packed as `[src, slot, ...]`, unchanged `samples`/`label` arrays shared between snapshots). Seeking back stops passing new messages to the scene and plays the history at 1x from that point while recording continues; "Go live" (or End) jumps back to now. Events are found as `clusters` messages arrive.
- **Events** (`MarkDetector`), all from `clusters` messages: `born` and `merged` from `events`; `surge` when a topic at least 2 min old reaches 8/min, half the busiest topic's rate, and twice its lowest rate of the last 3 min (once per topic per 15 min); `lead` when a new topic stays the busiest for 60 s (marked where it took the lead).

