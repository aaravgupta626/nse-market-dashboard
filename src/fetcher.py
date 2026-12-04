"""Live price fetching via yfinance.

What actually works (verified 2026-12-04, yfinance 1.8.0, from this machine)
------------------------------------------------------------------------
* ``Ticker.history(period="1d", interval="1m")`` — the last 1-minute bar's
  close is the last traded price; the day's bars give high/low/volume.
  This is the call the second and third source notebooks already used, and
  it still works.
* ``yf.download(tickers, period="1d", interval="1m", group_by="ticker")`` —
  the same data for a whole board in one request. Used for the default
  47-stock snapshot.
* ``Ticker.history(period="5d", interval="1d")`` — daily closes, from which
  the previous trading day's close is taken so "Change %" is the real
  day-on-day move.

What does NOT work — and why the original dashboard showed all-None prices
------------------------------------------------------------------------
* ``Ticker.fast_info`` returns ``last_price=None`` / ``previous_close=None``
  / ``market_cap=None`` for every NSE ticker tested (``^NSEI``,
  ``RELIANCE.NS``, ``TCS.NS``). The original's third loop built its whole
  table — price, change, market cap — from ``fast_info`` and therefore
  printed a 15-row table of ``None``. ``fast_info`` is not used anywhere in
  this repo; the market-cap column it fed is dropped (it was never real).
* ``Ticker.info["currentPrice"]`` (the first notebook cell's approach) is a
  separate heavyweight quote-summary request per ticker; it worked in 2025
  but is slow, rate-limited, and unnecessary now that ``history()`` gives
  the same price from the bulk download.

Change % — a real fix, not just a reformat
------------------------------------------
The original's first two loops computed "Change %" against the *previous
1-minute bar* (``iloc[-2]``), i.e. a 1-minute move mislabelled as the day's
move. Here Change % is always last price vs the previous trading day's
close, taken from the daily bars.

Rate limits
-----------
Yahoo rate-limits aggressively from shared IPs: this machine saw HTTP 429
from the chart API and curl timeouts during the build. Polling 47 symbols
every 1–2 seconds — as the original's loops did — is exactly what gets a
client throttled. The dashboard therefore defaults to a 60-second refresh,
warns below 30 seconds, fetches the whole board in one bulk request per
refresh, and retries a failed refresh once after a short backoff instead
of hammering the API.
"""

from __future__ import annotations

import time

import pandas as pd
import yfinance as yf

from .symbols import DELISTED, NIFTY_INDEX, display_name

#: How long to wait before retrying one failed bulk fetch.
RETRY_BACKOFF_SECONDS = 5


def _prev_close_from_daily(daily: pd.DataFrame) -> float | None:
    """Previous trading day's close from a daily-bars frame.

    ``daily`` holds up to 5 daily bars; the last bar is today's close and
    the one before it is the previous close. Returns None when there are
    fewer than two daily bars.
    """
    closes = daily["Close"].dropna()
    if len(closes) < 2:
        return None
    return float(closes.iloc[-2])


def _rows_from_intraday(
    intraday: pd.DataFrame, prev_closes: dict
) -> list[dict]:
    """Build one snapshot row per symbol from a bulk intraday frame."""
    rows = []
    for symbol, frame in intraday.items():
        frame = frame.dropna(subset=["Close"])
        if frame.empty:
            rows.append(_unavailable_row(symbol, "no intraday bars returned"))
            continue
        last = frame.iloc[-1]
        prev_close = prev_closes.get(symbol)
        price = float(last["Close"])
        change = price - prev_close if prev_close else None
        pct = (change / prev_close * 100) if (prev_close and change is not None) else None
        # Yahoo reports zero volume for the index itself; show it as missing.
        volume = int(frame["Volume"].sum()) if "Volume" in frame else None
        if symbol == NIFTY_INDEX:
            volume = None
        rows.append(
            {
                "Symbol": display_name(symbol),
                "Ticker": symbol,
                "Price": round(price, 2),
                "PrevClose": round(prev_close, 2) if prev_close else None,
                "Change": round(change, 2) if change is not None else None,
                "Change %": round(pct, 2) if pct is not None else None,
                "Day High": round(float(frame["High"].max()), 2),
                "Day Low": round(float(frame["Low"].min()), 2),
                "Volume": volume,
                "As Of": frame.index[-1],
                "Status": "ok",
            }
        )
    return rows


