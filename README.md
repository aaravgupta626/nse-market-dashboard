# nse-market-dashboard

A live NIFTY 50 movers board for the terminal: one polling loop, one bulk
Yahoo Finance request per refresh, a ranked table of prices, day changes,
day ranges, and volume — plus the index itself as the benchmark row.

Rebuilt from three near-identical 2021 notebooks (a NIFTY 50 dashboard, a
4-symbol screener, and a single-stock spot-price fetcher) that each ran
their own infinite `while True` refresh loop and were never finished into a
tool. This repo is the deduped, fixed, runnable version of all three.

## Verified live results

Captured 2026-12-04 at 10:51 UTC (16:21 IST), just after the NSE close —
prices are the day's closing prices. Full output in
[`results/live_run_2026-12-04.txt`](results/live_run_2026-12-04.txt),
machine-readable snapshot in
[`results/live_run_2026-12-04.csv`](results/live_run_2026-12-04.csv).
A second run minutes later reproduced every number exactly.

| | |
|---|---|
| **NIFTY 50** | **₹25,698.90 (+50.40, +0.20% vs prev close ₹25,648.50)** |
| Breadth | 22 up / 26 down / 0 flat (48 symbols quoted) |
| Top gainer | HCLTECH ₹1,438.80 (+4.37%), then WIPRO +2.59%, AXISBANK +2.52% |
| Top loser | ULTRACEMCO ₹11,869.00 (−2.90%), then BAJFINANCE −2.80%, BAJAJFINSV −2.28% |
| Spot checks | RELIANCE ₹1,341.60 (+0.44%), TCS ₹2,546.00 (+1.84%), INFY ₹1,171.30 (+1.69%), HDFCBANK ₹862.10 (+0.01%) |

```
NSE Market Dashboard — 2026-12-04 10:51:01  (live via yfinance)
NIFTY 50: ₹25,698.90 (+50.40, +0.20% vs prev close)
Breadth: 22 up / 26 down / 0 flat (48 symbols quoted)
Top gainer: HCLTECH +4.37%  |  Top loser: ULTRACEMCO -2.90%
+------------+-------------+--------------+------------+ ...
|     Symbol |   Price (₹) |   Change (₹) |   Change % | ...
+============+=============+==============+============+ ...
|    HCLTECH |   ₹1,438.80 |        60.3  |       4.37 | ...
|      WIPRO |     ₹195.49 |         4.94 |       2.59 | ...
|   AXISBANK |   ₹1,443.00 |        35.5  |       2.52 | ...
```

## How to run

```bash
pip install -r requirements.txt

python dashboard.py                      # NIFTY 50 board, refresh every 60 s until Ctrl+C
python dashboard.py --once               # a single snapshot, then exit
python dashboard.py --iterations 3 --interval 30
python dashboard.py --preset watchlist --interval 10 --iterations 6
python dashboard.py --symbols RELIANCE.NS,TCS.NS,^NSEI --once
python dashboard.py --once --save results/snapshot.csv   # append snapshot to CSV
python dashboard.py --demo               # bundled sample snapshot, no network
```

| Flag | Meaning |
|---|---|
| `--preset nifty50` (default) / `watchlist` | 47 NIFTY 50 stocks + `^NSEI` index row, or the 4-symbol RELIANCE / TCS / INFY / `^NSEI` screener |
| `--symbols A,B,C` | custom Yahoo tickers (overrides `--preset`) |
| `--no-index` | omit the `^NSEI` row from the nifty50 preset |
| `--interval SECONDS` | seconds between refreshes (default 60; warns below 30) |
| `--iterations N` / `--max-minutes M` / `--once` | stop conditions (default: run until Ctrl+C) |
| `--top N` | show only the top N movers |
| `--demo` | render the bundled sample snapshot instead of fetching |
| `--save PATH` | append each snapshot to a CSV file |

The companion notebook [`notebooks/nse_market_dashboard.ipynb`](notebooks/nse_market_dashboard.ipynb)
runs one snapshot through the same `src/` code with the fixes explained inline.

## Design

### One loop, not three

The originals had three near-identical infinite loops (60 s, 2 s, and 1 s
refresh) spread across cells, plus a fourth in the screener notebook. There
is now exactly one loop, in `dashboard.py`, and it stops: `--once`,
`--iterations`, `--max-minutes`, or Ctrl+C (caught, exits with a summary
line). The 1–2 s refresh rates are gone — see rate limits below.

### What yfinance actually returns (verified 2026-12-04, yfinance 1.8.0)

* **Works:** `Ticker.history(period="1d", interval="1m")` — last 1-minute
  bar's close is the last traded price; the day's bars give high/low/volume.
  `yf.download(tickers, period="1d", interval="1m", group_by="ticker")` is
  the same data for the whole board in one request. `history(period="5d",
  interval="1d")` gives daily closes, from which the previous trading day's
  close is taken.
* **Does not work:** `Ticker.fast_info` returns `last_price=None`,
  `previous_close=None`, `market_cap=None` for every NSE ticker tested
  (`^NSEI`, `RELIANCE.NS`, `TCS.NS`). The original's third loop built its
  entire table — price, change, market cap — from `fast_info` and therefore
  printed a 15-row table of `None`. `fast_info` is not used anywhere in this
  repo, and the market-cap column it fed is dropped: it was never real data.
