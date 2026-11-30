# Live data feeds: energy grids, civic/public safety, sports, misc/IoT (as of 2026-11-30)

Method note: "Probed" means I ran an unauthenticated curl on 2026-11-30 from the research machine (status/payload checked live). Such entries are verified for OPEN access and freshness at that moment, but not for ToS or rate limits unless a doc is cited. Official docs often could not be fetched (WebFetch returned empty or 403 on several), so limits from third-party catalogs (apis.io etc.) are flagged as unverified. Legend: OPEN = no account/key; KEY-free / KEY-freemium / KEY-paid.

## Electricity grids

### Takeaway
Most grid operators have an open, no-key feed that is updated every 1 to 5 minutes (CAISO, ERCOT dashboards, NYISO, AEMO, Elexon, UK Carbon Intensity, Energy-Charts, NESO), but almost all are polled files/JSON, not push streams. Keyed APIs (EIA, ENTSO-E, PJM, ERCOT official API, GridStatus, Ember) are free except Electricity Maps and WattTime beyond their free tiers. ISO-NE web services also need credentials.

### Cited Findings
- UK Carbon Intensity API: OPEN, no auth, JSON REST, half-hourly settlement periods with forecast up to 2 days ahead; date range caps 14 days (intensity) / 30 days (stats); generation mix and regional endpoints are labelled beta. Probed: `https://api.carbonintensity.org.uk/intensity` returned a current 15:00-15:30Z record (200). Rate limits not stated. — [docs](https://carbon-intensity.github.io/api-definitions/)
- Elexon BMRS/Insights API (GB): OPEN in practice. Probed `https://data.elexon.co.uk/bmrs/api/v1/datasets/FUELINST?format=json` with no key: 200 JSON, latest record publishTime 15:55Z, i.e. 5-minute fuel-mix instant generation. Official docs pages failed to load, so documented rate limits and any optional key are a gap. REST only, no stream seen.
- NESO Data Portal (GB, ex National Grid ESO): CKAN API at `https://api.neso.energy/api/3/action/` (probed `package_list`: 200, no key). NESO guidance recommends at most 1 request/second; a "2 requests/minute on datastore" figure is third-party and unconfirmed. License is NESO Open Licence (OGL v3-based) applied per dataset, so check each dataset. Mostly half-hourly/daily datasets rather than a real-time stream. — [NESO API guidance](https://www.neso.energy/api-guidance), [licence](https://www.neso.energy/data-portal/NESO-open-licence)
- Energy-Charts (Fraunhofer ISE, DE/Europe): OPEN. Probed `https://api.energy-charts.info/public_power?country=de`: 200 JSON, 15-minute (900 s) timestamps. Docs page text could not be read, so licence/limits not verified. — [API](https://api.energy-charts.info/)
- CAISO (California): OPEN. Probed `https://www.caiso.com/outlook/current/fuelsource.csv`: 200 CSV, 5-minute generation by fuel incl. batteries and imports (Today's Outlook is CSV, no JSON found). OASIS `https://oasis.caiso.com/oasisapi/SingleZip?queryname=...&resultformat=6` returned a zip with no key (200). CAISO applies a global rate limit per namespace (WS, OASIS, ADS); numeric value not found; the gridstatus client sleeps 5 s between OASIS calls by default. — [CAISO OASIS FAQ](https://www.caiso.com/Documents/OASIS-Frequently-Asked-Questions.pdf), [apis.io summary](https://apis.io/apis/caiso/caiso-oasis-download-api/), [gridstatus caiso source](https://opensource.gridstatus.io/en/0.20.0/_modules/gridstatus/caiso.html)
- ERCOT (Texas): two tiers. (1) Official Public API (`api.ercot.com`) needs registration on the API Explorer site, a subscription key (`Ocp-Apim-Subscription-Key` header) plus an ID token; free; ERCOT has a "known limits" page (numbers not captured); a third-party catalog says 30 requests/min and blocks non-US requests (unverified). — [ERCOT registration docs](https://developer.ercot.com/applications/pubapi/user-guide/registration-and-authentication/), [known limits](https://developer.ercot.com/applications/pubapi/known-limits/), [apis.io](https://apis.io/providers/ercot/). (2) Undocumented but OPEN dashboard JSON: probed `https://www.ercot.com/api/1/services/read/dashboards/fuel-mix.json`: 200, lastUpdated 2026-11-30 09:56 CST (5-minute-ish). Unofficial, may change.
- PJM Data Miner 2 (US Mid-Atlantic): KEY-free. Register at apiportal.pjm.com, need a PJM Tools account; key in `Ocp-Apim-Subscription-Key` header to `api.pjm.com`; probed endpoint returned 401 without key. Third-party note says approval may take days (unverified). PJM's May 2026 roadmap lists a security protocol update rolling out to Data Miner API users in Q3 2026, so re-check auth. — [PJM API guide](https://pjm.com/-/media/etools/data-miner-2/data-miner-2-api-guide.ashx), [roadmap](https://www.pjm.com/-/media/DotCom/committees-groups/forums/tech-change/2026/20260518/20260518-item-04b---product-roadmap---data-miner.pdf)
- NYISO (New York): OPEN CSV. Probed `https://mis.nyiso.com/public/csv/realtime/20261130realtime_zone.csv`: 200, latest row 13:15 local, 5-minute LBMP by zone. File-per-day pattern, poll the day's CSV.
- MISO: OPEN-ish data broker `https://api.misoenergy.org/MISORTWDDataBroker/DataBrokerServices.asmx?messageType=getfuelmix&returnType=json` returned 200 but body `{"error":"no data"}` for my params; the error points at `misoenergy.org/markets-and-operations/rtdataapis`. Parameters/usable messageTypes need verifying on that page. Treat as unverified.
- SPP: portal.spp.org reachable (200); I did not verify an open real-time API or its auth. Gap.
- ISO-NE: `webservices.iso-ne.com/api/v1.1/...` returned 401 without credentials (KEY/account, free ISO-NE account). Credentials details not verified.
- AEMO NEMWeb (Australia): OPEN. Probed `https://www.nemweb.com.au/Reports/Current/Dispatch_SCADA/`: 200 HTML directory of zipped CSV files, newest file for dispatch interval 2026-12-01 02:00 (market time, AEST) i.e. 5-minute files. AEMO says data is informational and not for commercial use, no availability guarantee. — [AEMO MMS dispatch page](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/dispatch), [nemwebR](https://github.com/aleemon/nemwebR)
- EIA Open Data API v2 (US hourly grid monitor `/electricity/rto`): KEY-free (emailed after registration), key must be in URL param `api_key`; JSON max 5,000 rows/request; exact per-second/hour limits not in the doc, exceeding them temporarily suspends the key. Probed without key: 403. Hourly data, not sub-hourly. — [EIA docs](https://www.eia.gov/opendata/documentation.php)
- ENTSO-E Transparency Platform (Europe): KEY-free. Token by emailing transparency@entsoe.eu ("RESTful API access"), granted in ~3 working days; limit 400 requests/min per token (per ENTSO-E help center; a third-party says per IP and 10-min ban, unverified). Probed without token: 401. Data cadence is 15/60 min depending on dataset. — [ENTSO-E rate-limit article](https://transparencyplatform.zendesk.com/hc/en-us/articles/12783148966036-API-Rate-Limit-Part-1)
- Electricity Maps (global carbon intensity): freemium. Free API tier is personal/non-commercial only, latest + past 24 h, restricted zones; Home Assistant docs say 1 zone and 50 req/hour (older, third-party); evcc says no forecasts in free tier; paid sustainability data "from EUR 2,500" per year per country. One blog claims free is now restricted to academics/Home Assistant users, contradicting official pages. Probed v3 without token: 401. — [Electricity Maps free tier](https://electricitymaps.com/free-tier), [pricing](https://www.electricitymaps.com/pricing), [HA docs](https://www.home-assistant.io/components/sensor.co2signal/)
- WattTime (marginal emissions): KEY via registration; free "Basic" tier exists but limits not retrieved (docs page was empty). Probed login without credentials: 401. Gap on exact tier limits.
- GridStatus.io API: KEY-freemium. Key from gridstatus.io/settings/api (header `x-api-key`); free plan reported as 500,000 rows/month from aggregator sites citing the client README (not confirmed on official pricing); per-second/minute/hour limits exist and are reported by `/v1/api_usage`; 429 on excess. Probed without key: 401. Open-source `gridstatus` Python library scrapes ISO sites directly with no key. — [gridstatusio GitHub](https://github.com/gridstatus/gridstatusio), [error handling docs](https://docs.gridstatus.io/developers/concepts/error-handling)
- Ember (global/monthly+yearly electricity): KEY-free. Key freely requested at ember-energy.org/data/api (docs at api.ember-climate.org/docs); data is monthly/yearly, so not real-time. Probed without key: 403. CC BY 4.0 claim comes from a third-party comparison, unconfirmed. — [Ember](https://ember-climate.org/data/api)

### Inferences
- True push streaming (WebSocket/SSE/MQTT) is absent from every grid source above; plan on 1 to 5 minute polling of files/JSON. Cheapest high-frequency open set: CAISO, NYISO, AEMO, Elexon, ERCOT dashboard JSON, Carbon Intensity.
- ERCOT unofficial dashboard JSON, MISO broker and CAISO outlook CSV are undocumented web endpoints, so they carry breakage/ToS risk.

### Gaps
- Official Elexon limits/ToS, SPP and MISO real-time API details, WattTime free-tier numbers, ERCOT exact limits, ISO-NE account terms, Electricity Maps current free-tier numbers: official pages not readable.

## Fuel and EV charging

### Takeaway
Germany (Tankerkoenig) and France (open government data) are the best fuel-price feeds; UK Fuel Finder is now a permanent government scheme but needs OAuth registration. EV charging live data needs a key (Open Charge Map, NREL AFDC).

### Cited Findings
- Tankerkoenig (Germany, fuel prices from MTS-K): KEY-free. Registration paused for maintenance at last read; free API is limited to 1 request/minute, 25 km radius search, home-automation polling no more than every 5 minutes at randomized times, bulk use prohibited; `prices.php` takes up to 10 station IDs; data CC BY 4.0, history BY-NC-SA 4.0 (history from June 2014). Oil companies barred. — [Tankerkoenig docs](https://creativecommons.tankerkoenig.de/)
- France prix-carburants: OPEN. Probed `https://donnees.roulez-eco.fr/opendata/instantane`: 200 application/zip (XML instant snapshot, no key). Update cadence and licence not verified in this session.
- UK Fuel Finder: official GOV.UK scheme; retailers had to report from 2 February 2026; one government page says the interim open-data scheme closed 1 May 2026 and Fuel Finder is permanent. Data via CSV download, email subscription or public API; API requires GOV.UK One Login and OAuth 2.0 client credentials (KEY-free in effect). Call frequency is capped (figure not retrieved); users must not bias/filter prices. A community post reports 403 on token requests despite valid credentials, and a trade article reported registration problems. — [GOV.UK access guidance](https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email), [fuel finder](https://www.gov.uk/guidance/fuel-finder)
- Open Charge Map: KEY-free. Community forum says API key mandatory for apps using the API; probed without key: 403. No published per-key limit found. — [OCM forum](https://community.openchargemap.org/t/reminder-api-keys-are-manadatory/218)
- NREL AFDC Alternative Fuel Stations API: KEY-free (api.data.gov key). `DEMO_KEY` limited to 30 req/IP/hour and 50/IP/day per api.data.gov manual (verify); real limits visible in X-RateLimit headers. My probe of the endpoint failed at network level (no HTTP code), so unconfirmed. Note: this is station metadata, real-time availability is limited. — [NREL rate limits](https://developer.nrel.gov/docs/rate-limits), [api.data.gov manual](https://api.data.gov/docs/developer-manual)

### Inferences
- NREL/AFDC has no true live connector status, so Open Charge Map or per-network feeds are needed for availability.

### Gaps
- UK Fuel Finder numeric rate limit and exact dev sign-up steps; roulez-eco update frequency/licence; AFDC current default limit.

## Civic, public safety, government

### Takeaway
Socrata open-data portals offer genuinely near-real-time, key-free incident feeds (Seattle Fire 911 is current to the minute). NWS and FEMA IPAWS feeds are open. Radio scanner audio (Broadcastify) is paid/gated.

### Cited Findings
- Seattle Fire 911 (Socrata `kzjm-xkqj`): OPEN (app token optional for higher limits). Probed `https://data.seattle.gov/resource/kzjm-xkqj.json?$limit=1&$order=datetime DESC`: newest incident 2026-11-30T07:44 local, so live. Poll with `$where=datetime > ...`.
- Other Socrata datasets probed OPEN (200 JSON): NYC 311 (`data.cityofnewyork.us/resource/erm2-nwe9`), SF (`data.sfgov.org/resource/nuek-vuh3`), LA (`data.lacity.org/resource/2nrs-mtv8`). Update lag varies by dataset (NYC 311 is roughly daily-hourly; not verified here). Socrata app tokens are free and raise throttling; exact limits not retrieved.
- FEMA IPAWS EAS feed (US alerts): OPEN Atom XML. Probed `https://apps.fema.gov/IPAWSOPEN_EAS_SERVICE/rest/feed`: 200, `updated` 2026-11-30T15:28Z. OpenFEMA REST v2 (`/api/open/v2/DisasterDeclarationsSummaries`) OPEN (200); v1 returned 404 (v1 path no longer works, use v2).
- NWS alerts (`api.weather.gov/alerts/active`): OPEN, but a `User-Agent` header is expected; my probe with `limit` parameter returned 400 ("limit not recognized"), so `limit` is not supported on that endpoint. Also CAP/ATOM. (Overlaps weather researchers.)
- Broadcastify: Calls Client API (recorded scanner calls) is self-serve pay-as-you-go (prepay min $5, per-record billing, spend cap, sign in with RadioReference/Broadcastify account). Live Audio Feed Catalog API goes through the Developer Program; no public rate card; Broadcastify says it will not approve "police scanner" style apps or ones that replicate its front door on live audio. Consumer Premium is a separate paid subscription. RadioReference DB API gives no Broadcastify audio. — [Broadcastify Calls dev](https://www.broadcastify.com/calls/dev/), [feed catalog API](https://support.broadcastify.com/hc/en-us/articles/204740425-Live-Audio-Feed-Catalog-API), [Calls Client API](https://support.broadcastify.com/hc/en-us/articles/50488286518427-Broadcastify-Calls-Client-API)
- PulsePoint: no public API; only unofficial reverse-engineered use, ToS risk. Site reachable but I did not verify any public endpoint (gap). Citizen app feed: not verified, no official API found (gap).

### Inferences
- For a solo dev, Socrata incident datasets plus IPAWS/NWS alerts are the only legit key-free public-safety streams; audio scanners are paid/gated.

### Gaps
- PulsePoint and Citizen unofficial endpoints, per-dataset Socrata update frequency, Socrata exact throttle numbers.

## Sports

### Takeaway
MLB StatsAPI, NHL web API and ESPN hidden JSON are open and live-pollable but unofficial/undocumented in ToS terms; NBA CDN blocked plain curl. Commercial-grade feeds (OpenF1 live, football-data live scores, The Odds API volume, API-Football) are keyed and mostly paid for live use.

### Cited Findings
- MLB StatsAPI: OPEN. Probed `statsapi.mlb.com/api/v1/schedule` 200 and `.../api/v1.1/game/{pk}/feed/live` 200; responses carry an MLB copyright notice that restricts use (non-commercial/personal), so ToS caveat. Poll-based, no push.
- NHL web API: OPEN. `https://api-web.nhle.com/v1/score/now` 307 redirects to dated scoreboard, 200 JSON with game week. Unofficial, undocumented by NHL.
- ESPN hidden API: OPEN. `https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard` 200 JSON. Unofficial, no ToS grant, may change.
- NBA live JSON: `cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json` returned 403 to plain curl (header/UA gating); `stats.nba.com` did not connect. Treat as hard/unreliable; unverified from a browser.
- OpenF1 (Formula 1): free tier OPEN, historical only (all 18 endpoints, JSON/CSV, data since 2023), 3 req/s and 30 req/min; data counts as historical outside the window from 30 minutes before session start to 30 minutes after end. Real-time (REST live, MQTT and WebSocket) is paid-only: Sponsor tier EUR 9.90/month, 6 req/s, 60/min, up to 10 concurrent MQTT/WebSocket connections. Probed `api.openf1.org/v1/sessions?session_key=latest`: 200. — [OpenF1](https://openf1.org/)
- football-data.org (soccer): KEY-free tier: 12 competitions, 10 calls/min, scores delayed; live scores need paid (Free w/ Livescores EUR 12/mo, Standard EUR 49/mo for 30 competitions at 60 calls/min, up to Pro EUR 199). Probed `/v4/matches` with no token: 200 (free-tier access). — [pricing](https://www.football-data.org/pricing)
- API-Football / API-Sports: KEY (free tier exists but pricing page returned 403, limits not verified; commonly quoted 100 requests/day, unverified). Probed `v3.football.api-sports.io/status`: 403 without key.
- TheSportsDB: public test key `123` works. Probed `api.thesportsdb.com/api/v1/json/123/livescore.php?l=4328`: 200. v2 live endpoint without key: 400. Premium (paid) key needed for real live scores; free-key limits not retrieved (gap).
- The Odds API: KEY-freemium. Free 500 credits/month, all sports and most bookmakers; paid $30 (20K), $59 (100K), $119 (5M), $249 (15M) per month; in-play odds delivered by polling, update intervals on a separate page. Probed without key: 401. — [the-odds-api.com](https://the-odds-api.com/)
- OpenDota live: OPEN. `https://api.opendota.com/api/live` 200 JSON of live Dota 2 games (esports).
- Sleeper fantasy: OPEN. `https://api.sleeper.app/v1/state/nfl` 200 (state/players; not live play-by-play).
- Sportradar: paid, enterprise (not checked this session).

### Inferences
- Cheapest real push for sports: none open. OpenF1 live (EUR 9.90/mo) is the lowest-cost real MQTT/WebSocket sports feed found.

### Gaps
- API-Football current free-tier numbers; TheSportsDB free vs premium live-score limits; NBA CDN workaround; ESPN/NHL ToS text.

## IoT, demo streams, misc

### Takeaway
Wikimedia EventStreams (SSE) and public MQTT brokers are the best always-on open streams; Steam concurrent players is an open poll; TTN, PubNub, Riot require accounts/keys.

### Cited Findings
- Wikimedia EventStreams: OPEN SSE. `https://stream.wikimedia.org/v2/stream/recentchange` returned 200 `text/event-stream` and streamed ~936 KB in 15 s (high-volume). Bluesky Jetstream (`wss://jetstream2.us-east.bsky.network/subscribe`) returned 426 to plain HTTP, i.e. it expects a WebSocket upgrade (endpoint alive; OPEN no auth per prior knowledge, not verified here).
- HiveMQ public MQTT broker: OPEN. `broker.hivemq.com` TCP 1883, WebSocket 8000, TLS 8883, TLS WebSocket 8884; shared and public, not for private/production data; community reports port 8000 flaky, 8884 worked. — [HiveMQ](https://hivemq.com/public-mqtt-broker), [community](https://community.hivemq.com/t/connecting-to-broker-using-websocket-port-8000/2525)
- test.mosquitto.org: site reachable (200); ports/auth details not verified in this session (public anonymous MQTT 1883 plus authenticated variants per its site; unverified). Both brokers carry only test traffic from other users, not curated real data.
- The Things Network (LoRaWAN): KEY (free account). MQTT at `eu1.cloud.thethings.network:8883` with application ID as username and an application API key as password, so only your own devices unless others share keys. Community fair-use: 30 s uplink airtime and 10 downlinks per node per day (forum summary). Probed API root: 200 `{}`. — [TTN fair use](https://www.thethingsnetwork.org/forum/t/the-things-network-fair-use-policy/47689), [ThingsBoard TTS guide](https://thingsboard.io/docs/paas/user-guide/integrations/ttn/)
- ThingSpeak public channels: OPEN read of public channels. Probed `api.thingspeak.com/channels/9/feeds.json?results=1`: 200.
- Steam concurrent players: OPEN poll, no key. Probed `ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=730`: 200, 939,767 players (CS2). Note `ISteamApps/GetAppList/v2` now returns 404 (removed/moved, flag as changed).
- Riot Games API: KEY-free but gated. Dev key expires every 24 h, 20 req/s and 100 req/2 min; production key needs app registration/approved prototype (documented 500/10 s and 30,000/10 min per region); dev key may not power a public product. — [Riot portal](https://developer.riotgames.com/rate-limiting.html)
- PubNub: KEY-freemium. Free plan up to 200 MAU or 1M transactions/month (whichever first), 10K events/month. Probed generic host 404 (no public demo stream confirmed; PubNub's old public sensor "Sandbox" stream not verified, gap). — [PubNub docs](https://www.pubnub.com/docs/pricing/quotas)
- Ably: no public demo stream verified (gap).
- USGS earthquakes GeoJSON: OPEN. `earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson` 200, updated every minute (cadence per prior knowledge). OpenSky `api.../states/all`: 200 OPEN anonymous (heavily throttled; limits not verified). (Likely covered by other researchers.)
- AWS Open Data on SNS: registry lists SNS topics for new-object events, usable via Lambda/SQS only for some (e.g. GOES-19 topic allows only Lambda and SQS). Examples: NOAA GOES (`NewGOES16Object`, `NewGOES18Object`, `NewGOES19Object`), JPSS (`NewJPSSObject`, `NewNOAA20Object`, `NewSNPPObject`, us-east-1), Sentinel-1 (`arn:aws:sns:eu-central-1:214830741341:SentinelS1L1C`). Needs an AWS account (S3 reads are free/anonymous but subscribing to SNS needs your AWS resources). Exact ARN-to-bucket mapping: check live registry. — [registry GOES](https://registry.opendata.aws/noaa-goes/), [JPSS](https://registry.opendata.aws/noaa-jpss/)
- BigQuery near-real-time public datasets: not researched/verified in this session (gap).

### Inferences
- For demo/test pipelines: Wikimedia SSE is the best zero-signup high-throughput stream; HiveMQ public broker is the simplest MQTT sandbox.

### Gaps
- test.mosquitto.org port/auth table, PubNub/Ably public demo channels, BigQuery streaming datasets, Bluesky Jetstream terms.

## Source count
Roughly 50 distinct sources/feeds covered; about 30 probed live on 2026-11-30.
