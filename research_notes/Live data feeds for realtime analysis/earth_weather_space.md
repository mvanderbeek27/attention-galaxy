# Real-time Earth, Weather, Environment and Space Weather Data Feeds (as of 2026-11-30)

Classification: OPEN = no account or key. KEY = key/token needed (free / freemium / paid). Items in "Gaps" were NOT verified in this session (fetches failed or pages gave no detail) and must not be treated as confirmed.

## Earthquakes and seismic

### Takeaway
USGS GeoJSON summary feeds (open, refreshed every minute) and EMSC SeismicPortal WebSocket (open, push, CC BY 4.0) are the two easy, verified, keyless earthquake feeds.

### Cited Findings
- USGS summary GeoJSON feeds, OPEN, polled HTTP: hour/day/week/month for Significant, M4.5+, M2.5+, M1.0+, All, e.g. `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson`; every feed "Updated every minute"; page links a Feed Lifecycle Policy and change log (contents not checked). Global. — [USGS feeds](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php)
- EMSC SeismicPortal, OPEN, WebSocket push: `wss://www.seismicportal.eu/standing_order/websocket` (also SockJS at `https://www.seismicportal.eu/standing_order`). JSON message on event insert or update with `action` and `data.properties` (unid, time, mag, magtype, flynn_region, depth, auth). No auth stated. Data distributed under CC BY 4.0. Sample code had bugs, so test it. Global, strongest for Euro-Med. — [EMSC realtime](https://www.seismicportal.eu/realtime.html)

### Inferences
- A solo developer can get near-real-time global quakes by combining one USGS poll per minute with the EMSC socket (the socket gives lower latency and update events; USGS gives a US-centric, curated catalogue). Both CC BY / public domain style, so attribution for EMSC is required.

### Gaps
- IRIS/EarthScope SeedLink, GeoNet NZ, JMA feeds: not fetched, nothing verified here. Check each agency's docs directly.

## General weather (forecast, observations, alerts)

### Takeaway
Open official feeds exist (NWS, Environment Canada AMQP), but NWS has been retiring legacy NCEP model products in 2026, and Open-Meteo's free tier is non-commercial only.

### Cited Findings
- NWS api.weather.gov, OPEN, REST/JSON(-LD), US: a descriptive User-Agent is required (example format `(myweatherapp.com, contact@myweatherapp.com)`); NWS says it plans to replace the User-Agent with an API key in future (a watch item). Rate limits exist but are unpublished; retry after about 5 seconds. `/alerts/active?area=KS` returns active alerts; `/alerts` covers the past 7 days. Change notices are Service Change Notices at weather.gov/notification. As of page date 2026-03-24, "no significant known issues". — [NWS API docs](https://www.weather.gov/documentation/services-web-api)
- Open-Meteo, free tier OPEN (no key) but non-commercial only: 600 calls/min, 5,000/hour, 10,000/day, 300,000/month. Paid Standard (1M calls/month), Professional (5M), Enterprise (50M+) include an API key (`apikey=` on customer-api.open-meteo.com) and allow commercial use; Standard lacks historical/climate/ensemble/satellite radiation APIs. Prices not on the page fetched. Global. — [Open-Meteo pricing](https://open-meteo.com/en/pricing)
- Environment Canada MSC Datamart AMQP push, OPEN: host `dd.weather.gc.ca` over SSL AMQP, username/password both `anonymous`; topic keys mirror Datamart paths with `.`; products include CAP-XML weather alerts, citypage_weather, RDPS GRIB, bulletins, observations. Use Sarracenia (sr3); set a unique queueName; default expire 5 min; max 10,000 messages per queue. Canada. — [MSC Datamart AMQP](https://eccc-msc.github.io/open-data/msc-datamart/amqp_en/)
- NWS/NOAA 2026 retirements: NAM, SREF, HREF, HiresW, NAM MOS retirement notice (SCN 26-47); NFCENS and SmartInit terminated effective 2026-07-21; Temperature/Precipitation Table products discontinued about 2026-04-21; G-AIRMET BUFR terminated (XML continues); NOAAPort satellite broadcast planned to retire as early as 2027-08-31, which also ends satellite NWWS, but the internet NWWS Open Interface continues; NCEI Integrated Surface Data (Global Hourly) FTP/HTTPS service set to end 2026-07-31 (location change); NCEI Storm Events DB location change with retirement of old service 2026-08-25; legacy AVHRR/VIIRS CoastWatch SST swaths retired 2026-03-17; CO-OPS legacy sea level trend product discontinued 2026-10-01. — [NWS SCN26-47](https://www.weather.gov/media/notification/pdf_2026/scn26-47_Retirement_of_NAM_SREF_HREF_HiresW_NAM_MOS.pdf), [SCN26-53](https://www.weather.gov/media/notification/pdf_2026/scn26-53_NFCENS_termination.pdf), [SCN26-59](https://www.weather.gov/media/notification/pdf_2026/scn26-59_SmartInit_Termination.pdf), [SCN26-28](https://www.weather.gov/media/notification/pdf_2026/scn26-28_TPT_Discontinuation.pdf), [PNS26-63](https://www.weather.gov/media/notification/pdf_2026/pns26-63_NOAAPort_retire_feedback.pdf), [NCEI ISD move](https://www.nesdis.noaa.gov/news/service-location-change-integrated-surface-data-global-hourly), [Storm Events move](https://www.nesdis.noaa.gov/news/location-change-storm-events-database), [CO-OPS SCN26-79](https://www.weather.gov/media/notification/pdf_2026/scn26-79_CO-OPS_Sea_Level_Trend_Changes.pdf), [OSPO SST](https://ospo.noaa.gov/data/messages/2026/01/MSG_20260121_1921.html). Dates above come from a search-result summary; confirm in the PDFs before depending on them.
- NOAA GOES on AWS, OPEN (anonymous S3, `--no-sign-request`): buckets noaa-goes16/17/18/19 in us-east-1; GOES-19 is GOES-East, GOES-18 is GOES-West; GOES-17 stored, no new data. New-object SNS topics exist (e.g. `arn:aws:sns:us-east-1:123901341784:NewGOES19Object`), only Lambda and SQS subscriptions allowed (so you need an AWS account to subscribe, though data reads need none). — [AWS Open Data GOES](https://registry.opendata.aws/noaa-goes/)

### Inferences
- NWS model-output consumers (NAM, SREF, HREF) need a migration plan; prefer GFS/HRRR/RRFS/ECMWF open data or Open-Meteo.
- GOES SNS is "open data, but push notification needs a (free) AWS account"; the S3 data itself is keyless.

### Gaps
- Not verified: MET Norway, DWD open data, NOAA NOMADS, MADIS, Synoptic Data, OpenWeatherMap, Tomorrow.io, WeatherAPI, Visual Crossing, Weather Underground PWS, Netatmo pricing and limits. Background expectation only (unconfirmed): MET Norway needs a User-Agent and is open; Synoptic, OWM, Tomorrow.io, WeatherAPI, Visual Crossing are key/freemium. Fetch each pricing page before use.
- Ambient Weather: official docs confirm a Socket.io real-time API, and both an API key and an application key are required, usage rate-limited (specific limits not seen). Free for owners of their own devices is plausible but unconfirmed. — [Ambient Weather API](https://ambientweather.docs.apiary.io/)

## Lightning

### Takeaway
No clean open lightning stream was verified: Blitzortung forbids commercial use and has no public API, and GLM was not confirmed.

### Cited Findings
- Blitzortung: community network; compendium says commercial use of data is prohibited; raw-data access is tied to participating with a registered station sending data; forum posts say there is no API for external implementation and project requests are judged case by case. WebSocket endpoints used by the public map are not officially sanctioned for third parties. — [Blitzortung forum/compendium search](https://www.blitzortung.org/en/compendium.php), [forum thread](https://forum.blitzortung.org/mybb/showthread.php?tid=4280)

### Inferences
- Treat Blitzortung as a ToS risk unless you run a station or get written permission. GOES-R GLM files likely sit in the GOES AWS buckets (GLM-L2-LCFA product), but the registry page fetched did not list it.

### Gaps
- GLM product path/latency not verified.

## Air quality

### Takeaway
OpenAQ now needs a free key; WAQI needs a free token with strict reuse terms; Sensor.Community is the keyless option.

### Cited Findings
- OpenAQ: v1 and v2 retired 2025-01-31 (return HTTP 410); v3 uses API keys via the `X-API-Key` header; free registration at explore.openaq.org/register; rate limits are on a separate page not read. Global, aggregated from government and sensor sources. KEY (free). — [OpenAQ about](https://docs.openaq.org/about/about), [OpenAQ API key](https://docs.openaq.org/using-the-api/api-key)
- Sensor.Community, OPEN: `https://data.sensor.community/static/v1/data.json` (all sensors, last 5 min), `airrohr/v1/filter/{query}`, V2 averages `data.1h.json`, `data.24h.json`, `data.dust.min.json`, `data.temp.min.json`; a User-Agent is mandatory (since 2022-11-04); no numeric limit; prefer `box` to `area` filters; daily CSV archive at archive.sensor.community. Licence not stated on the page read (data is commonly described as ODbL; unverified). Global, densest in Europe. — [Sensor.Community API wiki](https://github.com/opendata-stuttgart/meta/wiki/APIs)
- WAQI/aqicn, KEY (free token, request via form): default 1,000 requests/second; daily quota unstated; terms forbid selling data, using it in paid apps/services, or redistributing cached/archived data; attribution to WAQI and originating EPA mandatory; for-profit use needs explicit agreement; terms may change without notice. — [aqicn token](https://aqicn.org/data-platform/token/)
- AirNow: public, accounts via login; observations from over 2,500 stations; file products at files.airnowtech.org and RSS; monthly maintenance usually last Thursday. Whether a key is needed and the rate limit (500/hour is commonly cited) were not confirmed on the page. US/Canada. — [AirNow docs](https://docs.airnowapi.org/)

### Gaps
- PurpleAir: docs site did not resolve (DNS error); points pricing and key model unverified. Expect KEY with paid points; check develop.purpleair.com.
- OpenAQ numeric rate limits not read.

## Water and hydrology; tides and buoys

### Takeaway
USGS is mid-migration: legacy WaterServices will be throttled from November 2026 and shut around Feb 2027, so build on the new Water Data OGC APIs. CO-OPS is keyless.

### Cited Findings
- USGS legacy WaterServices/NWISWeb: intentional degradation starts November 2026, planned outages in January 2027, decommission February 22, 2027 per a DOI bulletin (other USGS pages say only early/Q1 2027). Replacement: Water Data APIs, V1 at `https://api.waterdata.usgs.gov/ogcapi/v1` (V0 was `.../ogcapi/v0`); newest dataRetrieval versions support it. Key requirement/limits for new API not verified (recall: optional key raises limits; unconfirmed). — [USGS Water Data APIs](https://www.usgs.gov/tools/usgs-water-data-apis), [decom notice](https://waterdata.usgs.gov/blog/api-waterservices-decom), [DOI bulletin](https://content.govdelivery.com/accounts/USDOIGS/bulletins/42b03d7)
- NOAA CO-OPS Tides and Currents, OPEN: `https://api.tidesandcurrents.noaa.gov/api/prod/`; no key; preliminary 6-minute water level and meteorological data, 1-minute water level, PORTS real-time currents, OFS nowcast/forecast; `date=latest` returns last point within 18 min; request caps (1 month for 6-min data, 4 days for 1-min); throttles heavy single-customer use; set the optional `application` parameter. US coasts. — [CO-OPS API](https://api.tidesandcurrents.noaa.gov/api/prod/)

### Gaps
- NDBC buoy real-time files (ndbc.noaa.gov/data/realtime2): search found no NDBC retirement notice, but the feed itself was not fetched.

## Fire and disasters

### Takeaway
FIRMS needs a free MAP_KEY; EONET is open GeoJSON/Atom; GDACS URL was not confirmed.

### Cited Findings
- NASA FIRMS, KEY (free MAP_KEY): area API `https://firms.modaps.eosdis.nasa.gov/api/area/`; 5,000 transactions per 10 minutes (multi-day requests count as several). Sources: MODIS_NRT/SP, VIIRS_SNPP/NOAA20/NOAA21 NRT/SP, LANDSAT_NRT (US/Canada only). Real-time within 60 min of overpass; ultra-real-time under 60 s for much of US/Canada, removed after 6 hours or when NRT replaces it. Global. — [FIRMS area API](https://firms.modaps.eosdis.nasa.gov/api/area/)
- NASA EONET v3, apparently OPEN (page states no auth): `/api/v3/events`, `/events/geojson`, `/events/rss`, `/events/atom`, categories, sources, layers; filters: source, category, status (default open only), limit, days, dates, magnitude, bbox. Base host eonet.gsfc.nasa.gov. Rate limits undocumented. Global. — [EONET v3 docs](https://eonet.gsfc.nasa.gov/docs/v3)

### Gaps
- GDACS: the RSS page URL tried returned 404; feed URLs, cadence and licence unverified. ReliefWeb: not checked (recall: requires a registered appname since late 2025; unverified).

## Space weather

### Takeaway
NOAA SWPC JSON is open at services.swpc.noaa.gov/json; the www.swpc.noaa.gov domain now redirects to spaceweather.gov. DONKI details unverified.

### Cited Findings
- NOAA SWPC, OPEN: JSON at `https://services.swpc.noaa.gov/json`; the same host serves images, products and text; archive at ftp.swpc.noaa.gov/pub/warehouse; swpc.noaa.gov permanently (301) redirects to spaceweather.gov; long-term archive at NCEI. The page gave no per-product cadence or retirement notices. — [SWPC data access](https://www.spaceweather.gov/content/data-access)

### Gaps
- NASA API portal (api.nasa.gov) did not render; DEMO_KEY and registered-key limits, and DONKI details, not verified (commonly cited: DEMO_KEY 30/hour and 50/day per IP; registered key 1,000/hour; unconfirmed here).
- Solar wind specific files (e.g. `products/solar-wind/`) not enumerated.

## Radiation

### Takeaway
Safecast has a REST API but licence and auth were unclear from the page; EPA RadNet unchecked.

### Cited Findings
- Safecast API, base `https://api.safecast.org/en-US`: `GET /measurements.json`, `/devices.json`, `/bgeigie_imports.json`; filters by lat/lon/distance, captured_after/before, since/until. Page does not describe auth, rate limits or realtime push; footer cites a Creative Commons Non-Commercial licence (this conflicts with the commonly cited CC0 for Safecast data, so confirm). — [Safecast API](https://api.safecast.org/)

### Gaps
- EPA RadNet: not researched.

## Overall caveats for the writer
- Tool-call budget was exceeded for breadth; roughly 14 of 30+ target sources were verified. Verified count: USGS quakes, EMSC, NWS API, Open-Meteo, MSC Datamart, GOES AWS, OpenAQ, Sensor.Community, WAQI, AirNow (partial), Ambient Weather (partial), CO-OPS, USGS Water Data, FIRMS, EONET, SWPC, Safecast, Blitzortung (ToS). The remaining requested sources are unverified; do not present them as confirmed.