* `Ticker.info["currentPrice"]` (the first notebook cell's approach) is a
  separate heavyweight request per ticker and is unnecessary now that
  `history()` gives the same price from the bulk download.

### Change % is now the day's move

The original's first two loops computed "Change %" against the *previous
1-minute bar* (`iloc[-2]`) — a 1-minute move mislabelled as the day's move.
Here Change % is always last price vs the previous trading day's close.
(The screener notebook's version — change vs the day's first bar — was the
move since the open, which is a third, different number again.)

### Rate limits

Yahoo rate-limits aggressively from shared IPs: during this build the chart
API intermittently returned HTTP 429 and curl timeouts before succeeding.
Polling 47 symbols every 1–2 seconds, as the originals did, is exactly what
gets a client throttled. The dashboard therefore defaults to a 60-second
refresh, warns below 30 seconds, fetches the whole board in one bulk request
per refresh, retries a failed refresh once after a 5-second backoff, and
ships a `--demo` mode on a real captured snapshot for when the network is
being throttled. See `src/fetcher.py` for the full notes.

### Failure handling

A symbol Yahoo cannot serve gets a row with `Status` explaining why instead
of crashing the board or printing NaN: `TATAMOTORS.NS` returns HTTP 404
(delisted after the Tata Motors demerger, late 2025) and is excluded from the
default list. If *every* symbol fails, the dashboard exits with an error
telling you Yahoo is likely rate-limiting the network and suggesting
`--demo`.

## What was fixed vs the originals

| Original problem | Fix |
|---|---|
| Three near-identical infinite `while True` loops (60 s, 2 s, 1 s) | One loop in `dashboard.py`, with `--once` / `--iterations` / `--max-minutes` / Ctrl+C stop conditions |
| `fast_info` returning all-`None` prices (15-row table of `None`) | Price source is `history()` / bulk `yf.download()`; `fast_info` not used; market-cap column dropped |
| "Change %" computed vs the previous 1-minute bar | Change % vs previous trading day's close, from daily bars |
| Orphaned `pyhtml` fragment → `NameError: name 'data' is not defined` | Deleted (it was unrelated HTML scaffolding for a player list, not market data) |
| `data['Close'][-1]` positional indexing (pandas deprecation warning) | `.iloc[-1]` in `get_spot_price()` |
| 47-ticker list missing TCS.NS | Added (TCS is a NIFTY 50 heavyweight, present in the notebook's own other cells) |
| `TATAMOTORS.NS` failing in the saved run too (NaN row) | Removed from defaults (delisted); reported as unavailable if passed explicitly |
| No way to run without a network / no sample data | `--demo` mode on a real captured snapshot (`data/sample_snapshot.csv`) |
| `nsepython` cell (RELIANCE ₹1,489.70 via NSE's own API) | Not carried over: it is a second data source for one price, and the Yahoo path already covers it |

## What the originals recorded

The notebooks' saved outputs (May–Oct 2025) show the dashboard did work
once. The 5-stock table read RELIANCE ₹1,486.90 (+0.19%), HDFCBANK
₹1,003.55 (+0.06%), INFY ₹1,500.20 (−0.29%), TCS ₹3,057.90 (−0.88%),
ICICIBANK ₹1,363.10 (−1.05%); the full-board run topped out at ASIANPAINT
₹2,518.80 (+0.31%) with TATAMOTORS already a NaN row. The 4-symbol screener
(May 2025) recorded RELIANCE ₹1,420.40, TCS ₹3,492.20, INFY ₹1,568.00,
NIFTY 50 ₹24,797.65; the spot fetcher recorded RELIANCE ₹1,420.20. Several
prices look very different today (RELIANCE ₹1,341.60, HDFCBANK ₹862.10)
because of splits/bonus issues since 2025, not data errors.

## Structure

```
dashboard.py                  # CLI entry point — the one polling loop
src/
  symbols.py                  # NIFTY 50 list, watchlist, delisted notes
  fetcher.py                  # yfinance fetching, fallbacks, retry
  render.py                   # terminal table + summary (tabulate grid)
  demo.py                     # loads the bundled sample snapshot
notebooks/
  nse_market_dashboard.ipynb  # cleaned notebook (executed, live outputs)
data/
  sample_snapshot.csv         # real snapshot captured 2026-12-04 (for --demo)
results/
  live_run_2026-12-04.*       # captured live run: table, CSV, notes
```

## Limitations / what I'd do next

* The symbol list is a snapshot of the notebook's 2021-era constituents with
  the two corrections noted above — it is not a live index-membership feed.
  NIFTY 50 rebalances periodically; the list should be re-checked against
  the current index (e.g. NSE's published constituent list) before relying
  on it as "the NIFTY 50".
* Prices are delayed Yahoo quotes (15-minute delay rules vary), not a
  real-time feed — fine for a movers board, not for trading.
* No alerting (e.g. notify on a ±x% move) and no persistence beyond
  `--save` CSV appends; both would be small additions on top of
  `fetch_snapshot()`.
* Intraday bars only go back one day at 1-minute granularity on Yahoo's
  free tier, so there is no multi-day history here — a `--history` mode
  pulling daily bars would be the way to add it.
