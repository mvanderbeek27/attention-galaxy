# Free push streams cover most live-data domains

*Research report, dated 2026-11-30. Built from seven research-note files compiled on the same day. Every table row carries a verification marker; read "How far to trust each row" before building on any limit or price.*

A solo developer can run serious real-time analysis without paying or even signing up. **The richest true push streams need no key at all**: the crypto exchange WebSockets (Binance, Coinbase, Kraken, Bybit, OKX, Bitfinex, Hyperliquid), Polymarket's market socket, mempool.space, Wikimedia EventStreams (SSE), Bluesky Jetstream, RIPE RIS Live (BGP), the EMSC seismic WebSocket, EarthScope SeedLink, Environment Canada's anonymous AMQP feed and Finland's Digitraffic MQTT. Behind them sits a much larger open tier that is "live" only by polling: GTFS-Realtime transit, GBFS bikeshare, grid-operator files refreshed every 5 minutes, USGS quakes every minute, city 911 datasets, GDELT every 15 minutes and unofficial sports JSON. Keys matter most in three places. **No free, market-wide real-time US stock feed exists** (Alpaca's free plan is IEX-only, about 30 symbols), **social platforms other than Bluesky and Nostr are keyed or paid** (X is pay-per-use with no free tier; Mastodon dropped anonymous streaming), and commercial weather, air-quality and sports-odds APIs are freemium. The direction of travel over 2024-2026 is one-way: open feeds keep gaining keys, identification headers or tighter limits (OpenAQ, abuse.ch, OpenSky, CelesTrak, Mastodon, Digitraffic, npm, Wikimedia), so write clients that send a User-Agent and can take a key from day one. Licences are the other trap: many free sources are personal or non-commercial only, which matters the moment an analysis becomes a product.

## How far to trust each row

Each row ends with a check marker. **D** means confirmed on the provider's own documentation during research on 2026-11-30. **P** means the endpoint was probed with an unauthenticated request on 2026-11-30 and answered with live data; that proves open access and freshness at that moment, but not rate limits or terms. **S** means the claim rests on a secondary or third-party source (a client library, a forum, a pricing aggregator). **U** means unverified: stated from background knowledge or a page that failed to load, and must be checked before use. Several official pages (Elexon, Gemini, Bitstamp, NDBC, Binance.US, Tomorrow.io limits, API-Football pricing) did not load for the researchers, so those rows stay at S or U even where the source is well known.

"Push" means the server sends events as they happen (WebSocket, SSE, MQTT, AMQP, TCP). "Poll" means you fetch a resource on a timer; the freshness column gives the realistic polling interval.

## Part 1: open feeds that need no key or account

The open tier is wider than most developers assume, and it holds most of the high-event-rate push streams. Its weak spot is terms of use: open access rarely means open licence.

### Crypto exchanges stream full order books to anyone

