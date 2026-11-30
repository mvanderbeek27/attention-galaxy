# Live / real-time transport and mobility data feeds for a solo developer (as of 2026-11-30)

Legend: OPEN = no account/key. KEY-free / KEY-freemium / KEY-paid = key needed. Items marked [UNVERIFIED] come from secondary sources or memory, not an official page I fetched.

## Aircraft (ADS-B / flight status)

### Takeaway
Best no-signup aircraft feeds are the community ADS-B aggregators (airplanes.live, adsb.fi, adsb.lol), all non-commercial and ~1 req/s. OpenSky is the research-grade option and is now OAuth2-only for authenticated use. ADS-B Exchange, FlightAware, FR24 and AviationStack are keyed and mostly paid.

### Cited Findings
- OpenSky REST: username/password Basic auth is no longer accepted; only OAuth2 client-credentials (token lasts 30 min). Anonymous users get 400 credits/day, standard users 4,000/day, active feeders (>=30% uptime) 8,000/day, licensed users 14,400/hour. `/states/all` costs 1-4 credits by bounding-box size. Anonymous gets only latest data at 10 s resolution; authenticated can go 1 h back at 5 s. Class: OPEN (anonymous, very limited) / KEY-free (OAuth client). Global coverage; routes, ADS-C and MLAT are not in the REST API. — [OpenSky REST docs](https://openskynetwork.github.io/opensky-api/rest.html)
- adsb.fi open data: base `https://opendata.adsb.fi/api/`, ADSBexchange-v2-compatible endpoints (`/v2/hex`, `/v2/callsign`, `/v2/mil`, `/v3/lat/{lat}/lon/{lon}/dist/{nm}` up to 250 NM). Public limit 1 req/s; `/v2/snapshot` (all aircraft, refreshed twice a minute) only for IPs that host a feeder (1 req/30 s). "Personal, non-commercial use only"; must credit adsb.fi. Class: OPEN. Global (volunteer receivers). — [adsb.fi opendata](https://github.com/adsbfi/opendata)
- airplanes.live REST API: 1 request/second, no SLA, non-commercial; no feeder required "currently" but may change. Class: OPEN. — [airplanes.live API guide (via search result)](https://airplanes.live/api-guide)
- A third-party comparison claims airplanes.live contributor tier 8,640 req/day vs 500/day free, and that "ADSB One" API was archived Apr 2026 after merging into airplanes.live; not confirmed by airplanes.live. [UNVERIFIED] — [flyitalyadsb comparison](https://flyitalyadsb.com/en/dati/confronto/)
- adsb.lol: page https://api.adsb.lol exists (community, ADSBx-v2-style, open); my fetch returned only the title, so limits/terms are not verified. Class: OPEN [UNVERIFIED details].
- ADS-B Exchange: no free self-serve API; a RapidAPI community listing reportedly ~$10 for 10,000 req/month, explicitly non-commercial; commercial/enterprise by quote. Aggregator pricing is unconfirmed. Class: KEY-paid. — [ADSBx developer hub](https://www.adsbexchange.com/api-lite/); [apispine pricing (secondary)](https://apispine.com/ads-b-exchange/pricing)
- FlightAware AeroAPI: Personal tier has no minimum (third-party says ~$5/month free usage, $10 for feeders, 10 result-sets/min; unconfirmed), personal/academic use only (license dated Jul 2026); Standard $100/mo, Premium $1,000/mo; per-query pricing from ~$0.002. Class: KEY-freemium/paid, REST (AeroAPI also has push alerts). — [FlightAware AeroAPI](https://flightaware.com/commercial/aeroapi/); [Personal license Jul 2026](https://www.flightaware.com/commercial/aeroapi/AeroAPI_Personal_License_Jul2026_v2.pdf); [Geekflare roundup (secondary)](https://geekflare.com/dev/flight-data-api/)
- AviationStack: free plan 100 requests/month, non-commercial, (official page lists HTTPS, third parties say free is HTTP only: conflict); paid from $49.99/mo for 10,000 req/mo. Schedules/status, not true live ADS-B tracking. Class: KEY-freemium. — [aviationstack pricing](https://aviationstack.com/product)
- Flightradar24 API: paid; I found no verified price. Class: KEY-paid. — [FR24 B2B blog](https://www.flightradar24.com/blog/b2b/how-to-get-started-with-the-flightradar24-api/)

### Inferences
- For a solo developer, airplanes.live/adsb.fi polled at <=1 Hz per query region is the practical "live" source; OpenSky is better for reproducible research but credits (400/day anonymous) are tight.

### Gaps
- adsb.lol limits/ToS, FR24 API pricing, airplanes.live official contributor tier numbers not verified. None of the volunteer APIs offers websocket/SSE; all are polling.

## Ships (AIS)

### Takeaway
Free streaming AIS: AISStream.io (websocket, free key), Digitraffic marine (open MQTT-over-WebSocket, Finland/Baltic), Kystverket raw TCP (open, Norway). Commercial coverage (MarineTraffic, VesselFinder) is paid credits; Global Fishing Watch is free key but non-commercial.

### Cited Findings
- AISStream.io: `wss://stream.aisstream.io/v0/stream`; API key sent inside the subscription JSON (must be sent within 3 s of connect); bounding boxes required; optional MMSI filter (max 200) and message-type filter; 3 connections per account and per IP; no SLA, no durable replay; browsers cannot connect directly (use a server); uncompressed connections face per-user bandwidth limits from Sept 2026 (enable permessage-deflate). Class: KEY-free (account via GitHub login [UNVERIFIED]); global (volunteer receivers, terrestrial-biased). — [AISStream docs](https://aisstream.io/documentation)
- Digitraffic marine: MQTT over WSS `wss://meri.digitraffic.fi:443/mqtt`, topics `vessels-v2/<mmsi>/locations`, `/metadata`, `vessels-v2/status`, wildcard `vessels-v2/#`; no auth, identify via MQTT client name. Class: OPEN; Finland/Baltic. — [Digitraffic marine](https://www.digitraffic.fi/en/marine-traffic/)
- Digitraffic generally: since 2024-12-03 requests without a `Digitraffic-User` header are throttled (429); put app name in the header. — [Digitraffic throttling notice](https://www.digitraffic.fi/en/news/2024/12/03/api-throttles-turned-on-en.html); [instructions](https://www.digitraffic.fi/en/support/instructions)
- Kystverket (Norway): raw AIS TCP stream at 153.44.253.27 port 5631, IEC 62320-1 NMEA, NLOD license, no registration; coverage ~40-60 NM off Norway (secondary claim). Class: OPEN. Not confirmed current in 2026 beyond the access page. — [Kystverket access to AIS data](https://kystverket.no/en/navigation-and-monitoring/ais/access-to-ais-data)
- BarentsWatch AIS API (Norway): free registration + OAuth2 client credentials; live data from Kystverket and Equinor stations; max 14 days history. Class: KEY-free. — [BarentsWatch live AIS API](https://developer.barentswatch.no/docs/AIS/live-ais-api)
- Danish Maritime Authority: historical AIS dumps (daily CSV, ~3 TB) free to download; live feed requires application and fee (old figure DKK 1,800-5,600/yr, dated); shore-based system now under Danish Emergency Management Agency. Class: OPEN (historical) / KEY-paid (live). — [DMA AIS data](https://www.dma.dk/safety-at-sea/navigational-information/ais-data); [conditions](https://dma.dk/safety-at-sea/navigational-information/download-data/conditions-for-the-use-of-data)
- Global Fishing Watch API: personal Bearer token, issued instantly, non-expiring; non-commercial only (CC BY-NC 4.0); daily/monthly rate limits exist (numbers not retrieved); endpoints `/v3/events`, `/v3/4wings/report`. Class: KEY-free (non-commercial); events/aggregates, not a raw position stream. — [GFW license & limits](https://globalfishingwatch.org/our-apis/documentation/docs/license-rate-limits); [FAQ](https://globalfishingwatch.org/faqs/can-i-use-global-fishing-watch-apis-for-commercial-purposes/)
- VesselFinder Vessel Positions API: credit packs excl. VAT: 5,000 = EUR175; 10,000 = EUR330; 20,000 = EUR625; 50,000 = EUR1,470; valid 12 months; ~2 credits per master-data record. MarineTraffic (Kpler) API: credit-based, pricing by sales. Class: KEY-paid. — [VesselFinder pricing via apis.io](https://apis.io/plans/vesselfinder/vesselfinder-plans-pricing/); [VesselFinder API](https://api.vesselfinder.com/)

### Inferences
- AISStream + Digitraffic + Kystverket gives free live streams for global-ish/Nordic coverage; satellite AIS is paid-only.

### Gaps
- GFW numeric limits; current Danish live-feed prices; AISStream signup mechanism and whether a paid tier exists (docs page doesn't say).

## Public transit (GTFS-Realtime and similar)

### Takeaway
GTFS-RT = protobuf over plain HTTP polling (TripUpdates, VehiclePositions, Alerts), typically refreshed every 10-30 s; no push. Open feeds exist (Entur, Digitraffic rail, likely MTA subway), but most US/Aus/Swiss feeds need a free key. Catalogs: Mobility Database (refresh-token API) and Transitland (freemium).

### Cited Findings
- Entur (Norway): GTFS-RT at `https://api.entur.io/realtime/v1/gtfs-rt/{trip-updates,vehicle-positions,alerts}`, also SIRI XML/SIRI Lite; no key, but must send an `ET-Client-Name: company-app` header or be rate-limited/blocked; NLOD. Class: OPEN. — [Entur real-time docs](https://developer.entur.no/open-data/realtime)
- Digitraffic rail (Finland): GTFS-RT `gtfs-rt-locations` and `gtfs-rt-updates` (10 s refresh), SIRI ET/VM/SX, GraphQL, REST; CC BY 4.0; use `Digitraffic-User` header. Class: OPEN. — [Digitraffic rail](https://www.digitraffic.fi/en/railway-traffic/). MQTT for rail/road exists (road MQTT topics e.g. traffic-message-v2/datex2/...); MQTT rate limits not found. — [Digitraffic traffic-message MQTT](https://www.digitraffic.fi/en/news/2023/03/28/traffic-message-mqtt-en.html)
- Digitransit (Finland): since 2023-04-03 registration/API key (`digitransit-subscription-key`) required for routing API; Digitransit-hosted GTFS-RT is deprecated; HSL has its own GTFS-RT API; Waltti open data covers other Finnish cities. No fees. Class: KEY-free (routing). Whether HSL GTFS-RT needs a key not confirmed. — [Digitransit APIs](https://digitransit.fi/en/developers/apis)
- MTA NYC: subway/LIRR/Metro-North GTFS-RT; third-party libraries (nyct-gtfs v2.0.0) say keys no longer required, but MTA's own pages don't state it (I could not confirm officially); bus (Bus Time/SIRI/GTFS-RT) still requires a key. Class: subway OPEN [UNVERIFIED], bus KEY-free. — [PyPI nyct-gtfs](https://pypi.org/project/nyct-gtfs/); [MTA developers](https://www.mta.info/developers); [MTA Bus Time GTFS-RT](https://bustime.mta.info/wiki/Developers/GTFSRt)
- TfL Unified API (London): register for app_key (app_id no longer needed); anonymous ~50 req/min; registered default 500 req/min (secondary evidence). Class: OPEN-limited / KEY-free. — [TfL API portal](https://api-portal.tfl.gov.uk/); [TfL tech forum](https://techforum.tfl.gov.uk/t/what-is-the-rate-limit-or-quota-for-the-api/22); [Jentic OpenAPI](https://jentic.com/apis/api.digital.tfl.gov.uk/tfl.md)
- WMATA (Washington DC): free key, default tier 10 calls/s, 50,000/day (R package docs; not verified on WMATA site). Class: KEY-free. — [metro R pkg](https://rdrr.io/cran/metro/man/wmata_key.html); [WMATA terms](https://developer.wmata.com/license)
- Chicago CTA: Bus Tracker key default 100,000 transactions/day (raised from 50,000 in Apr 2024); Train Tracker default 50,000/day; one key per account, application required. Class: KEY-free. — [CTA Bus Tracker guide](https://www.transitchicago.com/assets/1/6/cta_Bus_Tracker_API_Developer_Guide_and_Documentation_2025-04-21.pdf); [CTA Train Tracker](https://www.transitchicago.com/developers/traintracker/)
- BART: Legacy API has a shared public key (no registration; own key optional); BART points to GTFS/GTFS-RT as the supported standard; no published limit found. Class: OPEN (public key). — [BART legacy API](https://www.bart.gov/schedules/developers/api)
- 511.org (SF Bay Area): free key, default 60 requests/hour per key (raise on request); regional GTFS-RT with agency=RG; also 511 traffic/WZDx. Class: KEY-free, very tight. — [511.org open data](https://511.org/open-data/transit); [rate-limit thread](https://groups.google.com/g/511sfbaydeveloperresources/c/Jb9Feh6Bedg)
- Transport for NSW (Australia): free key via Open Data Hub, default Bronze plan 60,000 calls/day, 5 req/s; throttle returns 403. Class: KEY-free. — [TfNSW API basics](https://opendata.transport.nsw.gov.au/developers/api-basics)
- opentransportdata.swiss (Switzerland): GTFS-RT needs an API key (free registration); numeric limits not found. Class: KEY-free. — [opendata.swiss GTFS-RT alerts](https://ckan.opendata.swiss/perma/gtfs-sa@oevch)
- Deutsche Bahn Timetables API: free via DB API Marketplace (DB-Client-Id + DB-Api-Key headers), reported 60 req/min free plan (secondary). Class: KEY-free. — [db-timetable PyPI](https://pypi.org/project/db-timetable-api)
- Transitland (Interline): REST API with free developer tier (older page: 10,000 REST queries/month; current billing page describes monthly quotas and Pay-As-You-Go; exact free number unverified). Class: KEY-freemium. — [Transitland plans](https://www.transit.land/plans-pricing/); [billing docs](https://www.transit.land/documentation/plans-and-billing)
- Mobility Database: API uses a refresh token exchanged at `/v1/tokens` for an access token; free account; legacy CSV catalog discontinued after 2025-07-30. Class: KEY-free (catalog only, not realtime data). — [mobility-database-catalogs](https://github.com/MobilityData/mobility-database-catalogs); [mobility-feed-api](https://awesome.ecosyste.ms/projects/github.com%2Fmobilitydata%2Fmobility-feed-api)

### Inferences
- Poll interval of 15-30 s per GTFS-RT feed is fine; the Mobility Database/Transitland are the way to discover feed URLs, but each agency's keys still need to be obtained individually.

### Gaps
- SNCF (France; typically via transport.data.gouv.fr, likely open) and Australian feeds beyond NSW not verified. MTA subway no-key status unconfirmed from MTA. Swiss limits unknown.

## Road traffic and cameras

### Takeaway
Commercial traffic APIs (TomTom, HERE, Google) are keyed with limited free allowances; Waze is partner-only. Open government road data is best in Finland (Digitraffic) and via US state 511 systems.

### Cited Findings
- TomTom Traffic APIs: free tier needs key, no credit card; official page shows 2.5K monthly free for Traffic Flow & Incidents Vector Tiles; third parties say 2,500 non-tile requests/day and 50,000 tile requests/day (conflict); pricing changed from 2026-06-01. Class: KEY-freemium. — [TomTom pricing](https://developer.tomtom.com/pricing); [price announcement](https://docs.tomtom.com/pricing/price-announcement); [Front Desk Review (secondary)](https://frontdeskreview.com/software/maps-api/tomtom/)
- Waze for Cities: free for public agencies/road operators only (application reviewed); GeoRSS XML/JSON feed updated every 2 min; BigQuery 1 TB/month free. Not available to individuals. Class: KEY (partner approval). — [Waze for Cities](https://www.waze.com/wazeforcities/); [Google support](https://support.google.com/waze/partners/answer/10618047)
- Digitraffic road (Finland): MQTT/REST for TMS road weather, traffic messages (DATEX II), cameras; open, CC BY 4.0 [license inferred from Digitraffic family], `Digitraffic-User` header. Class: OPEN. — [Digitraffic road MQTT news](https://www.digitraffic.fi/en/news/2023/03/28/traffic-message-mqtt-en.html)
- 511 state systems: 511.org (above) offers traffic/WZDx; other states mostly need free keys. — [511.org traffic](https://511.org/open-data/traffic)

### Gaps
- HERE and Google Routes/Traffic free-tier limits, UK National Highways API (my search did not return it), and per-state DOT list not researched. Camera feeds: no verified list.

## Micromobility (GBFS)

### Takeaway
GBFS is a JSON-over-HTTP standard (station_status, free_bike_status, vehicle_status) mostly open with no key. Index: systems.csv in the MobilityData GBFS repo; no compliance validation for inclusion.

### Cited Findings
- systems.csv is the primary catalog of GBFS feeds and Mobility Database syncs from it. — [GBFS FAQ](https://gbfs.org/documentation/faq/); [MobilityData GBFS spec](https://github.com/MobilityData/gbfs/blob/v2.3/gbfs.md)
- nextbike publishes GBFS. — [nextbike/gbfs](https://github.com/nextbike/gbfs)

### Gaps
- No verified list of keyless vs keyed systems or specific feed URLs (e.g. Citi Bike, Lime, Dott); typical `ttl` field of ~10-60 s is from memory [UNVERIFIED].

## Trains (rail operations)

### Takeaway
UK Network Rail data is shifting from legacy STOMP to Kafka on the Rail Data Marketplace (RDM). Registration is free but plans have been in flux.

### Cited Findings
- Darwin Push Port: community reports (June 2025 onward) that Open Data users migrate to RDM in early 2026; one user in Jan 2026 understood STOMP must stop by March (unconfirmed official date); RDM serves Kafka/JSON; legacy direct feeds still reported working in March 2026; STOMP login issues reported April 2026 on port 61628. Class: KEY-free (registration). — [openraildata-talk migration thread](https://groups.google.com/g/openraildata-talk/c/_vF-G5ORvJ4); [STOMP deadline thread](https://groups.google.com/g/openraildata-talk/c/RkDWTMgMlxA); [April 2026 thread](https://groups.google.com/g/openraildata-talk/c/imGLAN_NtUo)
- Registration sites: https://datafeeds.networkrail.co.uk/ntrod/ and https://opendata.nationalrail.co.uk (as reported). — [Network Rail open data](https://www.networkrail.co.uk/who-we-are/transparency-and-ethics/transparency/open-data-feeds/)
- Digitraffic rail (Finland) open: see Public transit section.

### Gaps
- Official Network Rail/RDM statement on STOMP end-of-life not found; Amtrak unofficial feeds not researched.

## Space (satellites, ISS, launches)

### Takeaway
CelesTrak is open but now strictly rate-enforced; Space-Track needs a free account with firm limits; ISS and launch feeds are open with low limits.

### Cited Findings
- CelesTrak GP: `https://celestrak.org/NORAD/elements/gp.php?GROUP=...&FORMAT=...` (TLE, 3LE, OMM XML/KVN/JSON/CSV; CSV default since 2026-05-09); data updated every 2 h; since 2026-03-26 one download per update per user enforced (HTTP 403 on repeat); 50 errors in 2 h can trigger firewall block; use `.org`. Class: OPEN. — [CelesTrak GP docs](https://celestrak.org/NORAD/documentation/gp-data-formats.php)
- Space-Track: free account required (renewed periodically); <30 req/min and <300 req/hour; GP 1/hour; SATCAT 1/day; TIP 1/hour. Class: KEY-free (login/cookie). — [Space-Track docs](https://www.space-track.org/documentation)
- wheretheiss.at: `https://api.wheretheiss.at/v1/satellites/25544`, no auth, ~1 req/s; TLE endpoint; no license stated. Class: OPEN. — [WTIA API](https://wheretheiss.at/w/developer)
- Open Notify: `http://api.open-notify.org/iss-now.json`, no key, HTTP only; pass-prediction endpoint retired; last evidence April 2026 from directories. Class: OPEN. — [Open Notify directory](https://public-api.org/api/1070/open-notify)
- Launch Library 2 (TheSpaceDevs): free 15 calls/hour per IP; higher limits via Patreon-linked API key. Class: OPEN (low limit) / KEY-paid (Patreon). — [LL2 FAQ via search](https://thespacedevs.com/llapi); [FAQ mirror](https://github-users.yhajoa.workers.dev/TheSpaceDevs/Tutorials/blob/main/faqs/faq_LL2.md)

### Gaps
- LL2 current key tier prices not fetched; ISS "streaming" is polling only.

## Summary table (sources count: 38)

| Source | Domain | Class | Protocol | Notes |
|---|---|---|---|---|
| OpenSky | Air, global | OPEN/KEY-free | REST | 400 credits/day anon; OAuth2 |
| adsb.fi | Air | OPEN | REST | 1 req/s, non-commercial |
| airplanes.live | Air | OPEN | REST | 1 req/s, non-commercial |
| adsb.lol | Air | OPEN | REST | details unverified |
| ADS-B Exchange | Air | KEY-paid | REST | RapidAPI ~$10 (unverified) |
| FlightAware AeroAPI | Air | KEY-freemium | REST/push | Personal tier |
| AviationStack | Air | KEY-freemium | REST | 100 req/mo |
| FR24 API | Air | KEY-paid | REST | price unverified |
| AISStream | Ships | KEY-free | WebSocket | 3 conns |
| Digitraffic marine | Ships FI | OPEN | MQTT/WSS | header advised |
| Kystverket | Ships NO | OPEN | TCP NMEA | NLOD |
| BarentsWatch | Ships NO | KEY-free | REST | 14 d history |
| DMA | Ships DK | OPEN hist / paid live | CSV | |
| Global Fishing Watch | Ships | KEY-free NC | REST | non-commercial |
| VesselFinder / MarineTraffic | Ships | KEY-paid | REST | credits |
| Entur | Transit NO | OPEN | GTFS-RT/SIRI | header required |
| Digitraffic rail/road | FI | OPEN | GTFS-RT/MQTT/REST | |
| Digitransit/HSL | FI | KEY-free | GraphQL | |
| MTA | NYC | OPEN? / KEY | GTFS-RT | |
| TfL | London | KEY-free | REST | 500/min |
| WMATA | DC | KEY-free | REST | 50k/day |
| CTA | Chicago | KEY-free | REST | 100k/day bus |
| BART | SF | OPEN | REST | public key |
| 511.org | SF Bay | KEY-free | GTFS-RT | 60/hr |
| TfNSW | Aus | KEY-free | GTFS-RT | 60k/day |
| opentransportdata.swiss | CH | KEY-free | GTFS-RT | |
| DB Timetables | DE | KEY-free | REST | |
| Transitland | Global catalog | KEY-freemium | REST | |
| Mobility Database | Catalog | KEY-free | REST | |
| GBFS | Micromobility | mostly OPEN | JSON | |
| TomTom | Road | KEY-freemium | REST | |
| Waze for Cities | Road | partner | GeoRSS | agencies only |
| Network Rail / Darwin | UK rail | KEY-free | STOMP/Kafka | migrating to RDM |
| CelesTrak | Space | OPEN | HTTP | 1 per 2 h |
| Space-Track | Space | KEY-free | REST | 30/min |
| wheretheiss.at | ISS | OPEN | REST | 1/s |
| Open Notify | ISS | OPEN | REST | HTTP only |
| Launch Library 2 | Launches | OPEN/KEY | REST | 15/hr |
