# Data

## `sample_snapshot.csv`

A real NIFTY 50 snapshot captured from Yahoo Finance via yfinance 1.8.0 on
**2026-12-04 at 10:51 UTC (16:21 IST)**, just after the NSE close (15:30 IST),
so the prices are the day's closing prices. 48 rows: the 47 NIFTY 50 stocks
in `src/symbols.py` plus the `^NSEI` index row. Last 1-minute bar in the
capture: 2026-12-04 15:29 IST.

* NIFTY 50: ₹25,698.90 (+50.40, +0.20% vs prev close ₹25,648.50)
* Breadth: 22 up / 26 down / 0 flat
* Top gainer: HCLTECH ₹1,438.80 (+4.37%); top loser: ULTRACEMCO ₹11,869.00 (−2.90%)

These are genuine captured prices, not fabricated demo data — the file is
the output of `python dashboard.py --once` from the build, with only the
`Captured At` column removed. It exists so `--demo` can show the dashboard
working when Yahoo is rate-limiting the network (HTTP 429 from shared IPs
is common). Re-capture a fresh one any time with:

```bash
python dashboard.py --once --save results/snapshot.csv
```

then drop the `Captured At` column into `sample_snapshot.csv`.

No other data files are needed: live mode fetches everything from Yahoo
Finance at run time, and nothing is stored except snapshots the user
explicitly saves with `--save`.
