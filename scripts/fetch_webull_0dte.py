"""Save Webull one-minute bars of same-day-expiry (0 DTE) contracts, for the 0 DTE vs 1 DTE test.

The engine records only next-day (1 DTE) contracts, so 0 DTE bars exist nowhere on disk. Webull drops a contract
once it expires, so this must run on the expiry day itself. Strikes cover the day's low-to-high range of each ticker
plus a margin. Optionally takes a few paired 0 DTE / 1 DTE ATM snapshots to compare live spreads.
Read-only market data, no orders. Writes to data/webull-0dte/YYYY-MM-DD/ (never the engine's data/webull folder).

Usage: .venv/bin/python scripts/fetch_webull_0dte.py 2026-12-01 [--snapshots 5]
"""
import argparse
import json
import math
import os
import sys
import time
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scalpcity.config import TICKERS
from scalpcity.contracts import atm_strike, next_trading_day, occ_symbol
from scalpcity.recorder import MAX_BARS, OPTION_BATCH, bar_day
from scalpcity.types import ET
from scalpcity.webull_client import WebullClient

from run_live import load_env

MARGIN = 2  # strikes beyond the day's range


def day_range(root: str, day: date, ticker: str) -> tuple[float, float]:
    lows, highs = [], []
    with open(os.path.join(root, day.isoformat(), f"stock-{ticker}.live.jsonl")) as handle:
        for line in handle:
            row = json.loads(line)
            lows.append(row["low"])
            highs.append(row["high"])
    return min(lows), max(highs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("day")
    ap.add_argument("--src", default="data/webull")
    ap.add_argument("--out", default="data/webull-0dte")
    ap.add_argument("--snapshots", type=int, default=0)
    ap.add_argument("--next-day", action="store_true",
                    help="fetch the next-day (1 DTE) expiry instead, into a 1dte/ subfolder, for a like-for-like bar model")
    args = ap.parse_args()
    day = date.fromisoformat(args.day)
    load_env()
    client = WebullClient.from_env(os.environ)
    client.min_interval = 1.0   # the live engine shares the rate limit
    out_dir = os.path.join(args.out, day.isoformat(), "1dte" if args.next_day else "")
    expiry = next_trading_day(day) if args.next_day else day
    os.makedirs(out_dir, exist_ok=True)

    names = []
    for t in TICKERS:
        lo, hi = day_range(args.src, day, t)
        for k in range(math.floor(lo) - MARGIN, math.ceil(hi) + MARGIN + 1):
            for right in ("CALL", "PUT"):
                names.append(occ_symbol(t, expiry, right, float(k)))
    saved = {}
    for i in range(0, len(names), OPTION_BATCH):
        batch = names[i:i + OPTION_BATCH]
        got = client.option_bars_raw(batch, MAX_BARS)
        for c in batch:
            rows = [r for r in got.get(c, []) if bar_day(r) == day]
            saved[c] = len(rows)
            if rows:
                with open(os.path.join(out_dir, f"option-{c}.json"), "w") as handle:
                    json.dump(rows, handle)
    with open(os.path.join(out_dir, "fetch.json"), "w") as handle:
        json.dump({"fetched_at": datetime.now(ET).isoformat(), "bars": saved}, handle, indent=1)
    print(f"{day}: {sum(1 for v in saved.values() if v)} of {len(saved)} contracts have bars", flush=True)

    # paired spreads: ATM 0 DTE vs ATM 1 DTE at the same moment
    if args.snapshots:
        path = os.path.join(out_dir, "paired-snapshots.jsonl")
        for n in range(args.snapshots):
            pairs = []
            for t in TICKERS:
                bars = client.stock_bars_raw(t, 3)
                px = float(max(bars, key=lambda r: r["time"])["close"])
                k = atm_strike(px)
                for exp in (day, next_trading_day(day)):
                    for right in ("CALL", "PUT"):
                        pairs.append(occ_symbol(t, exp, right, k))
            snaps = []
            for i in range(0, len(pairs), OPTION_BATCH):
                snaps += client.option_snapshots_raw(pairs[i:i + OPTION_BATCH])
            with open(path, "a") as handle:
                handle.write(json.dumps({"at": datetime.now(ET).isoformat(), "snapshots": snaps}) + "\n")
            print(f"snapshot {n + 1}/{args.snapshots}: {len(snaps)} rows", flush=True)
            if n + 1 < args.snapshots:
                time.sleep(60)


if __name__ == "__main__":
    main()