Every major exchange except Deribit lets an anonymous client subscribe to trades, tickers and depth. One connection per exchange with combined streams stays inside all documented limits. Exchange market data is generally not licensed for redistribution; Coinbase points to separate Market Data Terms ([Coinbase](https://docs.cdp.coinbase.com/exchange/docs/websocket-overview)).

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [Binance spot](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) | Push, WS | `wss://stream.binance.com:9443` (or `:443`); `/ws/<stream>` or `/stream?streams=` | Trades, aggTrade, depth at 100 ms, ticker 1 s; 1,024 streams per connection, 5 inbound msgs/s, connection dropped after 24 h | binance.com blocks US IPs (U); Binance.US public streams at `wss://stream.binance.us:9443` per [third-party docs](https://docs.tardis.dev/downloadable-csv-files/historical-data-details/binance-us) (S) | D |
| [Coinbase Advanced Trade](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-overview) | Push, WS | `wss://advanced-trade-ws.coinbase.com` | "Most channels" need no auth; subscribe within 5 s; one channel per subscribe message | Numeric limits on a page not read | D |
| [Coinbase Exchange](https://docs.cdp.coinbase.com/exchange/websocket-feed/overview) | Push, WS | `wss://ws-feed.exchange.coinbase.com` | Stated available without authentication; `ws-direct` needs auth | Market Data Terms apply | D |
| [Kraken v2](https://docs.kraken.com/api/docs/websocket-v2/ticker) | Push, WS | `wss://ws.kraken.com/v2` | Ticker channel (BBO plus trades) has no credential fields; book/trade/ohlc channels exist (U) | Limits not read | D |
| [Bybit v5](https://bybit-exchange.github.io/docs/v5/ws/connect) | Push, WS | `wss://stream.bybit.com/v5/public/spot` (also `linear`, `inverse`, `option`) | Public topics need no auth; 500 connections per 5 min per domain; ping every 20 s | | D |
| [OKX v5](https://www.okx.com/docs-v5/en/#overview-websocket-overview) | Push, WS | `wss://ws.okx.com/ws/v5/public` | 3 connection requests/s per IP; 480 subscribe requests/hour per connection; port 8443 being retired, use 443 | Some channels moved to `/ws/v5/business` (U) | D |
| [Bitfinex](https://docs.bitfinex.com/docs/ws-general) | Push, WS | `wss://api-pub.bitfinex.com/ws/2` | Max 30 public subscriptions per connection | | D |
| [Hyperliquid](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket) | Push, WS | `wss://api.hyperliquid.xyz/ws` | Per IP: 10 connections, 30 new/min, 1,000 subscriptions, 2,000 msgs/min sent ([limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits)) | Docs moved to gitbook | D |
| [Deribit](https://docs.deribit.com/articles/rate-limits) (public channels) | Push, WS | `wss://www.deribit.com/ws/api/v2` | Unauthenticated calls limited per IP; 32 connections per IP; raw feeds need auth (see Part 2) | Which channels are keyless is not listed | D |
| Bitstamp | Push, WS | `wss://ws.bitstamp.net` | HTTP 400 req/s per [API page](https://www.bitstamp.net/api/#websocket-api-v2); WS details not loaded | | U |
| Gemini | Push, WS | `wss://api.gemini.com/v2/marketdata` | Docs moved to developer.gemini.com and 404'd | | U |

### Blockchains, prediction markets and other market data

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [mempool.space](https://mempool.space/docs/api/websocket) | Push, WS | `wss://mempool.space/api/v1/ws` | Blocks, mempool blocks, stats, tracked addresses/txs, RBF; caps on tracked addresses; higher limits via sponsorship | Self-hostable | D |
| [Polymarket market channel](https://docs.polymarket.com/market-data/websocket/overview) | Push, WS | `wss://ws-subscriptions-clob.polymarket.com/ws/market` | book, price_change, last_trade_price; client PING every 10 s | Live price feed is keyed (Part 2) | D |
| Polymarket sports | Push, WS | `wss://sports-api.polymarket.com/ws` | Server ping 5 s, pong within 10 s | | D |
| [Manifold](https://docs.manifold.markets/api) | Push, WS | `wss://api.manifold.markets/ws` (topics e.g. `global/new-bet`) | REST 500 req/min per IP; ping every 30-60 s | Commercial AI/ML training on the data needs a licence | D |
| [publicnode Ethereum RPC](https://ethereum.publicnode.com/) | Poll (HTTPS); WS likely | `https://ethereum-rpc.publicnode.com` | Limits and ToS not shown; WS URL `wss://ethereum-rpc.publicnode.com` is U | | D |
| [DexScreener](https://docs.dexscreener.com/api/reference) | Poll, REST | `api.dexscreener.com` | 60 req/min on some endpoints; no documented WebSocket | | D |
| Blockchain.com | Push, WS | `wss://ws.blockchain.info/inv` | Ops like `unconfirmed_sub`, `blocks_sub` | Fetch blocked | U |
| Solana public RPC | Push, WS | `wss://api.mainnet-beta.solana.com` | Per-IP limits; "not for production" | Docs returned 429 | U |
| Yahoo Finance streamer | Push, WS | `wss://streamer.finance.yahoo.com` | Protobuf messages | Unofficial; ToS bars redistribution; can break any time | U |

### Transport: Nordic MQTT streams and polled aircraft, transit and bikes

Most transport data is polled. The exceptions are Digitraffic's MQTT (ships, rail, road) and Norway's raw AIS TCP socket. Volunteer ADS-B aggregators replace the expensive commercial flight APIs for hobby work, but all of them are non-commercial.

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [Digitraffic marine](https://www.digitraffic.fi/en/marine-traffic/) (Finland/Baltic AIS) | Push, MQTT over WSS | `wss://meri.digitraffic.fi:443/mqtt`, topics `vessels-v2/#` | Live vessel locations and metadata | Identify via MQTT client name and `Digitraffic-User` header ([throttling](https://www.digitraffic.fi/en/news/2024/12/03/api-throttles-turned-on-en.html)) | D |
| [Digitraffic rail and road](https://www.digitraffic.fi/en/railway-traffic/) (Finland) | Push (MQTT) and poll (GTFS-RT, SIRI, GraphQL) | `gtfs-rt-locations`, `gtfs-rt-updates`; road MQTT topics e.g. `traffic-message-v2/...` ([road MQTT](https://www.digitraffic.fi/en/news/2023/03/28/traffic-message-mqtt-en.html)) | GTFS-RT refreshed every 10 s; MQTT limits not found | CC BY 4.0; `Digitraffic-User` header | D |
| [Kystverket AIS](https://kystverket.no/en/navigation-and-monitoring/ais/access-to-ais-data) (Norway) | Push, raw TCP | `153.44.253.27:5631` (NMEA) | Coastal coverage (~40-60 NM, S) | NLOD licence; current operation not re-confirmed | D |
| [adsb.fi](https://github.com/adsbfi/opendata) | Poll, REST | `https://opendata.adsb.fi/api/v2/...`, `/v3/lat/.../lon/.../dist/...` | 1 req/s; whole-sky snapshot only for feeder IPs | Personal, non-commercial; credit adsb.fi | D |
| [airplanes.live](https://airplanes.live/api-guide) | Poll, REST | ADSBx-v2-style endpoints | 1 req/s, no SLA | Non-commercial; feeder requirement may come | S |
| adsb.lol | Poll, REST | `https://api.adsb.lol` | Not read | Community, open | U |
| [OpenSky](https://openskynetwork.github.io/opensky-api/rest.html) (anonymous) | Poll, REST | `/api/states/all` | 400 credits/day, latest state only at 10 s resolution | More with free OAuth client (Part 2) | D |
| [Entur](https://developer.entur.no/open-data/realtime) (Norway) | Poll, GTFS-RT and SIRI | `https://api.entur.io/realtime/v1/gtfs-rt/vehicle-positions` (also `trip-updates`, `alerts`) | Rate-limited or blocked without header | Must send `ET-Client-Name`; NLOD | D |
| [BART](https://www.bart.gov/schedules/developers/api) | Poll, REST and GTFS-RT | Legacy API with a shared public key | No published limit | Public key, no registration | D |
| MTA NYC subway | Poll, GTFS-RT | MTA developer feeds | Client library [nyct-gtfs](https://pypi.org/project/nyct-gtfs/) says keys no longer needed; MTA does not say so | Bus still needs a key | S |
| [TfL](https://api-portal.tfl.gov.uk/) (anonymous) | Poll, REST | Unified API | About 50 req/min without a key ([forum](https://techforum.tfl.gov.uk/t/what-is-the-rate-limit-or-quota-for-the-api/22)) | | S |
| [GBFS bikeshare](https://github.com/MobilityData/gbfs/blob/master/systems.csv) | Poll, JSON | e.g. `https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json`, `https://gbfs.divvybikes.com/gbfs/2.3/gbfs.json` | Catalog lists 1,287 systems; 1,282 declare no authentication; respect each feed's `ttl` | Per-operator licences not read | D |
| [CelesTrak GP](https://celestrak.org/NORAD/documentation/gp-data-formats.php) | Poll, HTTP | `https://celestrak.org/NORAD/elements/gp.php?GROUP=...&FORMAT=...` | Updated every 2 h; one download per update per user (403 on repeat); 50 errors in 2 h can trigger a firewall block | Use `.org` | D |
| [wheretheiss.at](https://wheretheiss.at/w/developer) | Poll, REST | `https://api.wheretheiss.at/v1/satellites/25544` | About 1 req/s | No licence stated | D |
| [Open Notify](https://public-api.org/api/1070/open-notify) | Poll, REST | `http://api.open-notify.org/iss-now.json` | HTTP only; pass predictions retired | | S |
| [Launch Library 2](https://thespacedevs.com/llapi) | Poll, REST | TheSpaceDevs LL2 | 15 calls/hour per IP | Higher limits via Patreon key | S |

### Weather, earth and space: the agencies push more than people expect

Government science agencies run some of the cleanest open push feeds: EMSC and EarthScope for seismic data, Environment Canada over AMQP, and NOAA's GOES imagery on S3. Most weather APIs, though, are polled and expect identification.

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [EMSC SeismicPortal](https://www.seismicportal.eu/realtime.html) | Push, WS | `wss://www.seismicportal.eu/standing_order/websocket` | JSON on each quake insert or update; global, strongest in Euro-Med | CC BY 4.0; sample code is buggy | D |
| [EarthScope SeedLink](https://docs.earthscope.org/service/seedlink) | Push, SeedLink TCP (also WSS on 443) | `rtserve.earthscope.org:18000` (TLS 18500) | Raw seismic waveforms; max 5 concurrent connections, about 1 h history | Old IRIS host redirected 2026-06-08 | D |
| [USGS earthquakes](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php) | Poll, GeoJSON | `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson` | Every feed updated every minute | US public domain | D, P |
| [GeoNet NZ](https://api.geonet.org.nz/) | Poll, REST | `https://api.geonet.org.nz/quake?MMI=3` | Cadence not stated | CC BY 3.0 NZ | D |
| [Environment Canada MSC Datamart](https://eccc-msc.github.io/open-data/msc-datamart/amqp_en/) | Push, AMQP | `dd.weather.gc.ca`, user and password `anonymous` | Alerts (CAP), observations, model output; queue max 10,000 messages, 5 min default expiry | Use Sarracenia, unique queue name | D |
| [NWS api.weather.gov](https://www.weather.gov/documentation/services-web-api) | Poll, REST | `https://api.weather.gov/alerts/active` | Unpublished limits; retry after ~5 s; `limit` param not supported on alerts (P) | **User-Agent required**; NWS plans to swap it for an API key | D, P |
| [MET Norway](https://api.met.no/doc/TermsOfService) | Poll, REST | `api.met.no` (Locationforecast etc.) | Under 20 req/s total; honour `Expires`/`If-Modified-Since`; lat/lon max 4 decimals | **Identifying User-Agent required**; CC BY 4.0; no "Yr" branding | D |
| [DWD Open Data](https://www.dwd.de/EN/ourservices/opendata/opendata.html) | Poll, files | `https://opendata.dwd.de` | Directory-listed model runs and observations | No SLA; licence name not on page | D |
| [Open-Meteo](https://open-meteo.com/en/pricing) (free) | Poll, REST | `api.open-meteo.com` | 600/min, 5,000/h, 10,000/day, 300,000/month | **Non-commercial only** | D |
| [NOAA GOES on AWS](https://registry.opendata.aws/noaa-goes/) | Poll (S3); push via SNS needs an AWS account | Buckets `noaa-goes18`, `noaa-goes19` (`--no-sign-request`) | GOES-19 is East, GOES-18 West; GLM lightning under `GLM-L2-LCFA`, ~20 s files ([data.gov](https://catalog.data.gov/dataset/noaa-goes-r-series-geostationary-lightning-mapper-glm-level-2-lightning-detection-events-g)) | SNS topics allow only Lambda/SQS subscribers | D |
| [NOAA CO-OPS tides](https://api.tidesandcurrents.noaa.gov/api/prod/) | Poll, REST | `https://api.tidesandcurrents.noaa.gov/api/prod/` | 6-min and 1-min water levels; `date=latest`; heavy single users throttled | Set `application` parameter | D |
| NOAA NDBC buoys | Poll, text files | `https://www.ndbc.noaa.gov/data/realtime2/<STATION>.txt` | About hourly | Page returned 403 to the fetcher | U |
| NOAA NOMADS | Poll, GRIB filter | `https://nomads.ncep.noaa.gov` | Heavy scripted use blocked | Prefer AWS copies of GFS/HRRR | U |
| [NOAA SWPC](https://www.spaceweather.gov/content/data-access) | Poll, JSON | `https://services.swpc.noaa.gov/json` | Per-product cadence not stated | swpc.noaa.gov now redirects to spaceweather.gov | D |
| [Sensor.Community](https://github.com/opendata-stuttgart/meta/wiki/APIs) | Poll, JSON | `https://data.sensor.community/static/v1/data.json` | All sensors, last 5 min; no numeric limit | **User-Agent mandatory**; licence not stated on page | D |
| [NASA EONET v3](https://eonet.gsfc.nasa.gov/docs/v3) | Poll, GeoJSON/RSS/Atom | `https://eonet.gsfc.nasa.gov/api/v3/events` | Limits undocumented | | D |
| GDACS | Poll, RSS and JSON | `https://www.gdacs.org/xml/rss.xml`, `.../gdacsapi/api/events/geteventlist/EVENTS4APP` | Both returned 200 on 2026-11-30 | Terms not read | P |
| [Safecast](https://api.safecast.org/) | Poll, REST | `https://api.safecast.org/en-US/measurements.json` | No push; limits not stated | Page footer says CC non-commercial, conflicting with the usual CC0 claim | D |
| [USGS Water Data APIs](https://www.usgs.gov/tools/usgs-water-data-apis) | Poll, OGC API | `https://api.waterdata.usgs.gov/ogcapi/v1` | Replaces legacy WaterServices | Whether a key is needed is unverified | D |

### Internet, social and news: Wikimedia and Bluesky lead the open firehoses

Two open streams stand out for volume: Wikimedia's SSE feed streamed about 936 KB in 15 seconds when probed, and Bluesky Jetstream carries the whole network. Infrastructure analysts get BGP for free from RIPE RIS Live. Most other developer and news feeds are polled.

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [Wikimedia EventStreams](https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams) | Push, SSE | `https://stream.wikimedia.org/v2/stream/recentchange` (also `revision-create`, `page-create`) | 15-min connection timeout, resume with `Last-Event-ID`; ~7-31 days history; no server-side filtering | Descriptive User-Agent; "small scale" use; drop `canary` events | D, P |
| [Bluesky Jetstream](https://bsky.network/docs/jetstream) | Push, WS | `wss://jetstream.us-east.bsky.network/subscribe` (also `us-west`) | Live tail of the whole network; filter by up to 100 collections and 10,000 DIDs | Replay/cursor needs auth (Part 2); 2024 volume ~41 GB/day unfiltered ([blog](https://jazco.dev/2024/09/24/jetstream/), stale) | D |
| [AT Protocol firehose](https://atproto.com/guides/streaming-data) | Push, WS (CBOR) | `com.atproto.sync.subscribeRepos` on a relay | Much heavier than Jetstream | Current relay host unverified | U |
| Nostr relays | Push, WS | e.g. `wss://relay.damus.io`, `wss://nos.lol` | No single firehose; some relays need NIP-42 auth or payment | | U |
| [RIPE RIS Live](https://ris-live.ripe.net/) | Push, WS | `wss://ris-live.ripe.net/v1/ws/?client=<name>` (host U) | Live BGP updates; filters by prefix, collector; full firehose option; no limits listed | Pass a `client` name | D |
| Certstream | Push, WS | `certstream.calidog.io` | Liveness unconfirmed; [repo](https://github.com/CaliDog/certstream-server) has no shutdown notice | Self-host or read CT logs directly to be safe | U |
| [GitHub events](https://docs.github.com/en/rest/activity/events) | Poll, REST | `GET https://api.github.com/events` | 60 req/h unauthenticated; 300 events max; latency 30 s to 6 h | "Not built to serve real-time use cases" | D |
| GH Archive | Poll, hourly files | `gharchive.org` | About 1 h lag | | U |
| Hacker News | Push (Firebase SSE) or poll | `https://hacker-news.firebaseio.com/v0/updates.json` | No stated limit | | U |
| [Stack Exchange](https://apis.io/rate-limits/stackexchange/stackexchange-rate-limits/) | Poll, REST | `api.stackexchange.com` | 300 req/day without a key | | S |
| [npm registry changes](https://github.blog/changelog/2025-02-27-changes-and-deprecation-notice-for-npm-replication-apis/) | Poll, HTTP | `https://replicate.npmjs.com/registry/_changes` | Only `since`, `limit`, `descending`, `doc_ids`, `last-event-id` | Legacy CouchDB feed gone | D |
| [Wikimedia pageviews](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits) | Poll, REST | Analytics API | Hourly/daily aggregates; 2026 rate limits (~100 req/s per [T418997](https://phabricator.wikimedia.org/T418997)) | Concurrency 3 or fewer | D |
| OpenStreetMap minutely diffs | Poll, files | `planet.openstreetmap.org/replication/minute` | Every minute, by sequence number | ODbL | U |
| [GDELT 2.0](https://blog.gdeltproject.org/gdelt-2-0-our-global-world-in-realtime/) | Poll, files | `lastupdate.txt` entry point | Events, GKG, Mentions every 15 min | No 2026 operating statement found; AWS copy flagged as stale | D |
| RSS / Google News RSS | Poll, HTTP | `news.google.com/rss/search?q=...` | Use ETag/Last-Modified | Google News RSS is unofficial | U |
| [Twitch chat (anonymous IRC)](https://discuss.dev.twitch.com/t/anonymous-connection-to-twitch-chat/20392) | Push, IRC over TLS | `justinfan<number>` nick, any password | Per channel | **Unofficial**; official docs now require a token | S |
| [CISA KEV](https://www.techtarget.com/cybersecurity/tip/Top-open-source-and-commercial-threat-intelligence-feeds?amp=1) | Poll, JSON/CSV | CISA KEV catalog | Updated as entries are added | | S |
| IODA | Poll, REST | `api.ioda.inetintel.cc.gatech.edu/v2/` | Internet-outage signals | Auth and limits not confirmed | U |

### Energy grids publish every 5 minutes, but nobody pushes

No grid operator in the research offers a WebSocket, SSE or MQTT feed. The open sources are files or JSON refreshed every 5 to 30 minutes, and several are undocumented website endpoints that can change without notice.

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| [UK Carbon Intensity](https://carbon-intensity.github.io/api-definitions/) | Poll, REST | `https://api.carbonintensity.org.uk/intensity` | Half-hourly, forecasts 2 days ahead | Mix/regional endpoints beta | D, P |
| Elexon BMRS (GB) | Poll, REST | `https://data.elexon.co.uk/bmrs/api/v1/datasets/FUELINST?format=json` | 5-min fuel mix | Docs did not load; limits unknown | P |
| [NESO Data Portal](https://www.neso.energy/api-guidance) (GB) | Poll, CKAN | `https://api.neso.energy/api/3/action/` | Max 1 req/s recommended; mostly half-hourly/daily data | [NESO Open Licence](https://www.neso.energy/data-portal/NESO-open-licence) per dataset | D, P |
| Energy-Charts (Fraunhofer ISE) | Poll, REST | `https://api.energy-charts.info/public_power?country=de` | 15-min values | Licence and limits not read | P |
| CAISO (California) | Poll, CSV/zip | `https://www.caiso.com/outlook/current/fuelsource.csv`; OASIS `SingleZip` | 5-min fuel mix; OASIS has a global rate limit ([FAQ](https://www.caiso.com/Documents/OASIS-Frequently-Asked-Questions.pdf)), clients wait ~5 s | Outlook CSV is undocumented | P |
| ERCOT dashboards (Texas) | Poll, JSON | `https://www.ercot.com/api/1/services/read/dashboards/fuel-mix.json` | ~5 min | **Unofficial**; official API is keyed | P |
| NYISO | Poll, CSV | `https://mis.nyiso.com/public/csv/realtime/<YYYYMMDD>realtime_zone.csv` | 5-min zonal prices | | P |
| [AEMO NEMWeb](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/dispatch) (Australia) | Poll, zipped CSV | `https://www.nemweb.com.au/Reports/Current/Dispatch_SCADA/` | 5-min dispatch files | **Not for commercial use**; no availability guarantee | D, P |
| MISO | Poll, JSON | `api.misoenergy.org/MISORTWDDataBroker/...` | Returned "no data" for tested params | Parameters unverified | U |
| France prix-carburants (fuel) | Poll, zipped XML | `https://donnees.roulez-eco.fr/opendata/instantane` | Instant snapshot | Cadence and licence not read | P |

### Civic data, sports and IoT: open but mostly unofficial or polled

Socrata city portals are the only legitimate keyless public-safety feeds found, and Seattle Fire 911 was current to the minute when probed. Sports data is open almost exclusively through undocumented league endpoints whose terms are unclear or restrictive. For IoT, the public MQTT brokers are sandboxes carrying other people's test traffic, not curated data.

| Source | Push/poll | Endpoint | Freshness and limits | Licence / caveats | Chk |
|---|---|---|---|---|---|
| Seattle Fire 911 (Socrata) | Poll, JSON | `https://data.seattle.gov/resource/kzjm-xkqj.json` | Newest incident minutes old at probe; filter with `$where` | Free app token raises limits | P |
| NYC 311, SF, LA (Socrata) | Poll, JSON | `data.cityofnewyork.us/resource/erm2-nwe9`, `data.sfgov.org/resource/nuek-vuh3`, `data.lacity.org/resource/2nrs-mtv8` | Lag varies by dataset | | P |
| FEMA IPAWS EAS alerts | Poll, Atom | `https://apps.fema.gov/IPAWSOPEN_EAS_SERVICE/rest/feed` | Updated minutes before probe | | P |
| OpenFEMA | Poll, REST | `/api/open/v2/DisasterDeclarationsSummaries` | v1 path now 404 | | P |
| MLB StatsAPI | Poll, JSON | `statsapi.mlb.com/api/v1.1/game/{pk}/feed/live` | Pitch-by-pitch live feed | Responses carry an MLB copyright notice restricting use | P |
| NHL web API | Poll, JSON | `https://api-web.nhle.com/v1/score/now` | Live scoreboard | Unofficial, undocumented | P |
| ESPN site API | Poll, JSON | `https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard` | Live scoreboards | Unofficial; no ToS grant | P |
| [OpenF1](https://openf1.org/) (free) | Poll, REST | `https://api.openf1.org/v1/...` | **Historical only**; 3 req/s, 30/min; data within 30 min of a session counts as live (paid) | | D, P |
| TheSportsDB (shared test key `123`) | Poll, REST | `api.thesportsdb.com/api/v1/json/123/livescore.php` | Returned 200; free-key limits unknown | Real live scores need premium | P |
| OpenDota | Poll, JSON | `https://api.opendota.com/api/live` | Live Dota 2 matches | | P |
| Sleeper | Poll, JSON | `https://api.sleeper.app/v1/state/nfl` | League state and players, not play-by-play | | P |
| NBA live CDN | Poll, JSON | `cdn.nba.com/static/json/liveData/...` | Returned 403 to plain curl | Header-gated; unreliable | P (failed) |
| [HiveMQ public broker](https://hivemq.com/public-mqtt-broker) | Push, MQTT | `broker.hivemq.com` 1883, WS 8000, TLS 8883, TLS WS 8884 | Port 8000 reported flaky ([forum](https://community.hivemq.com/t/connecting-to-broker-using-websocket-port-8000/2525)) | Shared test traffic only | D |
| test.mosquitto.org | Push, MQTT | `test.mosquitto.org:1883` | Ports and auth variants not verified | Test traffic only | U |
| ThingSpeak public channels | Poll, JSON | `api.thingspeak.com/channels/<id>/feeds.json` | Per channel | | P |
| Steam concurrent players | Poll, JSON | `ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=730` | Returned 939,767 CS2 players at probe | `GetAppList/v2` now 404 | P |

## Part 2: feeds that need an API key

Keys split three ways. A **Free key** costs nothing and has no paid upsell that matters for hobby use (government and research APIs mostly). **Freemium** means a free tier exists but real-time, volume or commercial use sits behind payment. **Paid** means no usable free tier for live data. Many free keys come with personal or non-commercial licences, flagged in the caveats column.

### Markets: real-time stocks remain the most expensive gap

| Source | Tier | Push/poll | Endpoint / access | Free-tier limits | Caveats | Chk |
|---|---|---|---|---|---|---|
| [Deribit raw feeds](https://docs.deribit.com/articles/market-data-collection-best-practices) | Free key | Push, WS | `wss://www.deribit.com/ws/api/v2` after auth | Up to 500 channels per `public/subscribe` | Aggregated (100 ms) channels may be keyless; raw tick feeds need auth | D |
| [Polymarket live prices](https://docs.polymarket.com/market-data/websocket/overview) | Free key | Push, WS | `wss://ws-live-v2.polymarket.com/ws` with CLOB API credentials | Equities up to 5 updates/s | Chainlink feeds need a separate `chainlink_api_key`; RTDS recently migrated | D |
| [Kalshi](https://docs.kalshi.com/websockets/websocket-connection) | Free key (tiers unknown) | Push, WS | `wss://external-api-ws.kalshi.com`, key headers at handshake | Tier connection limits (429) | Key needed even for public channels | D |
| [Alpaca](https://docs.alpaca.markets/docs/about-market-data-api) Basic | Freemium | Push, WS | `wss://stream.data.alpaca.markets/v2/iex` | IEX feed only, 30 symbols; 200 historical calls/min | IEX is a small slice of US volume; SIP is paid | D |
| [Finnhub](https://finnhub.io/pricing) | Freemium | Push, WS and REST | `finnhub.io` | 60 calls/min; WS reportedly 50 symbols | Personal use | D |
| [Twelve Data](https://twelvedata.com/pricing) Basic | Freemium | Poll (WS trial) | `twelvedata.com` | 8 credits/min, 800/day; WS only 8 trial credits | Non-commercial | D |
| [Tiingo](https://www.tiingo.com/about/pricing) Starter | Freemium | Poll | `api.tiingo.com` | 50 req/h, 1,000/day, 500 symbols/month | Internal use only | D |
| [Alpha Vantage](https://www.alphavantage.co/premium/) | Freemium | Poll | `alphavantage.co` | 25 req/day; no WS | Real-time US needs premium ($49.99+) | D |
| [EODHD](https://eodhd.com/pricing) | Freemium | Poll | `eodhd.com` | 20 calls/day, 15-min delayed | No real-time WS on free | D |
| [Massive (ex-Polygon.io)](https://www.massive.com/blog/iex-cloud-migration-guide) | Paid for real-time | Push, WS | `massive.com` | Free tier unclear after rebrand | Real-time WS on higher tiers; sources conflict on prices | S |
| [Databento](https://databento.com/pricing) | Paid (signup credit) | Push, live API | `databento.com` | Usage-based | | D |
| [CoinGecko](https://www.coingecko.com/en/api/pricing) Demo | Freemium | Poll | `api.coingecko.com` | 100 calls/min, 10,000 credits/month; no WS (WS from Basic plan) | Attribution required | D |
| [CoinMarketCap WS](https://coinmarketcap.com/api/documentation/pro-api-websocket/overview) | Paid | Push, WS | `X-CMC_PRO_API_KEY` header | Startup+ plans only | Beta, no SLA | D |
| [CoinCap v3](https://pro.coincap.io/api-docs) | Free key (limits unknown) | Poll | `pro.coincap.io` | Not retrievable | v2 being phased out | D |
| [FRED](https://fred.stlouisfed.org/docs/api/api_key.html) | Free key | Poll | `api.stlouisfed.org` | Limit not on page | Macro series, not intraday | D |
| [Alchemy](https://www.alchemy.com/pricing) | Freemium | Push (WS subs) and poll | Key in URL | 30M CU/month, 300 CU/s | WS caps not stated | D |
| [Helius](https://www.helius.dev/pricing) (Solana) | Freemium | Push (standard WS) | Key in URL | 1M credits/month, 10 RPC req/s | Enhanced `transactionSubscribe` and LaserStream paid | D |
| [Infura](https://www.infura.io/pricing) | Freemium | Poll/WS | Key in URL | Page contradicts itself (3M vs 6M daily credits) | | D |
| [QuickNode](https://www.quicknode.com/pricing) | Freemium (trial) | Poll/WS | Key in URL | 10M credits, 15 req/s, 1 endpoint | WS support ambiguous | D |
| [Etherscan](https://docs.etherscan.io/resources/rate-limits) | Freemium | Poll | `api.etherscan.io` | 3 calls/s, 100,000/day | Free covers "selected chains" | D |
| Whale Alert, The Graph | Freemium | WS alerts paid / GraphQL | | Not verified | | U |

### Transport: the free keys you need for live ships, US transit and satellites

| Source | Tier | Push/poll | Endpoint / access | Free-tier limits | Caveats | Chk |
|---|---|---|---|---|---|---|
| [AISStream.io](https://aisstream.io/documentation) | Free key | Push, WS | `wss://stream.aisstream.io/v0/stream`, key in subscribe JSON within 3 s | 3 connections per account and IP; bounding box required | Server-side only (no browsers); bandwidth limits on uncompressed links from Sept 2026, enable permessage-deflate; no SLA | D |
| [OpenSky](https://openskynetwork.github.io/opensky-api/rest.html) (OAuth2) | Free key | Poll, REST | OAuth2 client credentials, 30-min tokens | 4,000 credits/day (8,000 for feeders); 1 h history at 5 s | Basic auth no longer accepted | D |
| [BarentsWatch AIS](https://developer.barentswatch.no/docs/AIS/live-ais-api) | Free key | Poll/stream API | OAuth2 client credentials | Max 14 days history | Norway | D |
| [Global Fishing Watch](https://globalfishingwatch.org/our-apis/documentation/docs/license-rate-limits) | Free key | Poll, REST | Bearer token | Daily/monthly limits (numbers not read) | **CC BY-NC 4.0**; events, not raw positions | D |
| [FlightAware AeroAPI](https://flightaware.com/commercial/aeroapi/) | Freemium | Poll plus push alerts | Key | Personal tier, small free allowance (S) | [Personal licence](https://www.flightaware.com/commercial/aeroapi/AeroAPI_Personal_License_Jul2026_v2.pdf): personal/academic only | D |
| [AviationStack](https://aviationstack.com/product) | Freemium | Poll | Key | 100 req/month | Non-commercial; schedules, not live tracking | D |
| [ADS-B Exchange](https://www.adsbexchange.com/api-lite/), [Flightradar24](https://www.flightradar24.com/blog/b2b/how-to-get-started-with-the-flightradar24-api/) | Paid | Poll | Key | None | ADSBx via RapidAPI (~$10/10k req, S); FR24 price not found | D, S |
| [VesselFinder](https://api.vesselfinder.com/), MarineTraffic | Paid | Poll | Credits | None (5,000 credits = EUR 175, [S](https://apis.io/plans/vesselfinder/vesselfinder-plans-pricing/)) | Satellite AIS is paid-only | S |
| [Space-Track](https://www.space-track.org/documentation) | Free key (account) | Poll, REST | Login cookie | Under 30 req/min and 300/h; GP 1/h; SATCAT 1/day | Account renewed periodically | D |
| [CTA Chicago](https://www.transitchicago.com/developers/traintracker/) | Free key | Poll | Key | Bus 100,000/day ([guide](https://www.transitchicago.com/assets/1/6/cta_Bus_Tracker_API_Developer_Guide_and_Documentation_2025-04-21.pdf)), Train 50,000/day | | D |
| [WMATA](https://developer.wmata.com/license) | Free key | Poll | Key | 10 calls/s, 50,000/day ([S](https://rdrr.io/cran/metro/man/wmata_key.html)) | | S |
| [MTA Bus Time](https://bustime.mta.info/wiki/Developers/GTFSRt) | Free key | Poll, GTFS-RT/SIRI | Key | Not read | | D |
| [511.org SF Bay](https://511.org/open-data/transit) | Free key | Poll, GTFS-RT | Key | **60 req/hour** default ([thread](https://groups.google.com/g/511sfbaydeveloperresources/c/Jb9Feh6Bedg)) | Raise on request | D |
| [TfL](https://api-portal.tfl.gov.uk/) | Free key | Poll | `app_key` | ~500 req/min (S) | | S |
| [Transport for NSW](https://opendata.transport.nsw.gov.au/developers/api-basics) | Free key | Poll, GTFS-RT | Key | 60,000 calls/day, 5 req/s | 403 on throttle | D |
| [opentransportdata.swiss](https://ckan.opendata.swiss/perma/gtfs-sa@oevch) | Free key | Poll, GTFS-RT | Key | Not found | | D |
| [Digitransit / HSL](https://digitransit.fi/en/developers/apis) | Free key | Poll, GraphQL | `digitransit-subscription-key` | Not stated | Key required since 2023-04-03 | D |
| [DB Timetables](https://pypi.org/project/db-timetable-api) | Free key | Poll | `DB-Client-Id` + `DB-Api-Key` | ~60 req/min (S) | | S |
| [Network Rail / Darwin (UK)](https://www.networkrail.co.uk/who-we-are/transparency-and-ethics/transparency/open-data-feeds/) | Free key (registration) | Push, STOMP moving to Kafka | Rail Data Marketplace | Not stated | Migration to Kafka on RDM in 2026 ([thread](https://groups.google.com/g/openraildata-talk/c/_vF-G5ORvJ4)); STOMP end date unofficial | S |
| [Transitland](https://www.transit.land/plans-pricing/), [Mobility Database](https://github.com/MobilityData/mobility-database-catalogs) | Freemium / Free key | Poll | Key / refresh token | Free quota unverified | Catalogs for finding feed URLs, not live data | D |
| [TomTom Traffic](https://developer.tomtom.com/pricing) | Freemium | Poll | Key, no card | 2.5K/month on flow/incident vector tiles (third parties disagree) | Pricing changed 2026-06-01 | D |
| [Waze for Cities](https://www.waze.com/wazeforcities/) | Partner only | Poll, GeoRSS | Application | Feed every 2 min | Agencies and road operators only, not individuals | D |
| [Launch Library 2](https://thespacedevs.com/llapi) | Paid (Patreon) | Poll | Key | Above 15 calls/h open limit | | S |

### Weather, air quality and hazards: free keys for government data, freemium for vendors

| Source | Tier | Push/poll | Endpoint / access | Free-tier limits | Caveats | Chk |
|---|---|---|---|---|---|---|
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/api/area/) | Free key | Poll | `MAP_KEY` | 5,000 transactions per 10 min | Ultra-real-time fires under 60 s for much of US/Canada; NRT within 60 min elsewhere | D |
| [NASA api.nasa.gov](https://api.nasa.gov/assets/html/authentication.html) (DONKI etc.) | Free key | Poll | `api_key` (or `DEMO_KEY`) | DEMO_KEY 30/h and 50/day per IP; registered 1,000/h | | D |
| [OpenAQ v3](https://docs.openaq.org/using-the-api/api-key) | Free key | Poll | `X-API-Key` header | Limits on a page not read | v1/v2 return 410 | D |
| [WAQI / aqicn](https://aqicn.org/data-platform/token/) | Free key | Poll | Token via form | 1,000 req/s default | No paid apps, no redistribution of cached data; attribution mandatory | D |
| [AirNow](https://docs.airnowapi.org/) | Free key (likely) | Poll | Account login | 500/h commonly cited (U) | US/Canada | S |
| [PurpleAir](https://community.purpleair.com/t/api-pricing/4523) | Freemium (points) | Poll | Key | 1M free points at signup | Then about $10 per million points (S) | S |
| [ReliefWeb](https://apidoc.reliefweb.int/) | Free key (approved appname) | Poll | `appname` parameter | Not stated | Approval by email | D |
| [Open-Meteo](https://open-meteo.com/en/pricing) commercial | Paid | Poll | `apikey` on customer-api | 1M to 50M+ calls/month | Needed for any commercial use | D |
| [OpenWeatherMap](https://openweathermap.org/price) | Freemium | Poll | `appid` | 60/min and 1M/month on basic APIs; One Call 1,000/day free then $0.0015/call | ODbL on all plans | D |
| [WeatherAPI.com](https://www.weatherapi.com/pricing.aspx) | Freemium | Poll | Key | 100,000 calls/month, 10 req/s | Link-back requested | D |
| [Visual Crossing](https://www.visualcrossing.com/weather-data-editions/) | Freemium | Poll | Key | 30,000 records/month, 1 concurrent request | Attribution; no redistribution on any plan | D |
| [Pirate Weather](https://pirateweather.net/) | Freemium | Poll | Key in URL path | 10,000 calls/month | Open source, self-hostable | D |
| [Tomorrow.io](https://www.tomorrow.io/weather-api/) | Freemium | Poll | Key | 1 location, 1 alert; numeric limits U | Minutely data Enterprise-only | D |
| [Synoptic Data](https://synopticdata.com/pricing/) | Free key (academic) / Paid | Poll | Token | Open Access tier only for researchers | Commercial tiers paid | D |
| [Netatmo public data](https://dev.netatmo.com/guideline) | Free key (OAuth app) | Poll | OAuth | Conflicting figures (50 per 10 s per app etc.) | Commercial use needs contact | S |
| [Ambient Weather](https://ambientweather.docs.apiary.io/) | Free key | **Push, Socket.io** | API key plus application key | Rate-limited, figures not seen | Your own stations | D |
| [Weather Underground PWS](https://community.home-assistant.io/t/weather-underground-api-keys-are-available-for-pws-transmitters-but-integration-not-working/105246) | Free key (station owners) | Poll | Key | Not found | Only if you upload from your own station | S |
| [Meteomatics](https://www.meteomatics.com/en/weather-api/) | Paid | Poll | Basic auth | None | Quote-based | D |
| [AWS SNS new-object topics](https://registry.opendata.aws/noaa-goes/) (GOES, JPSS, Sentinel-1) | Free (AWS account) | Push, SNS to Lambda/SQS | Subscribe from your AWS account | AWS charges for your resources | Data itself is keyless on S3 | D |

### Social, developer and security feeds: tokens everywhere except Bluesky

| Source | Tier | Push/poll | Endpoint / access | Free-tier limits | Caveats | Chk |
|---|---|---|---|---|---|---|
| [Bluesky Jetstream replay](https://bsky.network/docs/jetstream) | Free key (credential type not stated) | Push, WS | v2 endpoints with `cursor` | | Live tail stays open | D |
| [Mastodon streaming](https://docs.joinmastodon.org/methods/timelines/) | Free key (instance account) | Push, WS/SSE | `/api/v1/streaming/public` with app token | Per instance | Per-instance ToS | D |
| [X API](https://docs.x.com/x-api/getting-started/pricing.md) | Paid (pay-per-use) | Poll; streaming unclear | Prepaid credits | No free tier; $0.005 per post read; 3M post reads/month cap | Pricing doc does not mention streams | D |
| [Reddit](https://data365.co/blog/reddit-api-pricing) | Free key (non-commercial) / Paid | Poll | OAuth | ~100 queries/min | Commercial use needs a deal | S |
| [Threads keyword search](https://developers.facebook.com/documentation/threads/keyword-search) | Free key (app review) | Poll | Token plus `threads_keyword_search` | ~500 queries per 7 days ([S](https://ppc.land/meta-introduces-new-search-and-analytics-features-to-threads-api-platform/)) | No firehose | D |
| Telegram (Bot API, MTProto), Discord Gateway | Free key | Push (MTProto, Gateway WS) | Bot token / api_id | Not verified | Bots see only chats/servers they are in | U |
| [GitHub REST](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) | Free key | Poll | Personal token | 5,000 req/h | Use ETag; 304s are free | D |
| [Stack Exchange](https://apis.io/rate-limits/stackexchange/stackexchange-rate-limits/) | Free key | Poll | stackapps.com key | 10,000 req/day | | S |
| [Twitch EventSub](https://dev.twitch.tv/docs/chat/irc/) | Free key | Push, WS | `wss://eventsub.wss.twitch.tv/ws`, user token with `user:read:chat` | Not captured | Official route for chat | D |
| [YouTube live chat](https://developers.google.com/youtube/data/live/reference/rest/v3/liveChatMessages/streamList) | Free key | Push-ish (`streamList`) / poll | API key/OAuth | 10,000 units/day; 5 units per call | Quota raise needs audit | D |
| [Kick](https://docs.kick.co/api/webhooks) | Free key (gated) | Push, webhooks | OAuth | | Access by email request | D |
| [NewsAPI](https://apicostcalc.com/newsapi.html), [GNews, Mediastack](https://geekflare.com/guides/global-news-api/) | Freemium | Poll | Key | NewsAPI 100/day, ~24 h delayed | Free tiers are development-only or non-commercial | S |
| [Google Trends API](https://developers.google.com/search/apis/trends) | Free key (alpha, by application) | Poll | Application | | No GA found | D |
| [abuse.ch](https://urlhaus.abuse.ch/api/) (URLhaus, ThreatFox) | Free key | Poll | `Auth-Key` header | Fair use | Required since 2025-06-30 | D |
| [AlienVault OTX](https://dev.to/0012303/alienvault-otx-has-a-free-api-threat-intelligence-from-200000-contributors-3kn7) | Free key | Poll, TAXII | Registration | Not published | | S |
| [GreyNoise](https://www.wiz.io/academy/must-follow-threat-intel-feeds) | Freemium | Poll | Key | Community quota not found | | S |
| [Cloudflare Radar](https://developers.cloudflare.com/radar/get-started/first-request/) | Free key (likely) | Poll | Bearer token, Radar Read | Not stated | Outages, traffic, CT data | D |
| Shodan stream | Paid | Push, HTTP stream | `stream.shodan.io` | | | U |
| [Wikimedia APIs (authenticated)](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits) | Free key | Poll | OAuth 2.0 | Higher than anonymous | | D |

### Energy, fuel, civic, sports and IoT

| Source | Tier | Push/poll | Endpoint / access | Free-tier limits | Caveats | Chk |
|---|---|---|---|---|---|---|
| [ERCOT Public API](https://developer.ercot.com/applications/pubapi/user-guide/registration-and-authentication/) | Free key | Poll | `Ocp-Apim-Subscription-Key` plus ID token | [Known limits page](https://developer.ercot.com/applications/pubapi/known-limits/); ~30 req/min and US-only (S) | | D |
| [PJM Data Miner 2](https://pjm.com/-/media/etools/data-miner-2/data-miner-2-api-guide.ashx) | Free key | Poll | `Ocp-Apim-Subscription-Key` | Not stated | Approval may take days (S); [auth update Q3 2026](https://www.pjm.com/-/media/DotCom/committees-groups/forums/tech-change/2026/20260518/20260518-item-04b---product-roadmap---data-miner.pdf) | D |
| ISO-NE web services | Free key (account) | Poll | Credentials | Not verified | Returned 401 without credentials | P |
| [EIA Open Data v2](https://www.eia.gov/opendata/documentation.php) | Free key | Poll | `api_key` URL param | 5,000 rows/request | Hourly grid monitor, not sub-hourly | D |
| [ENTSO-E Transparency](https://transparencyplatform.zendesk.com/hc/en-us/articles/12783148966036-API-Rate-Limit-Part-1) | Free key (by email) | Poll | Token from transparency@entsoe.eu, ~3 working days | 400 req/min per token | 15/60-min data | D |
| [Electricity Maps](https://electricitymaps.com/free-tier) | Freemium | Poll | Token | Latest + 24 h, restricted zones | **Personal/non-commercial**; paid from EUR 2,500/yr per country | D |
| WattTime | Freemium | Poll | Registration | Basic tier limits not retrieved | | P |
| [GridStatus.io](https://github.com/gridstatus/gridstatusio) | Freemium | Poll | `x-api-key` | ~500,000 rows/month (S) | Open-source `gridstatus` library scrapes ISOs keylessly | S |
| [Ember](https://ember-climate.org/data/api) | Free key | Poll | Key on request | | Monthly/yearly data, not live | D |
| [Tankerkoenig](https://creativecommons.tankerkoenig.de/) (DE fuel) | Free key | Poll | Key (registration paused at last read) | 1 req/min; home polling no more than every 5 min | CC BY 4.0 (history BY-NC-SA) | D |
| [UK Fuel Finder](https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email) | Free key | Poll | GOV.UK One Login plus OAuth2 | Capped, figure not retrieved | Registration problems reported | D |
| [Open Charge Map](https://community.openchargemap.org/t/reminder-api-keys-are-manadatory/218) | Free key | Poll | Key mandatory | Not published | | D |
| [NREL AFDC](https://developer.nrel.gov/docs/rate-limits) | Free key | Poll | api.data.gov key | DEMO_KEY 30/h | Station metadata, little live status | D |
| [Broadcastify Calls](https://www.broadcastify.com/calls/dev/) | Paid | Poll | Account | Prepay from $5, per-record billing | Live audio API via developer program; "police scanner" apps refused | D |
| [OpenF1 live](https://openf1.org/) | Paid | **Push, MQTT/WS** and REST | Sponsor tier EUR 9.90/month | 6 req/s, 60/min, 10 concurrent stream connections | Cheapest real sports push feed found | D |
| [football-data.org](https://www.football-data.org/pricing) | Freemium | Poll | `X-Auth-Token` | 12 competitions, 10 calls/min, delayed scores | Live scores from EUR 12/month | D |
| [The Odds API](https://the-odds-api.com/) | Freemium | Poll | Key | 500 credits/month | Paid $30-$249/month | D |
| API-Football | Freemium | Poll | Key | Not verified (403) | | U |
| [Riot Games](https://developer.riotgames.com/rate-limiting.html) | Free key (gated) | Poll | Dev key expires every 24 h | 20 req/s, 100 per 2 min | Production key needs approved app | D |
| [The Things Network](https://www.thethingsnetwork.org/forum/t/the-things-network-fair-use-policy/47689) | Free key | Push, MQTT | `eu1.cloud.thethings.network:8883`, app API key | Fair use: 30 s airtime, 10 downlinks per node per day | Only your own (or shared) devices | D |
| [PubNub](https://www.pubnub.com/docs/pricing/quotas) | Freemium | Push | Key | 200 MAU or 1M transactions/month | No public demo stream confirmed | D |

## Three edge cases break naive clients

The open/keyed split is not clean. Three patterns cause most surprises, and each needs handling in code rather than in sign-up.

**Keyless but identification required.** These feeds need no account, but they throttle or ban anonymous-looking clients. NWS requires a descriptive User-Agent and says it plans to replace it with an API key ([NWS](https://www.weather.gov/documentation/services-web-api)). MET Norway treats fake or random User-Agents as abuse ([MET ToS](https://api.met.no/doc/TermsOfService)). Sensor.Community has made a User-Agent mandatory since 2022 ([wiki](https://github.com/opendata-stuttgart/meta/wiki/APIs)). Wikimedia EventStreams asks for one too ([Wikitech](https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams)). Entur requires an `ET-Client-Name` header ([Entur](https://developer.entur.no/open-data/realtime)). Digitraffic has returned 429 to requests without a `Digitraffic-User` header since 2024-12-03 and identifies MQTT clients by client name ([Digitraffic](https://www.digitraffic.fi/en/news/2024/12/03/api-throttles-turned-on-en.html)). RIPE RIS Live wants a `client` query parameter and CO-OPS an `application` parameter. The NBA CDN rejected plain curl with 403, which suggests header gating.

**Streaming keyed, REST or basic channels open.** Polymarket's order-book socket is open, but its "live prices" socket for crypto and equity reference prices needs CLOB API credentials ([Polymarket](https://docs.polymarket.com/market-data/websocket/overview)). Deribit allows unauthenticated public calls per IP, yet its raw tick feeds need an authenticated connection ([Deribit](https://docs.deribit.com/articles/market-data-collection-best-practices)). Bluesky Jetstream's live tail is open, while v2 replay needs auth. OpenF1 is free for history but charges for anything within 30 minutes of a live session. The reverse also happens: Kalshi needs key headers even for public channels, CoinGecko's free Demo plan has no WebSocket at all, and Twelve Data's free WebSocket allowance is only 8 trial credits. GitHub, Stack Exchange, OpenSky and TfL all work anonymously at a fraction of their keyed quota.

**Free to use, not free to build on.** Non-commercial or personal-only terms cover Open-Meteo's free tier, adsb.fi, airplanes.live, FlightAware's personal tier, AviationStack free, Global Fishing Watch (CC BY-NC 4.0), Twelve Data Basic, Tiingo Starter (internal use only), Finnhub free, Electricity Maps free, AEMO NEMWeb, Reddit's free tier, the news API free tiers, and Synoptic's open-access tier (academics only). WAQI forbids paid apps and redistribution of cached data. Blitzortung, the community lightning network, prohibits commercial use and has no sanctioned public API, so scraping its map socket is a terms-of-service risk ([Blitzortung](https://www.blitzortung.org/en/compendium.php)). Unofficial endpoints (ESPN, NHL, ERCOT dashboards, CAISO Outlook CSV, Yahoo, Google News RSS, anonymous Twitch IRC) carry no licence grant at all, and MLB attaches a copyright notice to every StatsAPI response. Attribution is the price of the open licences: EMSC and MET Norway are CC BY 4.0, Digitraffic CC BY 4.0, Norway's Entur and Kystverket NLOD, OpenWeatherMap ODbL.

## Two dozen feeds tightened access or disappeared since 2023

Sources churn fast enough that any catalog older than a year misleads. The table lists the changes the research found; the marker shows how firmly each was confirmed.

| Source | What changed | When | Chk |
|---|---|---|---|
| [IEX Cloud](https://www.alphavantage.co/iexcloud_shutdown_analysis_and_migration/) | Shut down; assets later bought by its former head ([WatersTechnology](https://waterstechnology.com/trading-tech/7951983/facing-platform-shutdown-former-iex-cloud-head-buys-its-assets-in-11th-hour-bid)) | 2024-08-31 | D |
| [Polygon.io to Massive](https://www.massive.com/blog/iex-cloud-migration-guide) | Rebranded to Massive.com; existing APIs continue; free tier not confirmed on the new pricing page | 2025-2026 | S |
| [OpenAQ](https://docs.openaq.org/about/about) | v1 and v2 retired (HTTP 410); v3 needs a free key | 2025-01-31 | D |
| [USGS WaterServices](https://waterdata.usgs.gov/blog/api-waterservices-decom) | Deliberate degradation from November 2026, outages January 2027, decommission 2027-02-22 per a [DOI bulletin](https://content.govdelivery.com/accounts/USDOIGS/bulletins/42b03d7); move to Water Data OGC APIs | Now | D |
| [npm replication](https://github.blog/changelog/2025-02-27-changes-and-deprecation-notice-for-npm-replication-apis/) | Legacy CouchDB feeds deprecated; only a cut-down `_changes` endpoint survives | 2025-05-29 | D |
| [abuse.ch](https://abuse.ch/blog/community-first/) | Free `Auth-Key` now required on all APIs | 2025-06-30 | D |
| [OpenSky](https://openskynetwork.github.io/opensky-api/rest.html) | Username/password auth dropped; OAuth2 client credentials only | 2025-2026 | D |
| [CelesTrak](https://celestrak.org/NORAD/documentation/gp-data-formats.php) | One download per 2-hour update enforced (403); CSV became default format on 2026-05-09 | 2026-03-26 | D |
| [Twitch chat](https://dev.twitch.tv/docs/change-log/) | Non-secure IRC WebSockets decommissioned ([notice](https://discuss.dev.twitch.com/t/decommission-of-non-secure-websocket-connections-to-twitch-irc-servers/64142)); docs now require a token, EventSub recommended | 2025-08-15 | D |
| [Mastodon](https://blog.joinmastodon.org/2025/10/mastodon-4-5-for-devs/) | Anonymous streaming removed in v4.2; 4.5 can return 401 on tokenless timelines | v4.2 / Oct 2025 | D |
| [X API](https://docs.x.com/x-api/getting-started/pricing.md) | Pay-per-use credits, no free tier; $200 Basic plan retired per [Open Terms Archive](https://opentermsarchive.org/en/memos/x-replaces-its-dollar200-entry-level-api-plan-with-a-pay-per-use-model/) | 2026 | D, S |
| [Digitraffic](https://www.digitraffic.fi/en/news/2024/12/03/api-throttles-turned-on-en.html) | Requests without `Digitraffic-User` throttled | 2024-12-03 | D |
| [GitHub](https://github.blog/changelog/2025-05-08-updated-rate-limits-for-unauthenticated-requests/) | Unauthenticated limits tightened | 2025-05-08 | D |
| [Wikimedia APIs](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits) | New per-client rate limits rolling out; higher for authenticated clients | 2026 | D |
| [EarthScope SeedLink](https://ngf.earthscope.org/news/seedlink-service-moving-part-our-cloud-transition) | Moved to `rtserve.earthscope.org`; old IRIS host redirected | 2026-06-08 | D |
| [NWS / NOAA products](https://www.weather.gov/media/notification/pdf_2026/scn26-47_Retirement_of_NAM_SREF_HREF_HiresW_NAM_MOS.pdf) | NAM, SREF, HREF, HiresW, NAM MOS retiring; NCEI ISD access moved ([NESDIS](https://www.nesdis.noaa.gov/news/service-location-change-integrated-surface-data-global-hourly)); NOAAPort satellite broadcast may retire from 2027-08-31 ([PNS26-63](https://www.weather.gov/media/notification/pdf_2026/pns26-63_NOAAPort_retire_feedback.pdf)) | 2026-2027 (dates from summaries; confirm in PDFs) | S |
| [UK Darwin / Network Rail](https://groups.google.com/g/openraildata-talk/c/RkDWTMgMlxA) | Open data moving from STOMP to Kafka on the Rail Data Marketplace; no official end date found | 2026 | S |
| [AISStream](https://aisstream.io/documentation) | Bandwidth limits on uncompressed connections | Sept 2026 | D |
| [Digitransit](https://digitransit.fi/en/developers/apis) | API key required; Digitransit-hosted GTFS-RT deprecated | 2023-04-03 | D |
| Smaller breaks | CoinCap v3 now keyed ([CoinCap](https://pro.coincap.io/api-docs)); OpenFEMA v1 returns 404, use v2 (P); Steam `GetAppList/v2` returns 404 (P); OKX port 8443 retiring ([OKX](https://www.okx.com/docs-v5/en/#overview-websocket-overview)); TomTom pricing changed 2026-06-01 ([TomTom](https://docs.tomtom.com/pricing/price-announcement)); ReliefWeb requires an approved appname ([ReliefWeb](https://apidoc.reliefweb.int/)); ADSB One reportedly merged into airplanes.live in April 2026 (U) | Various | Mixed |

## Ten starter feeds push events with little or no signup

For real-time analysis the scarce resource is a true push stream with a high event rate and no gatekeeping. These picks meet that bar, except AISStream, which needs only a free key and is the best global ship stream. Pair each with a local buffer (a queue or a time-series store) because none of them offers durable replay to anonymous users.

| Feed | Protocol | Why it is a good first pick | Watch out for |
|---|---|---|---|
| [Wikimedia EventStreams](https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams) | SSE | Every edit on every wiki; ~936 KB in 15 s at probe; trivial to consume with curl | 15-min reconnects; send a User-Agent; filter client-side |
| [Bluesky Jetstream](https://bsky.network/docs/jetstream) | WebSocket | Whole social network as JSON with server-side collection filters | Tens of GB/day unfiltered; replay needs auth |
| [Binance](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams) / [Coinbase](https://docs.cdp.coinbase.com/exchange/websocket-feed/overview) WebSockets | WebSocket | Trades and 100 ms depth for hundreds of pairs; 24/7 | Binance US geo-block; 24 h reconnect; no redistribution |
| [Hyperliquid](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket) / [Bybit](https://bybit-exchange.github.io/docs/v5/ws/connect) | WebSocket | Perpetual futures trades, books and funding without a key | Per-IP connection caps |
| [Polymarket market channel](https://docs.polymarket.com/market-data/websocket/overview) | WebSocket | Live prediction-market order books and trades | Live reference prices are keyed |
| [EMSC SeismicPortal](https://www.seismicportal.eu/realtime.html) | WebSocket | Global earthquakes pushed on insert and update | Low event rate; CC BY attribution |
| [RIPE RIS Live](https://ris-live.ripe.net/) | WebSocket | Live global BGP updates, high volume, rich filters | Set a `client` name |
| [Digitraffic MQTT](https://www.digitraffic.fi/en/marine-traffic/) | MQTT over WSS | Live ships, trains and road data from one national platform | Finland/Baltic only; send identification |
| [mempool.space](https://mempool.space/docs/api/websocket) | WebSocket | Live Bitcoin blocks, mempool and address tracking | Tracked-address caps |
| [AISStream.io](https://aisstream.io/documentation) (free key) | WebSocket | Global AIS positions by bounding box | 3 connections; server-side only; enable compression |

Close behind are [Environment Canada AMQP](https://eccc-msc.github.io/open-data/msc-datamart/amqp_en/) (weather alerts and observations pushed anonymously), [EarthScope SeedLink](https://docs.earthscope.org/service/seedlink) (raw seismic waveforms, 5-connection cap), Manifold's market WebSocket and Kystverket's raw AIS TCP socket. For poll-based work that still feels live, the best ratio of freshness to effort is USGS quakes (1 min), the 5-minute grid files from CAISO, NYISO, AEMO and Elexon, Seattle Fire 911 on Socrata, and GBFS bikeshare feeds.

## Conclusion

The practical boundary for a solo developer is not "free versus paid" but "push versus poll" and "personal versus commercial." Push streams cluster where the publisher benefits from wide distribution: exchanges courting traders, open-protocol networks (Bluesky, Nostr, BGP collectors), and science agencies. Domains with a commercial data business behind them, such as equities, flight tracking, satellite AIS, sports scores and premium weather, keep push delivery behind payment and leave the public a polled or delayed tier. That pattern predicts where to look for any domain not covered here: if an open protocol or a public-science mandate sits underneath, expect an open stream; if a licensed data vendor sits underneath, expect a key and a non-commercial clause.

The churn table carries the second lesson. Within two years, more than a dozen open sources added keys, headers or hard limits, while only a couple moved the other way (Coinbase Advanced Trade opened most channels to anonymous use, and the MTA subway feeds reportedly dropped their key). A client that sends a real User-Agent, reads keys from configuration even for "keyless" feeds, honours `ttl` and `Expires`, and reconnects with resume tokens will survive the next round of tightening; one that hard-codes anonymous access will not. Rows marked S or U, including Gemini, Bitstamp, Solana RPC, Nostr, Hacker News, OSM diffs, Certstream and most free-tier numbers from pricing aggregators, should be re-checked against live documentation before any build depends on them.
