"""0 DTE vs 1 DTE on the new-code engine: the same Webull day replayed twice, only the expiry changed.

Entries and exits are decided on the underlying (ATR stop/trail on bar closes), so both runs take the same signals;
what changes is the option bought and its price path. Both runs use the same fill model so the comparison is fair:
bid/ask = option one-minute bar close -/+ a per-ticker, per-expiry half-spread measured from paired Webull snapshots
(data/webull-0dte/DAY/paired-snapshots.jsonl). Option bars: data/webull-0dte/DAY/ (0 DTE) and .../1dte/ (1 DTE).
As an anchor, the 1 DTE run is also priced from the real recorded bid/ask (SnapshotQuoteSource).

Runs per expiry: live settings (engine-wide $800 cap) and cap off (isolates the payoff change from cap timing),
plus a 0 DTE run with the 1 DTE half-spread (separates the gamma/theta effect from the spread effect).

Usage: .venv/bin/python backtest/dte_compare.py 2026-12-01
Writes reports/dte-compare/DAY/{results.txt, trades.csv, params.json, <run>/ event logs}.
"""
import argparse
import csv
import json
import os
import statistics
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity import engine as engine_mod
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.contracts import next_trading_day, underlying_of
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import BarQuoteSource, SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET

from replay_webull import stock_bars, trades, wb_time


def load_option_bars(folder: str) -> dict:
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        if name.startswith("option-") and name.endswith(".json"):
            rows = json.load(open(os.path.join(folder, name)))
            out[name[7:-5]] = sorted((wb_time(r["time"]), float(r["close"])) for r in rows)
    return out


def measured_half_spreads(path: str, day: date) -> dict:
    """{(ticker, 'dte0'|'dte1'): median half-spread} from the paired snapshots."""
    nxt = f"{next_trading_day(day):%y%m%d}"
    cur = f"{day:%y%m%d}"
    halves: dict = {}
    for line in open(path):
        for s in json.loads(line).get("snapshots", []):
            try:
                bid, ask = float(s["bid"]), float(s["ask"])
            except (KeyError, TypeError, ValueError):
                continue
            if bid <= 0 or ask <= 0:
                continue
            sym = s["symbol"]
            tag = "dte0" if cur in sym else "dte1" if nxt in sym else None
            if tag:
                halves.setdefault((underlying_of(sym), tag), []).append((ask - bid) / 2)
    return {k: round(statistics.median(v), 4) for k, v in halves.items()}