def _unavailable_row(symbol: str, reason: str) -> dict:
    return {
        "Symbol": display_name(symbol),
        "Ticker": symbol,
        "Price": None,
        "PrevClose": None,
        "Change": None,
        "Change %": None,
        "Day High": None,
        "Day Low": None,
        "Volume": None,
        "As Of": None,
        "Status": f"unavailable: {reason}",
    }


def _fetch_bulk(symbols: list, interval: str) -> tuple[dict, dict]:
    """One bulk intraday download + one bulk daily download.

    Returns ``(intraday_frames, prev_closes)`` keyed by ticker. Symbols
    missing from either download are simply absent from the dicts; the
    caller fills them in via the per-ticker fallback.
    """
    intraday = yf.download(
        symbols,
        period="1d",
        interval=interval,
        group_by="ticker",
        progress=False,
        auto_adjust=False,
    )
    intraday_frames: dict = {}
    if not intraday.empty:
        if len(symbols) == 1:
            intraday_frames[symbols[0]] = intraday
        else:
            for symbol in symbols:
                try:
                    intraday_frames[symbol] = intraday[symbol]
                except KeyError:
                    continue

    daily = yf.download(
        symbols,
        period="5d",
        interval="1d",
        group_by="ticker",
        progress=False,
        auto_adjust=False,
    )
    prev_closes: dict = {}
    if not daily.empty:
        if len(symbols) == 1:
            prev_closes[symbols[0]] = _prev_close_from_daily(daily)
        else:
            for symbol in symbols:
                try:
                    prev_closes[symbol] = _prev_close_from_daily(daily[symbol])
                except KeyError:
                    continue
    return intraday_frames, prev_closes


def _fetch_one(symbol: str, interval: str) -> tuple[pd.DataFrame | None, float | None]:
    """Per-ticker fallback for symbols the bulk download missed."""
    try:
        ticker = yf.Ticker(symbol)
        intraday = ticker.history(period="1d", interval=interval, auto_adjust=False)
        daily = ticker.history(period="5d", interval="1d", auto_adjust=False)
        prev_close = _prev_close_from_daily(daily) if not daily.empty else None
        return (intraday if not intraday.empty else None), prev_close
    except Exception:
        return None, None


def fetch_snapshot(symbols: list, interval: str = "1m") -> pd.DataFrame:
    """Fetch one snapshot of ``symbols`` as a DataFrame, sorted by Change %.

    Never raises for a bad symbol: tickers Yahoo cannot serve get a row
    with ``Status`` explaining why, so one delisted constituent cannot take
    the whole board down (the original crashed or printed NaN rows instead).
    Raises only if *every* symbol fails, i.e. the network/API itself is down.
    """
    symbols = list(dict.fromkeys(symbols))  # dedupe, keep order
    intraday_frames, prev_closes = {}, {}
    last_error: Exception | None = None
    for _attempt in range(2):
        try:
            intraday_frames, prev_closes = _fetch_bulk(symbols, interval)
            break
        except Exception as exc:  # network blip / rate limit: one retry
            last_error = exc
            time.sleep(RETRY_BACKOFF_SECONDS)

    rows: list[dict] = []
    for symbol in symbols:
        frame = intraday_frames.get(symbol)
        if frame is not None and not frame.dropna(subset=["Close"]).empty:
            rows.extend(
                _rows_from_intraday({symbol: frame}, prev_closes)
            )
            continue
        # Bulk missed this symbol: try it alone before giving up on it.
        single, single_prev = _fetch_one(symbol, interval)
        if single is not None:
            prev = prev_closes.get(symbol, single_prev)
            rows.extend(_rows_from_intraday({symbol: single}, {symbol: prev}))
            continue
        reason = DELISTED.get(symbol, "no data returned by Yahoo Finance")
        rows.append(_unavailable_row(symbol, reason))

    df = pd.DataFrame(rows)
    if df["Status"].eq("ok").sum() == 0:
        raise RuntimeError(
            "no prices could be fetched for any symbol "
            f"(last error: {last_error!r}). Yahoo Finance may be rate-limiting "
            "this network — wait a few minutes and retry, or run with --demo."
        )
    return df.sort_values(
        "Change %", ascending=False, na_position="last"
    ).reset_index(drop=True)


def get_spot_price(symbol: str) -> float | None:
    """Last traded price for one symbol (the third source notebook's helper,
    fixed: it used ``data['Close'][-1]``, positional indexing on a Series,
    which pandas now warns about). Returns None when unavailable."""
    try:
        data = yf.Ticker(symbol).history(period="1d", interval="1m")
        if data.empty:
            return None
        return round(float(data["Close"].iloc[-1]), 2)
    except Exception:
        return None
