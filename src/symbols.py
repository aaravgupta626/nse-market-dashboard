"""Symbol lists for the NSE market dashboard.

The NIFTY 50 list is the one from the original notebook (Oct 2025), with two
documented corrections:

* ``TCS.NS`` added - TCS is a NIFTY 50 heavyweight and appears in the
  notebook's own 5-stock table and in the fast_info loops, but was missing
  from the 47-ticker list in the dashboard cell. Its omission was plainly
  an oversight, not a choice.
* ``TATAMOTORS.NS`` removed - Yahoo Finance returns HTTP 404 for it
  ("Quote not found ... symbol may be delisted"). Tata Motors demerged in
  late 2025; the old ticker no longer resolves. It is kept out of the
  default list rather than shipped as a permanently dead row. Passing it
  explicitly via ``--symbols`` still works: the fetcher reports it as
  unavailable instead of crashing.

Constituents change over time (index rebalances, demergers, delistings), so
this list is a snapshot, not a live index membership feed. ``--symbols``
overrides it entirely.
"""

# NIFTY 50 constituents as carried in the original notebook (".NS" = NSE on
# Yahoo Finance), minus delisted TATAMOTORS.NS, plus TCS.NS.
NIFTY_50 = [
    "ADANIENT.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "ASIANPAINT.NS",
    "AXISBANK.NS", "BAJAJ-AUTO.NS", "BAJFINANCE.NS", "BAJAJFINSV.NS",
    "BHARTIARTL.NS", "BPCL.NS", "BRITANNIA.NS", "CIPLA.NS",
    "COALINDIA.NS", "DIVISLAB.NS", "DRREDDY.NS", "EICHERMOT.NS",
    "GRASIM.NS", "HCLTECH.NS", "HDFCBANK.NS", "HEROMOTOCO.NS",
    "HINDALCO.NS", "HINDUNILVR.NS", "ICICIBANK.NS", "ITC.NS",
    "INDUSINDBK.NS", "INFY.NS", "JSWSTEEL.NS", "KOTAKBANK.NS",
    "LT.NS", "M&M.NS", "MARUTI.NS", "NESTLEIND.NS",
    "NTPC.NS", "ONGC.NS", "POWERGRID.NS", "RELIANCE.NS",
    "SBILIFE.NS", "SBIN.NS", "SUNPHARMA.NS", "TATACONSUM.NS",
    "TATASTEEL.NS", "TCS.NS", "TECHM.NS", "TITAN.NS",
    "ULTRACEMCO.NS", "UPL.NS", "WIPRO.NS",
]

#: The NIFTY 50 index itself (Yahoo ticker ``^NSEI``). Shown as the first
#: row of the default snapshot so the board has its benchmark on it.
NIFTY_INDEX = "^NSEI"

#: The 4-symbol screener from the second source notebook, with its sectors.
#: Small enough to poll every few seconds without hammering Yahoo.
WATCHLIST = {
    "RELIANCE.NS": "Energy",
    "TCS.NS": "IT",
    "INFY.NS": "IT",
    "^NSEI": "Index",
}

#: Tickers known to be dead on Yahoo, kept here so the reason is recorded
#: in one place instead of rediscovered from a 404 each time.
DELISTED = {
    "TATAMOTORS.NS": "delisted after the Tata Motors demerger (late 2025); "
                     "Yahoo returns HTTP 404 for this ticker",
}


def default_symbols(include_index: bool = True) -> list:
    """The default board: NIFTY 50 stocks, optionally headed by the index."""
    symbols = list(NIFTY_50)
    if include_index:
        symbols.insert(0, NIFTY_INDEX)
    return symbols


def display_name(symbol: str) -> str:
    """``RELIANCE.NS`` -> ``RELIANCE``; ``^NSEI`` -> ``NIFTY 50``."""
    if symbol == NIFTY_INDEX:
        return "NIFTY 50"
    return symbol[:-3] if symbol.endswith(".NS") else symbol
