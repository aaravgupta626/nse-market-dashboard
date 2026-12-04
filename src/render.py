"""Terminal rendering for the dashboard.

The second source notebook printed its screener with ``tabulate`` in grid
format; the same format is kept here so the output is recognisable, with a
one-line summary (index level, gainers/losers, top mover) above the table.
"""

from __future__ import annotations

import pandas as pd
from tabulate import tabulate

from .symbols import NIFTY_INDEX

#: Columns shown on the board, in order. ``Ticker``/``PrevClose``/``As Of``/
#: ``Status`` stay in the DataFrame (and in saved CSVs) but off the screen.
DISPLAY_COLUMNS = ["Symbol", "Price", "Change", "Change %", "Day High", "Day Low", "Volume"]


def _fmt_price(value) -> str:
    return f"₹{value:,.2f}" if pd.notna(value) else "-"


def _fmt_signed(value) -> str:
    if pd.isna(value):
        return "-"
    return f"{value:+,.2f}"


def _fmt_int(value) -> str:
    return f"{int(value):,}" if pd.notna(value) else "-"


def format_table(df: pd.DataFrame, top: int | None = None) -> str:
    """The movers table. ``top`` limits the rows shown (default: all)."""
    show = df.head(top) if top else df
    rows = []
    for _, row in show.iterrows():
        rows.append(
            [
                row["Symbol"],
                _fmt_price(row["Price"]),
                _fmt_signed(row["Change"]),
                _fmt_signed(row["Change %"]),
                _fmt_price(row["Day High"]),
                _fmt_price(row["Day Low"]),
                _fmt_int(row["Volume"]),
            ]
        )
    return tabulate(
        rows,
        headers=["Symbol", "Price (₹)", "Change (₹)", "Change %", "Day High", "Day Low", "Volume"],
        tablefmt="grid",
        stralign="right",
    )


def format_summary(df: pd.DataFrame) -> list[str]:
    """One-line summary lines: index level, breadth, top gainer/loser."""
    lines: list[str] = []
    ok = df[df["Status"] == "ok"]
    index_row = df[df["Ticker"] == NIFTY_INDEX]
    if not index_row.empty and pd.notna(index_row.iloc[0]["Price"]):
        row = index_row.iloc[0]
        lines.append(
            f"NIFTY 50: ₹{row['Price']:,.2f} "
            f"({row['Change']:+,.2f}, {row['Change %']:+.2f}% vs prev close)"
        )
    gainers = int((ok["Change %"] > 0).sum())
    losers = int((ok["Change %"] < 0).sum())
    flat = int((ok["Change %"] == 0).sum())
    lines.append(
        f"Breadth: {gainers} up / {losers} down / {flat} flat "
        f"({len(ok)} symbols quoted)"
    )
    if not ok.empty:
        top = ok.iloc[0]
        bottom = ok.iloc[-1]
        lines.append(
            f"Top gainer: {top['Symbol']} {top['Change %']:+.2f}%  |  "
            f"Top loser: {bottom['Symbol']} {bottom['Change %']:+.2f}%"
        )
    missing = df[df["Status"] != "ok"]
    for _, row in missing.iterrows():
        lines.append(f"Note: {row['Symbol']} - {row['Status']}")
    return lines
