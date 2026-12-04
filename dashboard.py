#!/usr/bin/env python3
"""Live NSE market dashboard - one polling loop for the whole board.

Rebuilt from three near-identical 2021 notebooks (a NIFTY 50 dashboard, a
4-symbol screener, and a single-stock spot-price fetcher) that each ran
their own infinite ``while True`` refresh loop. This is the one loop that
replaces all three.

Usage:
    python dashboard.py                      # NIFTY 50 board, refresh every 60 s until Ctrl+C
    python dashboard.py --once               # a single snapshot, then exit
    python dashboard.py --iterations 3 --interval 30
    python dashboard.py --preset watchlist --interval 10 --iterations 6
    python dashboard.py --symbols RELIANCE.NS,TCS.NS,^NSEI --once
    python dashboard.py --demo               # bundled sample snapshot, no network
    python dashboard.py --once --save results/snapshot.csv

Stop conditions: ``--once`` (1 iteration), ``--iterations N``, or
``--max-minutes M``. Without any of those the loop runs until Ctrl+C,
which is caught and exits cleanly with a summary line.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src import default_symbols, fetch_snapshot, format_summary, format_table, load_sample  # noqa: E402
from src.symbols import WATCHLIST  # noqa: E402

#: Refreshing faster than this with a full 47-stock board is what gets a
#: client rate-limited by Yahoo (HTTP 429). The original loops polled
#: every 1–2 seconds; don't do that.
MIN_SANE_INTERVAL_SECONDS = 30


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Live NSE market dashboard (NIFTY 50 movers board)."
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--symbols",
        help="comma-separated Yahoo tickers, e.g. RELIANCE.NS,TCS.NS,^NSEI "
        "(overrides --preset)",
    )
    group.add_argument(
        "--preset",
        choices=["nifty50", "watchlist"],
        default="nifty50",
        help="symbol set to watch (default: nifty50)",
    )
    parser.add_argument(
        "--no-index",
        action="store_true",
        help="omit the ^NSEI index row from the nifty50 preset",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="seconds between refreshes (default: 60; below 30 warns)",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=0,
        help="stop after N refreshes (0 = run until Ctrl+C or --max-minutes)",
    )
    parser.add_argument(
        "--max-minutes",
        type=float,
        default=0,
        help="stop after M minutes (0 = no time limit)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="fetch a single snapshot and exit (same as --iterations 1)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=0,
        help="show only the top N movers (0 = show all)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="render the bundled sample snapshot instead of fetching live "
        "prices (no network use)",
    )
    parser.add_argument(
        "--save",
        type=Path,
        default=None,
        help="append each snapshot to this CSV file",
    )
    parser.add_argument(
        "--no-clear",
        action="store_true",
        help="don't clear the screen between refreshes",
    )
    return parser.parse_args(argv)


def resolve_symbols(args: argparse.Namespace) -> list:
    if args.symbols:
        return [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    if args.preset == "watchlist":
        return list(WATCHLIST)
    return default_symbols(include_index=not args.no_index)


def _clear_screen() -> None:
    sys.stdout.write("\033c")
    sys.stdout.flush()


def run(args: argparse.Namespace) -> int:
    if args.once:
        args.iterations = 1
    if args.interval < 1:
        print("error: --interval must be at least 1 second", file=sys.stderr)
        return 2
    if args.interval < MIN_SANE_INTERVAL_SECONDS and not args.demo:
        print(
            f"warning: refreshing every {args.interval}s with a full board "
            "risks Yahoo rate-limiting (HTTP 429); 60s is recommended.",
            file=sys.stderr,
        )

    symbols = resolve_symbols(args)
    started = time.monotonic()
    deadline = started + args.max_minutes * 60 if args.max_minutes else None
    iterations = 0
    fetched = 0

    try:
        while True:
            iterations += 1
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if args.demo:
                df = load_sample()
                source = "demo sample (captured 2026-12-04, see data/README.md)"
            else:
                df = fetch_snapshot(symbols)
                fetched += 1
                source = "live via yfinance"

            if iterations > 1 and not args.no_clear and sys.stdout.isatty():
                _clear_screen()
            print(f"NSE Market Dashboard - {stamp}  ({source})")
            for line in format_summary(df):
                print(line)
            print(format_table(df, top=args.top or None))
            print(f"Last updated: {stamp}")

            if args.save is not None:
                snapshot = df.copy()
                snapshot.insert(0, "Captured At", stamp)
                args.save.parent.mkdir(parents=True, exist_ok=True)
                snapshot.to_csv(
                    args.save,
                    mode="a",
                    header=not args.save.exists() or args.save.stat().st_size == 0,
                    index=False,
                )
                print(f"Snapshot appended to {args.save}")

            if args.iterations and iterations >= args.iterations:
                print(f"\nStopped after {iterations} refresh(es) (--iterations).")
                break
            if deadline and time.monotonic() >= deadline:
                print(f"\nStopped after {args.max_minutes:g} minute(s) (--max-minutes).")
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print(f"\nStopped by user after {iterations} refresh(es).")
    except RuntimeError as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    return run(parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
