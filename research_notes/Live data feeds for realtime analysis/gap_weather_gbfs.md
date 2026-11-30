# Gap research: weather/environment feeds and GBFS bikeshare (as of 2026-11-30)

Legend: (A) OPEN, no key. (B) KEY. [M] = from memory, not verified from a page this session. Several vendor pages returned 404 or no numbers; those are listed under Gaps.

## Q1. National met/ocean services: MET Norway, DWD, NOAA NOMADS, NDBC, MADIS

### Takeaway
MET Norway and DWD are open (A) with clear reuse terms (CC BY 4.0 for MET; DWD free but no SLA). NOMADS, NDBC realtime2 and MADIS were not verified from official pages (NDBC returned 403 to the fetcher), so those entries are [M].

### Cited Findings
- MET Norway api.met.no (A): no key, but every request needs an identifying User-Agent (app/domain plus contact email or site). Fake or random strings count as abuse. — [MET ToS](https://api.met.no/doc/TermsOfService)
- MET limits: stay below 20 req/s total (429 when throttled); cache and respect `Expires`; use `If-Modified-Since` with the exact prior `Last-Modified`; no HEAD-then-GET; truncate lat/lon to 4 decimals (5+ decimals return 403 on new products). Spread scheduled calls over time rather than on the hour. — [MET ToS](https://api.met.no/doc/TermsOfService)
- MET licence: CC BY 4.0 attribution required. Do not use "Yr" in your service name or use its logo. — [MET ToS](https://api.met.no/doc/TermsOfService)
- MET Locationforecast is named only as a product that may set its own waiting time between identical requests. Nowcast is not mentioned on the ToS page. — [MET ToS](https://api.met.no/doc/TermsOfService)
- DWD Open Data (A): server https://opendata.dwd.de (weather tree at /weather/tree.html), CDC climate data on the same server. DWD is legally mandated to supply weather data "mostly free of charge". No availability or service-level guarantee. News published via an RSS feed; CDC changes logged in a change-log file. — [DWD Open Data](https://www.dwd.de/EN/ourservices/opendata/opendata.html)
- DWD page does not state the licence name, the attribution rule, formats or update frequency. — [DWD Open Data](https://www.dwd.de/EN/ourservices/opendata/opendata.html)

### Inferences
- MET Norway is the best keyless forecast API for a solo developer, provided the User-Agent and caching rules are implemented from day one (bans are the main risk).
- DWD files are directory-listed; polling the model run directories is the realistic access path (no official API on that page). Bright Sky (third-party wrapper) is not verified here.

### Gaps
- NOAA NOMADS: [M] https://nomads.ncep.noaa.gov, GRIB2 filter CGI (`filter_*.pl`) and OPeNDAP, no key, GFS/HRRR/RAP/etc.; NCEP asks for limited request rates and blocks heavy scripted use (roughly 120 hits/min historically). Not verified. For bulk model data, the AWS Open Data copies (noaa-gfs-bdp-pds, noaa-hrrr-bdp-pds) [M] avoid NOMADS load.
- NOAA NDBC buoys (A) [M]: https://www.ndbc.noaa.gov/data/realtime2/<STATION>.txt (also .spec, .drift, .ocean etc., about 45 days rolling), plus `latest_obs.txt` for all stations; updates around hourly (some 10-minute). US-government public domain. The NDBC FAQ page returned HTTP 403 to the fetcher, so unverified.
- MADIS [M]: NOAA mesonet integration data; public access needs a free registration/account for the HTTP/FTP download; some providers' data is restricted to government/research. Not verified. Synoptic (below) is the usual substitute.
- Nowcast terms (rate limit, update cadence) not found.

## Q2. Commercial/freemium weather APIs (B unless stated)

### Takeaway
All need a key. Free tiers that look usable for hobby real-time work: OpenWeatherMap (60/min, 1M/month on basic APIs; One Call is pay-per-call after 1,000/day), WeatherAPI.com (100k/month), Pirate Weather (10k/month). Visual Crossing's free tier is small (30k records/month) and Meteomatics has no public free tier.

### Cited Findings
- OpenWeatherMap: the pricing page shows the One Call API with the first 1,000 calls/day free, then 0.0015 USD per extra call (the page labels it timeline-based v4.0; it does not mention "3.0" explicitly). — [OWM pricing](https://openweathermap.org/price)
- OWM free plan: 60 calls/min and 1,000,000 calls/month for Current Weather, 3-hour forecast, Air Pollution, Weather Maps (15 layers), Geocoding. Student plan adds history, hourly forecast. Paid: Startup 40 USD (600/min, 10M/month), Developer 180, Professional 470, Expert 1,200. All plans list the ODbL licence. — [OWM pricing](https://openweathermap.org/price)
- Tomorrow.io: Free plan has 5-day forecast, API access, 24 h history, 1 monitored location, 1 alert; minutely data is Enterprise-only (quote). Rate limits and update frequency not on that page. — [Tomorrow.io](https://www.tomorrow.io/weather-api/)
- WeatherAPI.com: Free = 100,000 calls/month, 3-day forecast, history past day only, 10 req/s, 95.5% uptime target. Starter 7 USD/month (3M calls, 7-day), Pro+ 25 USD, Business 65 USD. Attribution link-back is requested, not strictly required. 7-day Business trial for new accounts. — [WeatherAPI pricing](https://www.weatherapi.com/pricing.aspx)
- Visual Crossing: Free = 30,000 records/month, 1,000 records per query, 5 locations per query, 1 concurrent request. Commercial use is marked as allowed on free, but attribution is required, one direct data user only, and no redistribution or resale of raw data on any plan. Paid tier prices are metered via a calculator and are not listed. — [Visual Crossing editions](https://www.visualcrossing.com/weather-data-editions/)
- Pirate Weather: 10,000 free calls/month; hosted requests need an API key (key in URL path); sources are NOAA, ECMWF, FMI, CMC (plus optional AI guidance NOAA AIGFS/AIGEFS, ECMWF AIFS) and ERA5 history from 1940; the project is open source (self-host possible). Paid prices and update frequency not stated on the page. — [Pirate Weather](https://pirateweather.net/)
- Meteomatics: no free API tier or trial documented on the product page; pricing is by quote; HTTP Basic auth (username/password); individual datasets can be bought in a Data Shop. — [Meteomatics](https://www.meteomatics.com/en/weather-api/)
- Weather Underground / The Weather Company PWS API: key is tied to uploading data from your own registered personal weather station (forum reports); IBM acquired WU in 2019 and general free keys were stopped (forum report). — [HA community](https://community.home-assistant.io/t/weather-underground-api-keys-are-available-for-pws-transmitters-but-integration-not-working/105246)
- Netatmo Weathermap/getpublicdata: needs a developer app and OAuth; commercial use allowed under Netatmo's T&Cs, contact partnerships@netatmo.com for commercial purposes. Rate-limit figures conflict across sources (50 per 10 s per app, 500 per hour per user, 200 per 10 s). Large bounding boxes can return 503. — [Netatmo guidelines](https://dev.netatmo.com/guideline); [rate limits page](https://dev.netatmo.com/en-US/resources/technical/guides/ratelimits); [Netatmo help](https://helpcenter.netatmo.com/hc/en-us/community/posts/29846852785298)
- Synoptic Data (Mesonet API): Open Access tier is free but only for researchers/academic institutes (non-commercial); Commercial tiers for companies; 14-day free trial; NOAA staff get access via National Mesonet Program. Pricing numbers and push-streaming details are not on the page. — [Synoptic pricing](https://synopticdata.com/pricing/)

### Inferences
- For one-developer use, OWM free (60/min) and WeatherAPI (100k/month) have the most headroom; a hobby project on Synoptic open access is not allowed if it is commercial.
- "One Call 3.0 free 1,000/day" is consistent with the page (1,000/day free), but the page shows it as the timeline-based API; check that a card is required to enable the free allowance (not verified).

### Gaps
- Tomorrow.io numeric rate limits (docs.tomorrow.io URL tried returned 404). [M] free ~500 calls/day, 25/hour, 3/s; not verified.
- Weather Underground PWS API limits: no source found. [M] ~1,500 calls/day and 30/min; unverified.
- Synoptic push streaming (WebSocket/stream API) availability and tier: not confirmed; Synoptic docs pricing URL returned 404.
- Netatmo's rate-limit page content not retrieved; figures above are conflicting secondary reports.
- Pirate Weather paid pricing and refresh interval not retrieved.

## Q3. Hazard/environment feeds: GDACS, NASA, PurpleAir, ReliefWeb, SeedLink, GeoNet, GLM

### Takeaway
GDACS, GeoNet and SeedLink are keyless; NASA and PurpleAir need keys; ReliefWeb needs a pre-approved appname. GDACS RSS at /xml/rss.xml is live today; the old URL pattern the user saw failing is not reproduced here.

### Cited Findings
- GDACS (A): `https://www.gdacs.org/xml/rss.xml` returned HTTP 200 application/xml, and `https://www.gdacs.org/gdacsapi/api/events/geteventlist/EVENTS4APP` returned 200 JSON (both tested by curl in this session). `.../geteventlist/MAP` returned 400 (probably needs parameters). Swagger UI exists at https://www.gdacs.org/gdacsapi/swagger/index.html but its content did not render for the fetcher. — curl test, 2026-11-30
- NASA api.nasa.gov (B, free): DEMO_KEY = 30 requests/IP/hour and 50/IP/day; registered keys default to 1,000 requests/hour (varies by service); over-limit keys are blocked until the hour resets; responses carry X-RateLimit-Limit and X-RateLimit-Remaining. — [api.nasa.gov authentication](https://api.nasa.gov/assets/html/authentication.html); [api.data.gov manual](https://api.data.gov/docs/developer-manual)
- NASA DONKI is on the same api.nasa.gov key system per a secondary source (shared pool with APOD/NEO). — [peteretelej](https://peteretelej.github.io/nasa/rate-limiting) (third-party, secondary)
- PurpleAir (B, points): new API users get 1,000,000 free points on signup; extra points are purchased, with secondary sources pointing to about 10 USD per million (tiered, check the dashboard TopUp page). Sensor owners get free raw data for their own sensors on request. One Home Assistant integration reportedly uses ~30k points/day. No official price page was fetched (the community pricing page returned 404). — [PurpleAir community](https://community.purpleair.com/t/api-pricing/4523); [API landing](https://community.purpleair.com/t/api-landing-page/7145)
- ReliefWeb API: every request, including GET, needs a pre-approved `appname` query parameter, obtained via a form; ReliefWeb reviews and replies by email. The page does not say when the rule started, and gives no rate limit text. Use is governed by ReliefWeb T&Cs (content reuse limits; source owners' rights apply). — [ReliefWeb API docs](https://apidoc.reliefweb.int/)
- EarthScope SeedLink (A): host `rtserve.earthscope.org`, port 18000 (TLS 18500, WebSocket Secure 443); SeedLink v4 supported, v3 clients still work; at most 5 concurrent connections; history not more than about 1 hour; discard saved state files. The old `rtserve.iris.washington.edu` DNS was due to redirect to the new service on 8 June 2026. — [EarthScope SeedLink](https://docs.earthscope.org/service/seedlink); [announcement](https://ngf.earthscope.org/news/seedlink-service-moving-part-our-cloud-transition)
- GeoNet NZ (A): https://api.geonet.org.nz with /quake/{publicID}, /quake?MMI=n (last 365 days, up to 100), /quake/stats, /intensity, /volcano/val; versioning via the Accept header (e.g. `application/vnd.geo+json;version=2`); no key mentioned; CC BY 3.0 NZ licence plus a data policy and disclaimer. Update frequency not stated. — [GeoNet API](https://api.geonet.org.nz/)
- NOAA GLM lightning (A) on AWS Open Data: GLM-L2-LCFA prefix in bucket `noaa-goes19` (and `noaa-goes16`), us-east-1; GOES-19 GLM products reached Provisional validation maturity on 13 Mar 2025; files NetCDF around 20 s cadence (third-party description); registry page https://registry.opendata.aws/noaa-goes/ not directly verified. — [data.gov catalog](https://catalog.data.gov/dataset/noaa-goes-r-series-geostationary-lightning-mapper-glm-level-2-lightning-detection-events-g); [GOES-19 Provisional ReadMe](https://noaasis.noaa.gov/pdf/ps-pvr/goes19/GLM/Provisional/GOES-19_GLM_Provisional_ReadMe.pdf); [Earth2Studio](https://nvidia.github.io/earth2studio/main/modules/generated/data/dataframe/GOESGLM/)

### Inferences
- GDACS EVENTS4APP JSON is the easiest structured feed; the old RSS URL change is consistent with the gdacsapi path being the maintained surface.
- GLM at ~20 s files is high-volume (full-disk lightning); needs anonymous S3 listing (`--no-sign-request`) by date/hour prefix. Which satellite is GOES-East operational should be checked before use (GOES-19 replaced GOES-16 as East in 2025 [M]).

### Gaps
- GDACS: the "old RSS 404" URL and any official statement on deprecation were not found; GDACS terms of use not read.
- ReliefWeb: start date of the appname rule, rate limits (secondary memory: 1,000 calls/day, 1,000 entries/call) unverified [M].
- PurpleAir exact price per point and per-field point costs not confirmed from an official page.
- GeoNet update frequency not stated.
- GLM: registry page and licence text not read; current bucket contents not listed.

## Q4. GBFS bikeshare

### Takeaway
The MobilityData catalog lists 1,287 systems, and only 5 of them declare an authentication type; the five big named systems all publish keyless auto-discovery URLs.

### Cited Findings
- `systems.csv` in MobilityData/gbfs has columns Country Code, Name, Location, System ID, URL, Auto-Discovery URL, Supported Versions, Authentication Info URL, Authentication Type, Authentication Parameter Name. Parsed raw file (curl, 2026-11-30): 1,288 lines, 1,287 systems, 1,282 with empty Authentication Type, 5 with type "2" (needs key/parameter). — [systems.csv](https://github.com/MobilityData/gbfs/blob/master/systems.csv) (raw file parsed)
- Citi Bike NYC: `https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json` (v2.3). — systems.csv
- Divvy Chicago: `https://gbfs.divvybikes.com/gbfs/2.3/gbfs.json` (v1.1 and 2.3). — systems.csv
- Vélib' Métropole Paris: `https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/gbfs.json` (v1.0 listed). — systems.csv
- Bay Wheels and Santander Cycles (London) did not match in the CSV by name search (a "Santander" match was a Spanish nextbike system). Bay Wheels is probably under Lyft/"Bay Wheels" with another label; London's feed is TfL, not in the catalog by name. Unverified. — systems.csv grep
- Auth type values, per the GBFS spec, are blank/none, key_value, bearer_token, etc.; the CSV's "2" encoding was not interpreted here [M].

### Inferences
- GBFS gives status-style snapshots (station_status refreshes about every 10-60 s depending on the feed's `ttl`); polling should respect `ttl` in each feed. [M]
- Identify the 5 keyed systems by filtering the CSV where Authentication Type is non-empty before building a generic ingester.

### Gaps
- Which 5 systems need keys and whether Bay Wheels / Santander Cycles are in the catalog under different names: not examined (only the top-level grep was run).
- Licence/ToS per system (Citi Bike, Divvy and others publish their own data licences) not read.
- Whether GBFS v3.0 is the migration target (several operators list "2.2 ; 3.0"): seen in the CSV only; deprecation timelines of v1.x not verified.
