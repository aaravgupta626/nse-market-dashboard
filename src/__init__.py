"""NSE market dashboard: a live NIFTY 50 movers board in the terminal."""

from .demo import load_sample
from .fetcher import fetch_snapshot, get_spot_price
from .render import format_summary, format_table
from .symbols import WATCHLIST, default_symbols

__all__ = [
    "WATCHLIST",
    "default_symbols",
    "fetch_snapshot",
    "format_summary",
    "format_table",
    "get_spot_price",
    "load_sample",
]
