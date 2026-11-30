# Real-time internet, social media, news and tech-infrastructure data feeds for a solo developer (as of 2026-11-30)

Legend: OPEN = no account/key. KEY-free / KEY-freemium / KEY-paid. "VERIFIED" = confirmed this session from a fetched/searched source with link. "UNVERIFIED (prior knowledge)" = not re-checked this session, stated from background knowledge and must be re-checked before relying on it.

## Social firehoses (Bluesky, Mastodon, Nostr, Threads, X, Reddit, Telegram, Discord)

### Takeaway
Bluesky Jetstream (live tail) and Nostr relays are the only large, truly open social firehoses. Mastodon's keyless streaming is gone since v4.2, X is pay-per-use only (no free tier, no mention of streaming in the pricing doc), Reddit is free only for non-commercial use at ~100 QPM, Threads has keyword search only (no firehose), and Telegram/Discord need bot or user credentials.

### Cited Findings
- Bluesky Jetstream v2 public endpoints are `wss://jetstream.us-west.bsky.network` and `wss://jetstream.us-east.bsky.network`; legacy v1 are `jetstream1.us-west` / `jetstream2.us-east`. Live tail needs NO authentication and serves the full network; only v2 adds a `cursor` field and supports Replay/Snapshotting, and Replay requires authentication (credential type not stated). Class: OPEN (live tail) / KEY for replay. — [Bluesky Jetstream docs](https://bsky.network/docs/jetstream)
- Jetstream server-side filters: `collections` (NSIDs or wildcards like `app.bsky.feed.*`), `dids`, `kinds` (commit/identity/account/sync); max 100 collections and 10,000 DIDs per subscription. — [Bluesky Jetstream docs](https://bsky.network/docs/jetstream)
- Volume (2024 launch figures, now stale): full firehose ~24 GB/day before a traffic surge and 232 GB/day after; Jetstream all-events ~41 GB/day (JSON, no signature/MST overhead); one 2025 self-hoster reported ~20 GB/day. Narrow filters cut this drastically. — [Jaz's Jetstream blog](https://jazco.dev/2024/09/24/jetstream/) (via search summary; 2025 number from a third-party post). Current volume not verified.
- Full AT Protocol firehose (`com.atproto.sync.subscribeRepos`, CBOR/CAR, relay at bsky.network) is also open without auth but much heavier; see [atproto streaming guide](https://atproto.com/guides/streaming-data) (not fetched in full). UNVERIFIED current relay hostname/details.
- Mastodon: anonymous streaming API access was dropped from Mastodon proper as of v4.2.0 (to stop scraping services); the HTTP public timeline works without a token only if the instance has public preview enabled, and Mastodon 4.5 can return 401 for timelines without a token. So per-instance keyless streaming is largely gone; a free app token (instance account) is needed for `/api/v1/streaming/public`. Class: KEY-free (instance account), per-instance ToS. — [mastodon.py streaming docs](https://mastodonpy.readthedocs.io/en/latest/10_streaming.html); [SocialHub thread](https://socialhub.activitypub.rocks/t/mastodon-cancelling-streaming-api-access/4562); [Mastodon 4.5 for devs](https://blog.joinmastodon.org/2025/10/mastodon-4-5-for-devs/); [Mastodon timelines docs](https://docs.joinmastodon.org/methods/timelines/). Exact version/time of each change not confirmed against official changelog. Some instances (e.g. big public ones) also offer public streaming relays; not verified.
- Threads API: keyword search needs an access token and the `threads_keyword_search` permission (Meta app review); reported cap of 500 queries per rolling 7 days; Meta changelog lists a 2026-04-21 change to the keyword search query limit (content not seen). No firehose or streaming. Class: KEY-free, gated. — [Meta keyword search docs](https://developers.facebook.com/documentation/threads/keyword-search); [Threads changelog](https://developers.facebook.com/documentation/threads/changelog); [PPC Land](https://ppc.land/meta-introduces-new-search-and-analytics-features-to-threads-api-platform/)
- X/Twitter API is pay-per-use via prepaid credits: Post read $0.005/resource, User read $0.010, Owned reads $0.001, Post create $0.015 (with URL $0.200); capped at 3 million Post reads per monthly billing cycle (higher needs Enterprise). Pricing doc describes no free tier (only promo credits: $20 after first purchase, matched auto-recharge up to $50). The doc does not mention streaming endpoints (filtered/sample stream) at all, so availability/price of streaming under pay-per-use is UNCONFIRMED. Third-party sources say the legacy $200/mo Basic plan was retired with migration to pay-per-use after 2026-06-01, and legacy Free users got a one-time $10 voucher. Class: KEY-paid. — [X API pricing](https://docs.x.com/x-api/getting-started/pricing.md); [Gigazine](https://gigazine.net/gsc_news/en/20260209-x-api-pay-per-use); [Open Terms Archive](https://opentermsarchive.org/en/memos/x-replaces-its-dollar200-entry-level-api-plan-with-a-pay-per-use-model/)
- Reddit Data API: free tier for non-commercial use, ~100 queries/min per OAuth client (10-minute averaging), unauthenticated access heavily limited; commercial use needs a negotiated agreement and no official rate card was found. Dollar figures (e.g. $0.24/1k calls, $12k/yr) are third-party and unconfirmed. No streaming; polling only. Class: KEY-free (non-commercial) / KEY-paid (commercial). — [Data365 summary](https://data365.co/blog/reddit-api-pricing); [Techloy](https://www.techloy.com/reddit-api-pricing-in-2026-complete-guide-for-developers-and-businesses/)
- Nostr relays (e.g. wss://relay.damus.io, wss://nos.lol): open WebSocket `REQ` subscriptions, no key; no single firehose, volume depends on relay, some relays require NIP-42 auth or payment. UNVERIFIED (prior knowledge, not searched).
- Telegram: Bot API (free bot token from @BotFather; long polling/webhooks, only chats the bot is in) and MTProto client API (free api_id/api_hash from my.telegram.org, can read public channels in real time via Telethon/TDLib). Class: KEY-free. UNVERIFIED (prior knowledge, not searched).
- Discord: Gateway WebSocket needs a bot token (free); bot only sees servers it has been added to, and privileged intents (message content) need approval at 100+ servers; scraping user accounts violates ToS. Class: KEY-free. UNVERIFIED (prior knowledge, not searched).

### Inferences
- For "firehose on a laptop" analysis, Jetstream with a `collections` filter (e.g. `app.bsky.feed.post`) is the best open social stream; Nostr is a second open option but is fragmented across relays.
- X streaming for a solo dev is probably cost-prohibitive or Enterprise-only; the docs gave no evidence otherwise.

### Gaps
- Whether X filtered/sampled streams exist on pay-per-use and at what price.
- Current Jetstream/firehose daily volume in late 2026 and what credential Replay requires.
- Official Mastodon changelog entry for removal of anonymous streaming; list of instances still exposing it.
- Telegram/Discord/Nostr details were not searched this session.

## Wikimedia and OpenStreetMap

### Takeaway
Wikimedia EventStreams is a keyless SSE firehose; Wikimedia is rolling out stricter API rate limits in 2026, with higher limits for authenticated clients. OSM minutely diffs are open file-based replication.

### Cited Findings
- EventStreams: SSE at `https://stream.wikimedia.org/v2/stream/<name>` (e.g. `recentchange`, `revision-create`, `page-create`; combine with commas), no auth, send a descriptive User-Agent, `Accept: application/json` gives NDJSON. 15-minute connection timeout enforced (reconnect with `Last-Event-ID`); history retained ~7-31 days; no server-side filtering; no stated rate or connection limit; intended for "small scale external tool developers"; drop `meta.domain === 'canary'` events. Class: OPEN. — [Wikitech EventStreams](https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams)
- Wikimedia Pageviews (Analytics) API: open REST, but the docs say API rate limits are being deployed in 2026 (HTTP 429 on exceed); a 2026 Phabricator report cites a 100 req/s limit; an older wrapper says 200 req/s; authenticated (OAuth 2.0/session) clients get higher limits; recommended concurrency 3 or fewer. Pageviews are daily/hourly aggregates (not a stream; hourly dumps lag). Class: OPEN (rate-limited). — [Wikimedia rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits); [Phabricator T418997](https://phabricator.wikimedia.org/T418997); [AQS access policy](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html)
- OpenStreetMap minutely diffs: open replication files at planet.openstreetmap.org/replication/minute (and hour/day), no key, polled by sequence number (`state.txt`); augmented diffs via Overpass instances. UNVERIFIED (prior knowledge, not searched).

### Inferences
- EventStreams has no documented hard limits but is explicitly small-scale; heavy use should be self-throttled and identified by User-Agent.

### Gaps
- OSM replication details and Overpass augmented diff availability were not verified.
- Exact current Wikimedia per-client rate numbers conflict (100 vs 200 req/s).

## Developer and tech infrastructure (GitHub, HN, Stack Exchange, npm, PyPI, Docker, CT, BGP, outages, Cloudflare Radar)

### Takeaway
Most dev feeds are poll-based. GitHub public events are laggy (30 s to 6 h) and capped at 300 events; RIS Live is an open BGP WebSocket; npm's legacy replication feeds were deprecated in 2025; Certstream's public status could not be confirmed.

### Cited Findings
- GitHub `GET /events`: public events, up to 100/page, timeline max 300 events from last 30 days; docs say it "is not built to serve real-time use cases" with latency from ~30 s to 6 h; honor `X-Poll-Interval`; ETag/`If-None-Match` 304 responses don't count against rate limit. Unauthenticated REST limit is 60 requests/hour; authenticated personal tokens 5,000/hour (secondary source; GitHub also tightened unauthenticated limits in May 2025). Class: OPEN (60/h) / KEY-free (token). — [GitHub events docs](https://docs.github.com/en/rest/activity/events); [GitHub rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api); [GitHub changelog 2025-05-08](https://github.blog/changelog/2025-05-08-updated-rate-limits-for-unauthenticated-requests/)
- GH Archive (gharchive.org): hourly gzip JSON dumps of public events, open, ~1 hour lag; also on BigQuery. UNVERIFIED (prior knowledge, not searched).
- Hacker News API: `https://hacker-news.firebaseio.com/v0/` open, supports Firebase SSE streaming (`/v0/updates.json`, `/v0/maxitem.json`), no key, no stated limit. UNVERIFIED (prior knowledge, not searched).
- Stack Exchange API: 300 requests/day without a key, 10,000/day with a free key registered at stackapps.com (per site per day per one older post); no streaming, polling only. Class: OPEN (300/day) / KEY-free. Source is a third-party aggregator. — [apis.io rate limits](https://apis.io/rate-limits/stackexchange/stackexchange-rate-limits/)
- npm: legacy replication feeds were fully deprecated from 2025-05-29; requests are served by the new APIs; `skimdb.npmjs.com` redirects to `replicate.npmjs.com`; surviving endpoint is `GET https://replicate.npmjs.com/registry/_changes` with only `doc_ids`, `descending`, `last-event-id`, `limit`, `since` supported. Class: OPEN (poll). — [GitHub changelog: npm replication changes](https://github.blog/changelog/2025-02-27-changes-and-deprecation-notice-for-npm-replication-apis/); [Reminder 2025-04-22](https://github.blog/changelog/2025-04-22-reminder-for-changes-to-npm-replication-feeds-apis/); [community discussion](https://github.com/orgs/community/discussions/152515)
- PyPI: change feed status not verified (the XML-RPC `changelog_since_serial` is the classic mechanism; PyPI also publishes RSS "newest packages/updates" feeds). UNVERIFIED (prior knowledge, not confirmed).
- Docker Hub: no public event stream known; registry webhooks need own repo. UNVERIFIED (prior knowledge).
- RIPE RIS Live: open WebSocket BGP stream, no authentication documented; subscribe with JSON `{"type":"ris_subscribe","data":{...}}` filters (`moreSpecific`, `host` e.g. `rrc21`, `socketOptions.includeRaw`), pass `?client=<name>` identifier; a non-interactive full "firehose" also exists; no limits listed; contact rislive@ripe.net. Class: OPEN. Host `wss://ris-live.ripe.net/v1/ws/` is from prior knowledge. — [RIS Live](https://ris-live.ripe.net/)
- Certstream (calidog): GitHub repo `CaliDog/certstream-server` lists `certstream.calidog.io` as its site; no archive banner or shutdown notice was visible, but whether the public WebSocket endpoint is currently live could not be confirmed; a November 2026 directory page still lists it as free. Safer alternatives: self-host certstream-server, or read CT logs directly (RFC 6962/static-ct `get-entries`) with tools such as Google's or Cloudflare's log lists; DigiCert says all its public TLS certs are logged to CT from 2026-06-01 (more entries). Class: OPEN if live. — [certstream-server repo](https://github.com/CaliDog/certstream-server); [CybersecTools listing](https://cybersectools.com/tools/certstream.md); [DigiCert CT notice](https://knowledge.digicert.com/alerts/digicert-enforce-ct-logging-for-all-public-tls-certificates)
- Cloudflare Radar API: needs an API token (Custom Token with Account > Radar > Read) as Bearer header; whether it is free and any rate limits were not on the fetched page (Radar API is generally free to hold a Cloudflare account; UNVERIFIED). Includes outage/traffic-anomaly and CT data. Class: KEY (free per prior knowledge). — [Cloudflare Radar first request](https://developers.cloudflare.com/radar/get-started/first-request/)
- IODA (Georgia Tech) HTTP API at `api.ioda.inetintel.cc.gatech.edu/v2/`: fetched page gave only its title; auth/limits not confirmed (believed open, polling, 5-minute-ish signal granularity). UNVERIFIED.
- DNS: passive-DNS and zone streaming are mostly paid (e.g. Farsight/DomainTools); open alternatives are CT-derived domain feeds and newly-registered-domain lists. UNVERIFIED (prior knowledge).

### Inferences
- GitHub's public events endpoint is poor for true real-time; GH Archive or webhooks on own repos are better for volume analysis.
- For CT data, building on direct CT log reading or self-hosted certstream avoids dependence on a possibly unreliable public endpoint.

### Gaps
- Certstream public endpoint liveness in Nov 2026; IODA auth/limits; Cloudflare Radar rate limits; PyPI feed status; Docker Hub; BGPStream/CAIDA details.

## Streaming and media (Twitch, YouTube, Kick, Spotify)

### Takeaway
Twitch is moving everything to EventSub with tokens; anonymous IRC exists informally but is undocumented. YouTube live chat is quota-limited (10,000 units/day). Kick webhooks are gated.

### Cited Findings
- Twitch IRC docs now require a user access token with `chat:read`; anonymous `justinfan<number>` login (PASS any, NICK justinfan123) is only documented in forum posts, so it is unofficial and could change. Twitch recommends EventSub; `channel.chat.message` via EventSub WebSocket (`wss://eventsub.wss.twitch.tv/ws`) needs `user:read:chat` user token plus an app Client ID (free developer registration). Non-secure IRC WebSockets were decommissioned 2025-08-15; use TLS on 443. Class: OPEN-ish (anon IRC, unofficial) / KEY-free (EventSub). — [Twitch IRC docs](https://dev.twitch.tv/docs/chat/irc/); [Twitch changelog](https://dev.twitch.tv/docs/change-log/); [Twitch forum: anon connection](https://discuss.dev.twitch.com/t/anonymous-connection-to-twitch-chat/20392); [IRC decommission notice](https://discuss.dev.twitch.com/t/decommission-of-non-secure-websocket-connections-to-twitch-irc-servers/64142)
- YouTube Data API: `liveChatMessages.streamList` and `.list` cost 5 quota units/call; default project quota 10,000 units/day (resets midnight Pacific); `maxResults` 200-2000 for streamList; faster polling than allowed gives `rateLimitExceeded`. Class: KEY-free (API key/OAuth, quota extension by audit). — [streamList reference](https://developers.google.com/youtube/data/live/reference/rest/v3/liveChatMessages/streamList); [quota cost](https://developers.google.com/youtube/data/determine_quota_cost)
- Kick: official docs say webhooks are enabled per organization and to email platform@kick.co if you lack access; third-party guide says push is webhooks-only as of April 2026 (OAuth 2.1 PKCE). Class: KEY-free, gated. — [Kick webhooks docs](https://docs.kick.co/api/webhooks)
- Spotify: no real-time stream of global activity; Web API is polling with OAuth, and Spotify restricted several endpoints in Nov 2024 (UNVERIFIED, prior knowledge).

### Inferences
- Twitch anonymous IRC remains the cheapest chat firehose per channel but is the most at risk of being closed.

### Gaps
- Twitch concurrent join limits; Kick chat WebSocket status; Spotify not verified.

## News and RSS (GDELT, NewsAPI, GNews, Mediastack, RSS, Google News, Event Registry, AP/Reuters)

### Takeaway
GDELT is the only large open news stream (15-minute files); commercial news APIs' free tiers are development-only and delayed.

### Cited Findings
- GDELT: Events, GKG and Mentions files updated every 15 minutes (typically appearing at 0-4, 15-19, 30-34, 45-49 minutes after each hour); `lastupdate.txt` is the entry point; DOC 2.0 API reported open and key-free by a third-party. No 2026-specific statement confirming current operation was found; AWS registry copy flagged as not updating. Class: OPEN. — [GDELT 2.0 blog](https://blog.gdeltproject.org/gdelt-2-0-our-global-world-in-realtime/); [GDELT data page](https://gdeltproject.org/data.html); [Apify listing](https://apify.com/glitchbound/gdelt-scraper)
- NewsAPI free Developer plan: 100 requests/day, ~24 h delayed, 1-month search, development only (not staging/production). Class: KEY-freemium. — [Thunderbit comparison](https://thunderbit.com/el/blog/best-news-apis-compared); [apicostcalc](https://apicostcalc.com/newsapi.html)
- GNews free: reported 100 requests/day, 10 articles/request, 12 h delay (one source says up to 15 min; conflicting), non-commercial. Mediastack free: 100 or 500 calls/month (sources conflict), delayed, non-commercial. Class: KEY-freemium. — [Geekflare](https://geekflare.com/guides/global-news-api/); [Thunderbit comparison](https://thunderbit.com/el/blog/best-news-apis-compared)
- RSS/Atom: open, poll with ETag/Last-Modified; Google News RSS (`news.google.com/rss/search?q=...`) is keyless but unofficial and ToS-gray. UNVERIFIED (prior knowledge). AP/Reuters feeds are paid enterprise; Event Registry is key-based freemium (not checked).

### Inferences
- A news-analysis stack on a budget: GDELT + RSS polling; commercial APIs' free tiers cannot support real-time work.

### Gaps
- Event Registry, AP/Reuters pricing, and Google News RSS ToS not verified.

## Search and attention trends

### Takeaway
Official Google Trends API exists only as an application-based alpha; Wikipedia pageviews are the open attention proxy.

### Cited Findings
- Google Trends API (alpha) announced 2025-07-24: apply for early access, 5-year rolling window, ISO 3166-2 region breakdowns, reportedly excludes "Trending Now"; no later GA announcement was found in this search. Class: KEY (invite/application). — [Google blog](https://developers.google.com/search/blog/2025/07/trends-api); [Trends API page](https://developers.google.com/search/apis/trends); [SE Roundtable](https://www.seroundtable.com/google-trends-api-39820.html)
- Wikipedia pageviews: see Wikimedia section (open, rate-limited).

### Inferences
- Unofficial Google Trends scrapers (pytrends) remain fragile; not verified in this session.

### Gaps
- Current status (GA vs alpha) of Google Trends API in late 2026.

## Security threat feeds

### Takeaway
abuse.ch now requires a free Auth-Key; OTX and GreyNoise Community are free-with-account; CISA KEV is open JSON; Shodan streaming is paid.

### Cited Findings
- abuse.ch (URLhaus, ThreatFox, others): since 2025-06-30 an `Auth-Key` header is required, one free key from auth.abuse.ch works across all abuse.ch APIs; ThreatFox export downloads put the key in the URL; a newer URL-path key style appears in Spamhaus-hosted docs (date unconfirmed). Free under fair use. Class: KEY-free. — [ThreatFox API](https://threatfox.abuse.ch/api/); [URLhaus API](https://urlhaus.abuse.ch/api/); [abuse.ch blog](https://abuse.ch/blog/community-first/); [changelog](https://abusech-docs.spamhaus.com/changelog)
- AlienVault OTX (LevelBlue Labs): free with registration; API, STIX/TAXII; no published rate limit per a blog (unverified). Class: KEY-free. — [DEV Community](https://dev.to/0012303/alienvault-otx-has-a-free-api-threat-intelligence-from-200000-contributors-3kn7)
- GreyNoise: free Community API and paid Enterprise API (GNQL, more context); free quota not found. Class: KEY-freemium. — [Wiz academy](https://www.wiz.io/academy/must-follow-threat-intel-feeds)
- CISA KEV: machine-readable JSON/CSV, open, updated as entries are added (poll). Class: OPEN. — [TechTarget/secondary](https://www.techtarget.com/cybersecurity/tip/Top-open-source-and-commercial-threat-intelligence-feeds?amp=1)
- Shodan streaming (`stream.shodan.io`) requires a paid/enterprise subscription — UNVERIFIED (prior knowledge; searches returned nothing).

### Inferences
- abuse.ch's change shows free threat feeds are moving to free-key models; plan for key management.

### Gaps
- GreyNoise free limits; Shodan streaming tier; OTX documented limits.

## Quick classification table

| Source | Protocol | Class |
|---|---|---|
| Bluesky Jetstream (live) | WebSocket | OPEN |
| Bluesky firehose (subscribeRepos) | WebSocket CBOR | OPEN (unverified details) |
| Nostr relays | WebSocket | OPEN (unverified) |
| Mastodon streaming | SSE/WS | KEY-free (anon removed v4.2) |
| Threads keyword search | REST | KEY-free, gated |
| X API | REST (+stream?) | KEY-paid |
| Reddit | REST | KEY-free non-commercial / paid commercial |
| Telegram, Discord | MTProto/Bot, Gateway | KEY-free (unverified) |
| Wikimedia EventStreams | SSE | OPEN |
| Wikipedia pageviews | REST | OPEN (rate-limited) |
| OSM minutely diffs | files | OPEN (unverified) |
| GitHub events | REST poll | OPEN 60/h; KEY-free 5000/h |
| GH Archive | hourly files | OPEN (unverified) |
| Hacker News | Firebase SSE | OPEN (unverified) |
| Stack Exchange | REST | OPEN 300/d; KEY-free 10k/d |
| npm replicate _changes | HTTP poll | OPEN |
| PyPI feeds | XML-RPC/RSS | OPEN (unverified) |
| Certstream | WebSocket | OPEN if live (unconfirmed) |
| RIPE RIS Live | WebSocket | OPEN |
| IODA | REST | likely OPEN (unverified) |
| Cloudflare Radar | REST | KEY (free, unverified) |
| Twitch IRC anon | IRC/WS | OPEN, unofficial |
| Twitch EventSub | WebSocket | KEY-free |
| YouTube live chat | REST/stream | KEY-free, quota |
| Kick | webhooks | KEY-free, gated |
| GDELT | 15-min files, REST | OPEN |
| NewsAPI / GNews / Mediastack | REST | KEY-freemium (dev only) |
| RSS / Google News RSS | HTTP poll | OPEN |
| Google Trends API | REST | KEY (alpha, application) |
| abuse.ch URLhaus/ThreatFox | REST | KEY-free |
| AlienVault OTX | REST | KEY-free |
| GreyNoise | REST | KEY-freemium |
| CISA KEV | JSON | OPEN |
| Shodan stream | HTTP stream | KEY-paid (unverified) |
