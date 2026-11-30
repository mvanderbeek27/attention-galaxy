# Schemas (M1)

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
| `meta` | object | Source extras. Wikipedia: `wiki`, `title`, `bot`. Bluesky: nothing in M1. |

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
- `c`: cluster index, an integer `0..K-1` (K = 48 in M1).
- Capped at 150 items/s in total; above that the server sends a random sample, and the `status` message reports the true rates.
- Deletes are not sent as items.

### `clusters`: cluster snapshot, every 2 s
```json
{"type": "clusters", "t": 1764512346.0,
 "clusters": [{"c": 12, "pos": [x, y, z], "size": 431.2, "rate": 3.4,
               "label": ["earthquake", "japan", "tsunami"], "samples": ["bsky:at://...", "wiki:enwiki:..."],
               "mix": {"b": 0.8, "w": 0.2}}]}
```
- Always all K clusters, indexed by `c`.
- `pos`: 3D position, roughly within a sphere of radius 100.
- `size`: time-decayed item count (half-life 30 min).
- `rate`: items per minute over the last 60 s.
- `label`: up to 3 keywords (top terms by count over the cluster's recent items, stopwords removed, multilingual-tolerant tokenization). May be empty early on.
- `samples`: up to 3 recent item ids, for the detail panel to fetch text.
- `mix`: share of recent items by source.

### `status`: pipeline health, every 2 s
```json
{"type": "status", "t": 1764512346.0, "mode": "live",
 "sources": {"bluesky": {"connected": true, "rate": 47.8, "last_ts": 1764512345.9},
             "wikipedia": {"connected": true, "rate": 9.1, "last_ts": 1764512345.2}},
 "lag_ms": 850, "embed_queue": 12, "embed_share": 1.0, "warming": false, "warm_progress": 1.0}
```
- `mode`: `"live"` or `"replay"`. In replay, `t` is the replayed time.
- `rate`: kept items per second over the last 10 s, after filtering.
- `lag_ms`: median of (time sent − `ts_event`) over the last batch; how far "now" in the view is behind reality.
- `embed_queue`: items waiting to be embedded (capped at 150 so the view stays near real time).
- `embed_share`: share of kept items over the last 10 s that were embedded rather than dropped. Below 1 means the CPU can't keep up and Bluesky posts are being sampled; the status chip shows it.
- `replay_t` (replay mode only): the recorded time of the item currently being replayed. `t` stays wall-clock time.
- `warming`: `true` until the clusterer has seen enough items to fit (about 2,000 items or 60 s). While warming, the server sends only `status` messages (with `"warming": true` and `"warm_progress": 0.0..1.0`), no `items` or `clusters`.

On connect, the server immediately sends the latest `clusters` and `status` messages so a new client doesn't wait 2 s for something to draw.

## 4. REST

- `GET /api/items?ids=a,b,c` → `{"items": [{"id", "source", "text", "lang", "url", "ts_event"}]}` for ids still in the server's recent-items buffer (last 20,000). Missing ids are omitted.
- `GET /api/health` → `{"ok": true}`.