def run(day, bars, quotes, settings, out_dir, same_day: bool):
    os.makedirs(out_dir, exist_ok=True)
    original = engine_mod.next_trading_day
    if same_day:
        engine_mod.next_trading_day = lambda d: d
    try:
        log = EventLog(out_dir, "replay")
        engine = Engine(settings, log, ModeledBroker(), quotes)
        run_replay(engine, ReplayFeed(bars), day)
    finally:
        engine_mod.next_trading_day = original
    events = log.read(day)
    blocked = {}
    for e in events:
        if e.get("kind") == "order_rejected":
            code = e.get("reason_code")
            if code in ("NO_QUOTE", "WIDE_SPREAD", "BAD_QUOTE", "CASH_LIMIT", "LOSS_ROOM", "ENGINE_DAILY_LOSS"):
                blocked[code] = blocked.get(code, 0) + 1
    return trades(events), blocked


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("day")
    ap.add_argument("--root", default="data/webull")
    ap.add_argument("--zroot", default="data/webull-0dte")
    args = ap.parse_args()
    day = date.fromisoformat(args.day)
    out = os.path.join("reports", "dte-compare", args.day)
    os.makedirs(out, exist_ok=True)

    recorded = sorted(d for d in os.listdir(args.root) if d <= args.day)
    bars = {t: [b for d in recorded[-3:] for b in stock_bars(args.root, t, d)] for t in TICKERS}
    zdir = os.path.join(args.zroot, args.day)
    opt0 = load_option_bars(zdir)
    opt1 = load_option_bars(os.path.join(zdir, "1dte"))
    hs = measured_half_spreads(os.path.join(zdir, "paired-snapshots.jsonl"), day)
    snap_times = [json.loads(l)["at"][11:16] for l in open(os.path.join(zdir, "paired-snapshots.jsonl"))]
    snap_times = f"{len(snap_times)} taken {snap_times[0]}-{snap_times[-1]} ET" if snap_times else "none"
    hs0 = {t: hs[(t, "dte0")] for t in TICKERS if (t, "dte0") in hs}
    hs1 = {t: hs[(t, "dte1")] for t in TICKERS if (t, "dte1") in hs}

    def src(opt, half):
        return BarQuoteSource(lambda c, ts: opt.get(c, []), half)

    live = Settings(daily_loss=800.0)
    nocap = Settings(daily_loss=1e9)
    runs = [
        ("1dte_bars_cap", src(opt1, hs1), live, False),
        ("0dte_bars_cap", src(opt0, hs0), live, True),
        ("1dte_bars_nocap", src(opt1, hs1), nocap, False),
        ("0dte_bars_nocap", src(opt0, hs0), nocap, True),
        ("0dte_bars_nocap_1dte_spread", src(opt0, hs1), nocap, True),
        ("1dte_realquotes_cap", SnapshotQuoteSource(args.root), live, False),
    ]
    results = {}
    for name, q, s, same in runs:
        results[name] = run(day, bars, q, s, os.path.join(out, name), same)

    lines = []
    p = lambda *a: lines.append(" ".join(str(x) for x in a))
    p(f"0 DTE vs 1 DTE, new-code engine, {args.day}. Webull data only.")
    p(f"Fill model (bar runs): option 1-min bar close -/+ half-spread; buy at ask, sell at bid.")
    p(f"Measured half-spreads (median of paired 0/1 DTE ATM snapshots, {snap_times}):")
    p(f"  1 DTE {hs1}   0 DTE {hs0}")
    p(f"Option bars on hand: 0 DTE {len(opt0)} contracts, 1 DTE {len(opt1)} contracts")
    p()
    p(f"{'run':30} {'trades':>6} {'P&L':>9} {'wins':>5} {'avg':>8}  blocked")
    for name, (tr, blocked) in results.items():
        closed = [t for t in tr if t["pnl"] is not None]
        pnl = sum(t["pnl"] for t in closed)
        wins = sum(1 for t in closed if t["pnl"] > 0)
        avg = pnl / len(closed) if closed else 0.0
        p(f"{name:30} {len(closed):>6} {pnl:>+9.0f} {wins:>5} {avg:>+8.1f}  {blocked or ''}")
    p()
    p("Per trade, cap off (same signals; 0 DTE vs 1 DTE contract):")
    a, b = results["1dte_bars_nocap"][0], results["0dte_bars_nocap"][0]
    p(f"{'bot':10} {'entry-exit':12} {'1DTE contract':22} {'in/out':12} {'P&L':>7} | {'0DTE contract':22} {'in/out':12} {'P&L':>7}")
    rows = []
    for t1 in a:
        t0 = next((x for x in b if x["bot"] == t1["bot"] and x["entry"] == t1["entry"]), None)
        rows.append((t1, t0))
        p(f"{t1['bot']:10} {t1['entry']}-{t1.get('exit', '--:--'):6} {t1['contract']:22} "
          f"{str(t1['in_px']) + '/' + str(t1.get('out_px')):12} {t1['pnl'] if t1['pnl'] is not None else 'open':>7} | "
          + (f"{t0['contract']:22} {str(t0['in_px']) + '/' + str(t0.get('out_px')):12} "
             f"{t0['pnl'] if t0['pnl'] is not None else 'open':>7}" if t0 else "not taken"))
    for t0 in b:
        if not any(x["bot"] == t0["bot"] and x["entry"] == t0["entry"] for x in a):
            p(f"{t0['bot']:10} {t0['entry']}-{t0.get('exit', '--:--'):6} {'not taken on 1 DTE':22} {'':12} {'':>7} | "
              f"{t0['contract']:22} {str(t0['in_px']) + '/' + str(t0.get('out_px')):12} {t0['pnl']:>7}")
    p()
    p("Caveat: one day. Spreads measured in the afternoon, entries are before 11:00 ET. Not evidence of an edge either way.")

    with open(os.path.join(out, "results.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, "trades.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["run", "bot", "entry", "exit", "contract", "in_px", "out_px", "pnl"])
        for name, (tr, _) in results.items():
            for t in tr:
                w.writerow([name, t["bot"], t["entry"], t.get("exit"), t["contract"], t["in_px"], t.get("out_px"), t["pnl"]])
    with open(os.path.join(out, "params.json"), "w") as fh:
        json.dump({"day": args.day, "half_spread_1dte": hs1, "half_spread_0dte": hs0,
                   "warmup_days": recorded[-3:-1], "runs": [r[0] for r in runs],
                   "generated_at": datetime.now(ET).isoformat()}, fh, indent=1)
    print("\n".join(lines))
    print(f"\nwritten: {out}/results.txt")


if __name__ == "__main__":
    main()
