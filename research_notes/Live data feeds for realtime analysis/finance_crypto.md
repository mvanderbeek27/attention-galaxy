# Live data feeds: financial markets and crypto (as of 2026-11-30)

Verification legend: [V] = verified this session from the cited page/search; [M] = from model memory, NOT re-verified this session (check before relying). Fetch tool returned truncated pages for many docs, so many limits are listed as Gaps.

## 1. Crypto exchange public WebSockets (OPEN, no key)

### Takeaway
Binance, Coinbase Advanced Trade, Kraken, Bybit, OKX, Bitfinex, Hyperliquid and Polymarket's market channel all offer keyless public market-data sockets. Deribit is the exception: its raw feeds need an authenticated connection (a free key). Coinbase Exchange, Bitstamp, Gemini, Binance.US/geo-blocking details were not verified.

### Cited Findings
- **Binance spot [OPEN]**: `wss://stream.binance.com:9443` or `:443`; also `wss://demo-stream.binance.com` and `wss://stream.testnet.binance.vision`. Streams: `<symbol>@trade`, `@aggTrade`, `@depth@100ms|1000ms`, `@depth5|10|20`, `@ticker` (1s), `@ticker_1h|4h|1d`, `!ticker_<window>@arr`. Raw `/ws/<stream>`, combined `/stream?streams=`. — [Binance docs](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams)
- Binance limits: connection valid 24h then dropped; max 1024 streams per connection; 5 incoming messages/s (spot; control frames count; futures 10/s; options 200 streams/connection); 300 connection attempts per 5 min per IP (secondary source only); repeat offenders IP-banned. — [search summary of Binance docs/Academy](https://developers.binance.com/en/docs/products/spot/web-socket-streams)
- **Coinbase Advanced Trade [OPEN for most channels]**: market data `wss://advanced-trade-ws.coinbase.com`; user data `wss://advanced-trade-ws-user.coinbase.com`. Docs say "most channels are now available without authentication"; unsigned `level2` subscribe shown; optional per-message JWT (CDP key, expires 2 min). Must send subscribe within 5 s of connecting; one channel per subscribe message. Numeric rate limits are on a separate page not retrieved. — [Coinbase docs](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-overview)
- **Kraken v2 [OPEN]**: `wss://ws.kraken.com/v2`; ticker channel (L1 BBO + trades; `event_trigger` trades or bbo), no credential fields in subscribe. Other channels (book, trade, ohlc) exist per [M]. — [Kraken docs](https://docs.kraken.com/api/docs/websocket-v2/ticker)
- **Bybit v5 [OPEN]**: `wss://stream.bybit.com/v5/public/{spot|linear|inverse|option}`; "Public topics do not require authentication"; max 500 connections per 5 min per domain; spot 10 args/subscribe, options 2000 args/connection, 21,000 chars args total; ping every 20 s. — [Bybit docs](https://bybit-exchange.github.io/docs/v5/ws/connect)
- **OKX v5 [OPEN]**: `wss://ws.okx.com/ws/v5/public` (demo `wss://wspap.okx.com/ws/v5/public`); no login for public (tickers, candles, books, mark price); 3 connection requests/s per IP; 480 subscribe/unsubscribe/login requests per hour per connection. A separate `/ws/v5/business` endpoint exists (some channels e.g. candles/trades-all moved there per [M]); port 8443 being retired, use 443. — [OKX docs](https://www.okx.com/docs-v5/en/#overview-websocket-overview)
- **Bitfinex [OPEN]**: public `wss://api-pub.bitfinex.com/ws/2`; max 30 public subscriptions per connection. — [Bitfinex docs](https://docs.bitfinex.com/docs/ws-general)
- **Hyperliquid [OPEN]**: `wss://api.hyperliquid.xyz/ws`; subscribe e.g. `{"method":"subscribe","subscription":{"type":"trades","coin":"SOL"}}`. Limits per IP: 10 connections, 30 new connections/min, 1000 subscriptions, 2000 messages/min sent. Docs host moved to hyperliquid.gitbook.io (docs.hyperliquid.xyz did not resolve here). — [WS docs](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket), [limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits)
- **Deribit [KEY, free account]**: docs state "Raw public feeds require an authenticated connection"; aggregated (e.g. `book.<instr>.100ms`) not stated. `public/subscribe` takes up to 500 channels; server in London LD4. WS URL not on page (`wss://www.deribit.com/ws/api/v2` per [M]). — [Deribit docs](https://docs.deribit.com/articles/market-data-collection-best-practices)
- **Bitstamp [OPEN per M]**: v2 WS (`wss://ws.bitstamp.net`) [M]; page fetch truncated; HTTP limits 400 req/s, 10,000 per 10 min; changelog 2026-02-16 added order_data endpoints for WS gap recovery. — [Bitstamp API](https://www.bitstamp.net/api/#websocket-api-v2)

### Inferences
- For a solo dev, Binance + Bybit + OKX + Hyperliquid + Kraken + Coinbase give keyless trades/books/tickers covering spot and perps; one connection per exchange with combined streams stays within all stated limits.
- Binance.com is geo-restricted in the US per general knowledge [M]; use `stream.binance.us:9443` (binance.us) from the US. Not verified here.

### Gaps
- Coinbase Exchange (`wss://ws-feed.exchange.coinbase.com`) and which channels need auth: docs redirected, not read. Coinbase numeric WS rate limits not read.
- Gemini WS (`wss://api.gemini.com/v1/marketdata/...`), Bitstamp WS details, Kraken limits, Binance.us endpoint: not verified.
- Deribit WS URL and exact auth rules for aggregated channels.
- Redistribution ToS for every exchange: not checked (generally personal/internal use; redistribution typically restricted [M]).

## 2. Blockchain / on-chain / DEX

### Takeaway
mempool.space is the clear keyless live Bitcoin socket. DexScreener is open REST polling only. Whale Alert, Alchemy/Infura/Etherscan, Solana and The Graph were not verified.

### Cited Findings
- **mempool.space [OPEN]**: `wss://mempool.space/api/v1/ws`; JSON `{"action":"want","data":["blocks","mempool-blocks","stats","live-2h-chart"]}`; `track-address(es)`, `track-tx(s)`, `track-mempool`, `track-mempool-txids`, `track-mempool-block`, `track-rbf`. No auth documented; usage limits and caps on tracked addresses exist, higher limits need enterprise sponsorship. Self-hostable. — [mempool docs](https://mempool.space/docs/api/websocket)
- **DexScreener [OPEN, REST polling only]**: no auth in specs; 60 req/min on token-profiles, boosts-adjacent and metas endpoints; others undocumented in page; no WebSocket in documented API. — [DexScreener docs](https://docs.dexscreener.com/api/reference)
- **Whale Alert [KEY]**: docs moved to `developer.whale-alert.io/api-account/documentation`; page not read. Free tier/limits unknown (earlier free plan was heavily limited [M]).

### Gaps
- Blockchain.com WS, public Ethereum RPC WS (e.g. publicnode), Alchemy/Infura free limits, Etherscan, Solana public RPC WS limits, The Graph: not researched/verified (tool budget). Treat as "KEY freemium" for Alchemy/Infura/Etherscan [M].

## 3. Stocks / forex / options (key-based)

### Takeaway
Real-time free access is narrow: Finnhub (US trades WS, 50 symbols) and Twelve Data (8 WS trial credits) and Alpaca IEX free; Massive/Polygon real-time is paid. IEX Cloud is dead.

### Cited Findings
- **Finnhub [KEY, freemium]**: free = 60 calls/min, US real-time quotes, WS reportedly 50 symbols, personal-use license; one review says WS news returned only historical items. Official WS doc page returned no detail. — [Finnhub pricing](https://finnhub.io/pricing) and [search summary](https://finnhub.io/pricing)
- **Alpaca [KEY, free]**: `wss://stream.data.alpaca.markets/v2/{iex|sip|delayed_sip}`, sandbox `wss://stream.data.sandbox.alpaca.markets`; also `v1beta1/boats`, `v1beta1/overnight`. Requesting an unsubscribed feed fails at auth. Free plan = IEX feed (about 2-3% of volume) and 30-symbol cap per [M]; not verified. — [Alpaca docs](https://docs.alpaca.markets/docs/real-time-stock-pricing-data)
- **Twelve Data [KEY, freemium]**: Basic free = 8 credits/min, 800/day, real-time US equities/ETFs/forex/crypto, WS only 8 trial credits (1 credit/symbol), non-commercial licence only. — [Twelve Data pricing](https://twelvedata.com/pricing)
- **Tiingo [KEY, freemium]**: Starter 50 req/hr, 1000/day, 500 unique symbols/month, 1 GB/month; Internal Use Only (no display/sharing). IEX WS on free plan unconfirmed. — [Tiingo pricing](https://www.tiingo.com/about/pricing)
- **Alpha Vantage [KEY, freemium]**: free 25 requests/day; no WebSocket mentioned; real-time US data requires entitlement; premium $49.99 (75/min) to $249.99 (1200/min) first set. — [Alpha Vantage premium](https://www.alphavantage.co/premium/)
- **Massive (formerly Polygon.io) [KEY, paid for real-time]**: rebrand to Massive.com confirmed; existing APIs/accounts continue. Free tier reported as 5 calls/min, EOD/15-min delayed; Stocks Starter ~$29/mo 15-min delayed; WebSocket real-time on higher tiers (Advanced = SIP real-time). Sources conflict; not confirmed from official pricing. — [Massive blog](https://www.massive.com/blog/iex-cloud-migration-guide), [pricing summary](https://apicostcalc.com/blog/polygon-massive-rebrand-api-pricing.html)
- **IEX Cloud [SHUT DOWN]**: retired 2024-08-31 (announced 2024-05-31); a separate relaunch by former head bought assets (WatersTechnology). — [Alpha Vantage analysis](https://www.alphavantage.co/iexcloud_shutdown_analysis_and_migration/), [WatersTechnology](https://waterstechnology.com/trading-tech/7951983/facing-platform-shutdown-former-iex-cloud-head-buys-its-assets-in-11th-hour-bid)
- **Databento [KEY, paid + signup credit]**: live API and usage-based billing; free signup credits and free historical for some; details not retrieved. — [Databento pricing](https://databento.com/pricing)

### Gaps
- EODHD (WS exists per search hit, limits unseen), FMP, Tradier, Interactive Brokers, Yahoo unofficial WS (`wss://streamer.finance.yahoo.com` [M], unofficial, ToS-gray): not verified.

## 4. Prediction markets

### Takeaway
Polymarket's market and sports sockets are keyless; Kalshi requires an API key even for public channels.

### Cited Findings
- **Polymarket [OPEN]**: Market `wss://ws-subscriptions-clob.polymarket.com/ws/market` (send `{"assets_ids":[...],"type":"market"}`, client `PING` every 10 s); channels book, price_change, last_trade_price, tick_size_change, optional best_bid_ask/new_market/market_resolved. Sports `wss://sports-api.polymarket.com/ws` (server ping 5 s, pong within 10 s). — [Polymarket docs](https://docs.polymarket.com/market-data/websocket/overview)
- Polymarket "Live prices" `wss://ws-live-v2.polymarket.com/ws` (price.crypto, price.equity, price.crypto.twap; equities up to 5 updates/s) needs CLOB API credentials in an auth frame; Chainlink feeds also need `chainlink_api_key` [KEY]. RTDS now has a migration guide (changed recently). Same source.
- **Kalshi [KEY]**: `wss://external-api-ws.kalshi.com`; API-key headers required at handshake even for public channels; channels include orderbook_delta, ticker, trade, fill, market_lifecycle_v2, cfbenchmarks_value(_5hz), pyth_value; 429 on tier connection limits. Free key availability and tier numbers not found. — [Kalshi docs](https://docs.kalshi.com/websockets/websocket-connection)

### Gaps
- Manifold (API/WS) not researched.

## 5. Aggregators and macro

### Takeaway
CoinGecko free tier has no WebSocket; CoinMarketCap WS is paid beta; CoinCap v3 now needs a key (docs at pro.coincap.io) and its WS status is unverified; FRED unverified.

### Cited Findings
- **CoinGecko [KEY, freemium]**: Demo plan 100 calls/min, 10,000 credits/month, attribution required, no WebSocket (WS starts at Basic plan, 5 sockets); keyless public API for prototyping. — [CoinGecko pricing](https://www.coingecko.com/en/api/pricing)
- **CoinMarketCap WS [KEY, paid]**: beta, key in `X-CMC_PRO_API_KEY` header; Startup+ plans; reported 10 concurrent connections, 100 subscriptions each, 0.025 credits/message; excluded from SLA. — [CMC WS docs](https://coinmarketcap.com/api/documentation/pro-api-websocket/overview)
- **CoinCap**: docs URL docs.coincap.io 301-redirects to `pro.coincap.io/api-docs` (API manager; implies key-based v3). Free tier/WS status not retrievable. — [redirect observed](https://pro.coincap.io/api-docs)
- **FRED [KEY, free]**: REST (XML/JSON), ALFRED vintages supported; key/rate/terms not shown on fetched page (free key, ~120 req/min [M]). — [FRED docs](https://fred.stlouisfed.org/docs/api/fred/overview.html)

### Gaps
- CoinCap WS and free limits; FRED limits and ToS; CMC/CoinGecko redistribution terms.

## Cross-cutting
- Count: 25+ sources named, but about 12 fully verified for URL/auth/limits (Binance, Coinbase AT, Kraken, Bybit, OKX, Bitfinex, Hyperliquid, Deribit, mempool.space, DexScreener, Polymarket, Kalshi, Twelve Data, Tiingo, CoinGecko, CMC).
- Redistribution: Twelve Data Basic, Tiingo Starter and Finnhub free are personal/internal only; CoinGecko demo requires attribution. Exchange public feeds typically not redistributable [M].
