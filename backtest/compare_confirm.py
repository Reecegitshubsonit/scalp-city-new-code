#!/usr/bin/env python
"""Compare the CONFIRM engine (port 8012, entry_confirm_bars=1) with the Scalp City engine (port 8011).

Pairs the two engines' live event logs on (day, bot, signal minute) and reports what the one-bar wait did
to the entry, then to the trade.

Both engines place real Webull sandbox orders, on separate paper accounts, so the entry rule is the only
difference between them and the P&L comparison is apples to apples. The one thing to watch is the fill
source: WebullPaperBroker falls back to ModeledBroker when the sandbox refuses an order, so a run with
modeled fills on one side only is contaminated. This script counts them.

    ./backtest/compare_confirm.py [--days N]
"""
import argparse
import glob
import json
import os
from collections import defaultdict

BASE = os.path.expanduser("~/scalp-city-ema5/logs-ema5")
CONFIRM = os.path.expanduser("~/scalp-city-confirm/logs-confirm")


def read(dirname):
    """day -> {"signals": [(minute, bot, text)], "entries": {(bot, minute)}, "closed": [(bot, minute, pnl)]}"""
    out = defaultdict(lambda: {"signals": [], "entries": set(), "closed": [], "sources": defaultdict(int)})
    for path in sorted(glob.glob(os.path.join(dirname, "*-live.jsonl"))):
        day = os.path.basename(path)[:10]
        for line in open(path):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            minute, bot, kind = row.get("time", "")[11:16], row.get("bot"), row.get("kind")
            if row.get("fill_source"):
                out[day]["sources"][row["fill_source"]] += 1
            if kind == "trade_closed" and row.get("pnl") is not None:
                out[day]["closed"].append((bot, minute, float(row["pnl"])))
            elif row.get("reason_code") == "SIGNAL":
                out[day]["entries"].add((bot, minute))
                out[day]["signals"].append((minute, bot, row.get("reason_text", "")))
            elif row.get("reason_code") == "AWAIT_CONFIRM":
                out[day]["signals"].append((minute, bot, row.get("reason_text", "")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0, help="only the most recent N days")
    args = ap.parse_args()
    base, conf = read(BASE), read(CONFIRM)
    days = sorted(set(base) & set(conf))
    if args.days:
        days = days[-args.days:]
    if not days:
        print("No day is covered by both engines yet. The confirm engine starts trading the morning after it was installed.")
        return
    print(f"{'day':12s} {'8011 trades':>11s} {'8012 trades':>11s} {'8011 P&L':>10s} {'8012 P&L':>10s}")
    tb = tc = nb = nc = 0
    for day in days:
        pb = sum(p for _, _, p in base[day]["closed"])
        pc = sum(p for _, _, p in conf[day]["closed"])
        print(f"{day:12s} {len(base[day]['closed']):11d} {len(conf[day]['closed']):11d} {pb:+10.0f} {pc:+10.0f}")
        tb += pb; tc += pc; nb += len(base[day]["closed"]); nc += len(conf[day]["closed"])
    print(f"{'TOTAL':12s} {nb:11d} {nc:11d} {tb:+10.0f} {tc:+10.0f}")
    print("\nEntries taken by one engine and not the other, by (bot, minute):")
    only_b = sum(len(base[d]["entries"] - conf[d]["entries"]) for d in days)
    only_c = sum(len(conf[d]["entries"] - base[d]["entries"]) for d in days)
    print(f"  8011 only: {only_b}    8012 only: {only_c}    (a one-bar shift puts most entries in 8012-only)")
    sb = defaultdict(int); sc = defaultdict(int)
    for d in days:
        for k, n in base[d]["sources"].items():
            sb[k] += n
        for k, n in conf[d]["sources"].items():
            sc[k] += n
    print(f"\nFill sources -- 8011: {dict(sb) or 'none recorded'}    8012: {dict(sc) or 'none recorded'}")
    if sc.get("modeled") and not sb.get("modeled"):
        print("  WARNING: the confirm engine filled from the model and 8011 did not. Check that DEA73GHB accepts orders.")


if __name__ == "__main__":
    main()
