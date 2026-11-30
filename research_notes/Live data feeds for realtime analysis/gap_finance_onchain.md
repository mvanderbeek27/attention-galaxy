# Gap catalog: live financial and on-chain data feeds (as of 2026-11-30)

Legend: A = OPEN (no key), B = KEY (free/freemium/paid). [M] = from memory, not verified on a page this session. [UNVERIFIED] = fetch failed or page lacked the detail.

## Exchanges

### Takeaway
Coinbase, Bitstamp, Gemini, Deribit and Binance.US all expose keyless public market-data WebSockets (A). Only the Coinbase and Deribit endpoints were confirmed on official pages this session. Binance.US docs were unreachable (self-signed cert).

### Cited Findings
- Coinbase Exchange: `wss://ws-feed.exchange.coinbase.com` is stated to be available without authentication (A). Sandbox is `wss://ws-feed-public.sandbox.exchange.coinbase.com`. `ws-direct.exchange.coinbase.com` requires auth. Per-channel auth and rate limits are not on that page — [Coinbase WS overview](https://docs.cdp.coinbase.com/exchange/websocket-feed/overview)
- Coinbase docs call the market-data APIs "public" and point to Market Data Terms of Use for ToS — [Coinbase docs](https://docs.cdp.coinbase.com/exchange/docs/websocket-overview)
- Deribit WS: prod `wss://www.deribit.com/ws/api/v2`, test `wss://test.deribit.com/ws/api/v2` — [Deribit docs](https://docs.deribit.com/)
- Deribit: public (unauthenticated) requests are limited per IP rather than by credit pool; max 32 simultaneous connections per IP; persistent errors can lead to stricter limits or IP ban. Exact per-IP public quota not published in what I found — [Deribit rate limits](https://docs.deribit.com/articles/rate-limits), [connection practices](https://docs.deribit.com/articles/connection-management-best-practices), [usage policy](https://docs.deribit.com/articles/api-usage-policy)
- Binance.US WS (third-party sources only): `wss://stream.binance.us:9443/stream`; public streams (trades, klines, tickers, depth) keyless (A); user data needs listenKey (B). No initial book snapshot, so fetch a REST snapshot first — [Tardis Binance US](https://docs.tardis.dev/downloadable-csv-files/historical-data-details/binance-us), [API Evangelist](https://apis.apievangelist.com/store/websocket-streams/)
- Binance.US official docs link is `docs.binance.us`; fetch failed with a self-signed certificate error, so the REST base `https://api.binance.us` is [M].

### Inferences
- Coinbase is the most reliable keyless crypto L2/trade feed of the group; mind the Market Data Terms for redistribution.

### Gaps
- Gemini: `docs.gemini.com` now 301-redirects to `developer.gemini.com`; the new page 404'd. Public market data WS `wss://api.gemini.com/v1/marketdata/{symbol}` and `wss://api.gemini.com/v2/marketdata` keyless is [M].
- Bitstamp `wss://ws.bitstamp.net` (v2, public channels keyless) is [M]; page fetch returned no content.
- Binance.com US geo-block: not verified [M]: binance.com blocks US IPs (HTTP 451); US users are directed to Binance.US. Also [M]: `data-stream.binance.vision` is a market-data-only host; the search surfaced a Binance "Market Data Only URLs" FAQ page (https://developers.binance.com/en/docs/products/spot/faqs/market_data_only) that I did not open.
- Deribit: which individual public channels are keyless was not listed; [M] all `public/*` methods and public subscriptions (e.g. `trades.*`, `book.*`, `ticker.*`) need no auth, while private channels need a token.

## On-chain

### Takeaway
All node-provider free tiers need a key (B). Public RPCs (publicnode) are keyless (A) but undocumented on limits. Etherscan, Helius, Alchemy, Infura and QuickNode free tiers are enough for light polling, not heavy streaming.

### Cited Findings
- Alchemy Free: 30M CU/month, 300 CU/s (listed as about 15 req/s), 5 apps, 5 webhooks; WebSocket subscription limits not stated on the page — [Alchemy pricing](https://www.alchemy.com/pricing)
- Infura Free (Core): page is inconsistent, 3M daily credits and 500 credits/s in the table vs 6M daily and 2,000 credits/s in the FAQ; 1 API key; WebSocket support not confirmed on the page — [Infura pricing](https://www.infura.io/pricing)
- QuickNode free trial: 10M API credits, 15 req/s, 1 endpoint, no SLA; the page is ambiguous on websockets — [QuickNode pricing](https://www.quicknode.com/pricing)
- Helius Free: 1M credits/month, 10 RPC req/s, 2 DAS req/s, 5 getProgramAccounts/s; standard WebSockets included; enhanced `transactionSubscribe` and LaserStream gRPC not; no WS connection limit published — [Helius pricing](https://www.helius.dev/pricing)
- Etherscan free: 3 calls/s and 100,000 calls/day, no overage (blocked until reset); free access limited to "selected chains"; V2 chain coverage not confirmed from that page — [Etherscan rate limits](https://docs.etherscan.io/resources/rate-limits)
- publicnode: HTTPS `https://ethereum-rpc.publicnode.com` shown with no key (A); a "WS RPC" tab exists but the URL was not in the text [M: `wss://ethereum-rpc.publicnode.com`]; rate limits and ToS not shown; archive access separate — [publicnode](https://ethereum.publicnode.com/)

### Inferences
- For eth `newHeads`/log subscriptions with no signup, publicnode is the simplest start; use Alchemy or Helius when you need guaranteed limits.

### Gaps
- Solana public RPC: docs page returned 429. [M] `wss://api.mainnet-beta.solana.com` and `https://api.mainnet-beta.solana.com`, keyless, with per-IP limits (about 100 req/10s, 40 per 10s per method, 40 connections) and a note not to use in production. Verify before relying on it.
- Blockchain.com `wss://ws.blockchain.info/inv` (keyless, ops like `unconfirmed_sub`, `blocks_sub`, `addr_sub`) is [M]; fetch blocked by domain-safety check.
- Whale Alert: pricing page 404. [M] a free/trial tier exists with low request limits, delayed data, and WebSocket alerts on paid plans.
- The Graph: docs redirect to Subgraph Studio intro, not read. [M] free 100k queries/month on the decentralized network, API key from Studio required (B); `llamarpc` WS not checked.
- QuickNode, Alchemy and Infura WS subscription caps need a docs page check.

## Stocks, macro, other

### Takeaway
Alpaca's free plan is the only confirmed real-time stock WebSocket (IEX only, 30 symbols). FRED and CoinCap need keys. Manifold is the only keyless one with a documented WebSocket.

### Cited Findings
- Alpaca Basic (free): IEX-only real-time equities, WebSocket up to 30 equity symbols, historical excludes latest 15 minutes, 200 historical calls/min; Basic connection cap not stated (Broker API limits only) — [Alpaca docs](https://docs.alpaca.markets/docs/about-market-data-api). Key needed (B).
- EODHD Free: 20 calls/day (plus a one-time 500-call bonus), 20 req/min, 1 year of EOD, 15-minute delayed prices, no real-time WebSocket — [EODHD pricing](https://eodhd.com/pricing)
- FRED: API key required, free, 32-char key, one per application; rate limits not on that page [M: about 120 req/min] — [FRED key page](https://fred.stlouisfed.org/docs/api/api_key.html)
- CoinCap v3: API key required (B), v2 being phased out; free-tier numbers and WebSocket status not extractable — [CoinCap API Manager](https://pro.coincap.io/api-docs)
- Manifold: most read endpoints need no auth (A); 500 req/min per IP; WebSocket `wss://api.manifold.markets/ws` with topics like `global/new-bet` and `contract/[id]`, ping every 30-60 s; bots allowed; commercial AI/ML training on the data needs a license — [Manifold API](https://docs.manifold.markets/api)

### Inferences
- Alpaca free's IEX-only feed covers a small slice of US volume; fine for prototyping, not for market-wide analysis. [M]

### Gaps
- Massive.com (ex-Polygon): pricing page showed no free plan in its text (only paid, e.g. Stocks Advanced $199/mo with real-time and websockets). [M] Polygon's old Basic free tier was 5 calls/min, EOD data; do not assume it survives the rebrand.
- Financial Modeling Prep: pricing page returned 403. [M] free 250 calls/day, EOD, no WebSocket.
- Tradier: docs URL 404. [M] sandbox is delayed/keyed; real-time needs a brokerage account.
- Yahoo `wss://streamer.finance.yahoo.com`: not checked, unofficial [M], keyless, protobuf/base64 messages, ToS prohibits redistribution and can break without notice.
- Many pages returned summaries only (small-model fetch); pricing figures should be re-checked on the live pages before building on them.
