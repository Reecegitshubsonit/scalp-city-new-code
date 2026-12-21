"""Does a 0.5 ATR stop with a 1.5 ATR target beat the live 1.0/2.0 on the new-code engine?

Replays every recorded paper day of the NEW-CODE engine (~/scalp-city-ema5, port 8011, view 5175: 1 ATR stop plus
a 2 ATR fixed target, no trail, daily loss cap effectively off) through its own engine, priced from the real
bid/ask its recorder saved in data/webull-ema5/. All nine bots (vwap/ema50/range x QQQ/SPY/IWM) run every day.

Research only. Nothing in scalpcity/ is edited: each variant is just a different frozen Settings.

Variants (stop ATR / target ATR):
  baseline     1.0 / 2.0   exactly as the live engine runs.
  stop0.5_tgt1.5           the change asked for: half the stop, three quarters of the target.
  stop0.5_tgt2.0           tighter stop only, so the stop half of the change can be read on its own.
  stop1.0_tgt1.5           nearer target only, the other half.

Entries do not depend on the stop or the target, so the same signals fire in every variant and trades pair 1:1
by day/bot/entry time; only the exits differ. The paired table reports that matched comparison.

Usage: ~/scalp-city/.venv/bin/python backtest/stop_target_sweep.py --out reports/stop-target-2026-12-20
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time as _time
from datetime import date, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET
from replay_webull import stock_bars, trades as pair_trades

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0   # run_newcode.sh: --daily-loss 1000000, so the cap never binds on this engine

VARIANTS = {
    "baseline": (1.0, 2.0),
    "stop0.5_tgt1.5": (0.5, 1.5),
    "stop0.5_tgt2.0": (0.5, 2.0),
    "stop1.0_tgt1.5": (1.0, 1.5),
}


def run_variant(name, stop_atr, target_atr, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    settings = Settings(daily_loss=DAILY_LOSS, stop_atr=stop_atr, target_atr=target_atr)
    for day in days:
        i = all_days.index(day)
        use = all_days[max(0, i - 2): i + 1]   # two prior recorded days warm up the indicators
        bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
        log = EventLog(logdir, "replay")
        eng = Engine(settings, log, ModeledBroker(), quotes)
        run_replay(eng, ReplayFeed(bars), date.fromisoformat(day))
        evs = log.read(date.fromisoformat(day))
        for e in evs:
            if e.get("kind") == "order_rejected":
                blocked[e.get("reason_code")] = blocked.get(e.get("reason_code"), 0) + 1
        last_exit, qty_acc, meta = {}, {}, []
        for e in evs:
            b, code = e.get("bot"), str(e.get("reason_code", ""))
            if e.get("kind") == "state_change" and code.startswith("EXIT_") and code != "EXIT_RETRY":
                last_exit[b] = code[5:]
            elif e.get("kind") == "fill" and code == "ENTRY_FILL":
                qty_acc[b] = qty_acc.get(b, 0) + (e.get("qty") or 0)
            elif e.get("kind") == "trade_closed":
                meta.append((last_exit.pop(b, ""), qty_acc.pop(b, None)))
        paired = pair_trades(evs)
        for k, t in enumerate(paired):
            reason, q = meta[k] if t["pnl"] is not None and k < len(meta) else ("", None)
            tk = t["bot"].split("-")[0]
            c = t.get("contract") or ""
            rows.append({"variant": name, "day": day, "bot": t["bot"], "ticker": tk,
                         "entry": t["entry"], "exit": t.get("exit"), "contract": c,
                         "side": "CALL" if len(c) > len(tk) + 6 and c[len(tk) + 6] == "C" else "PUT",
                         "qty": q, "in_px": t.get("in_px"), "out_px": t.get("out_px"),
                         "exit_reason": reason, "pnl": t["pnl"]})
    return rows, blocked, quotes.missing


def qqq_day_return(day):
    b = stock_bars(ROOT, "QQQ", day)
    b = [x for x in b if x.ts.astimezone(ET).date().isoformat() == day
         and time(9, 30) <= x.ts.astimezone(ET).time() < time(16, 0)]
    return (b[-1].close / b[0].open - 1) if b else 0.0


def summarize(name, rows, blocked, days, updown, base_count):
    closed = [r for r in rows if r["pnl"] is not None]
    n = len(closed)
    tot = sum(r["pnl"] for r in closed)
    per = tot / n if n else 0.0
    daily = {d: sum(r["pnl"] for r in closed if r["day"] == d) for d in days}
    half = len(days) // 2
    h1 = [r for r in closed if r["day"] in days[:half]]
    h2 = [r for r in closed if r["day"] in days[half:]]
    up = [r for r in closed if updown[r["day"]] > 0]
    dn = [r for r in closed if updown[r["day"]] <= 0]
    avg = lambda xs: (sum(r["pnl"] for r in xs) / len(xs)) if xs else 0.0
    sd = statistics.pstdev([r["pnl"] for r in closed]) if n > 1 else 0.0
    t = per / (sd / n ** 0.5) if sd else 0.0
    wins = [r["pnl"] for r in closed if r["pnl"] > 0]
    losses = [r["pnl"] for r in closed if r["pnl"] <= 0]
    by_reason = {}
    for r in closed:
        k = r["exit_reason"] or "?"
        c, s = by_reason.get(k, (0, 0.0))
        by_reason[k] = (c + 1, s + r["pnl"])
    by_bot = {}
    for b in sorted({r["bot"] for r in closed}):
        bb = [r["pnl"] for r in closed if r["bot"] == b]
        by_bot[b] = {"trades": len(bb), "net": round(sum(bb)), "per_trade": round(sum(bb) / len(bb), 1)}
    by_side = {}
    for side in ("CALL", "PUT"):
        ss = [r["pnl"] for r in closed if r["side"] == side]
        by_side[side] = {"trades": len(ss), "per_trade": round(sum(ss) / len(ss), 1) if ss else 0.0}
    return {
        "variant": name, "trades": n, "trade_change": n - base_count if base_count is not None else 0,
        "net": round(tot), "per_trade": round(per, 1), "t": round(t, 2),
        "win_pct": round(100 * len(wins) / n, 1) if n else 0.0,
        "avg_win": round(sum(wins) / len(wins)) if wins else 0, "wins": len(wins),
        "avg_loss": round(sum(losses) / len(losses)) if losses else 0, "losses": len(losses),
        "half1_per_trade": round(avg(h1), 1), "half2_per_trade": round(avg(h2), 1),
        "up_days_per_trade": round(avg(up), 1), "up_trades": len(up),
        "down_days_per_trade": round(avg(dn), 1), "down_trades": len(dn),
        "worst_trade": round(min((r["pnl"] for r in closed), default=0)),
        "worst_day": round(min(daily.values(), default=0)), "best_day": round(max(daily.values(), default=0)),
        "losing_days": sum(1 for v in daily.values() if v < 0),
        "by_reason": {k: {"trades": c, "net": round(s)} for k, (c, s) in sorted(by_reason.items())},
        "by_bot": by_bot, "by_side": by_side,
        "blocked": blocked, "unpriced_open": sum(1 for r in rows if r["pnl"] is None),
    }


def paired_stats(all_rows, name, base="baseline"):
    """Same signal in both variants: key on day/bot/entry time, which the stop and target cannot change."""
    key = lambda r: (r["day"], r["bot"], r["entry"])
    a = {key(r): r for r in all_rows if r["variant"] == base and r["pnl"] is not None}
    b = {key(r): r for r in all_rows if r["variant"] == name and r["pnl"] is not None}
    both = sorted(set(a) & set(b))
    if not both:
        return {}
    diffs = [b[k]["pnl"] - a[k]["pnl"] for k in both]
    sd = statistics.pstdev(diffs) if len(diffs) > 1 else 0.0
    mean = sum(diffs) / len(diffs)
    return {"paired_trades": len(both), "base_only": len(set(a) - set(b)), "variant_only": len(set(b) - set(a)),
            "mean_diff_per_trade": round(mean, 1), "net_diff": round(sum(diffs)),
            "t_paired": round(mean / (sd / len(diffs) ** 0.5), 2) if sd else 0.0,
            "better": sum(1 for d in diffs if d > 0), "worse": sum(1 for d in diffs if d < 0),
            "same": sum(1 for d in diffs if d == 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/stop-target-2026-12-20")
    ap.add_argument("--only", default="")
    ap.add_argument("--last-day", default=None)
    args = ap.parse_args()
    all_days = sorted(d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)))
    last = args.last_day or (all_days[-2] if all_days[-1] == date.today().isoformat() else all_days[-1])
    days = [d for d in all_days if d <= last and os.path.exists(os.path.join(ROOT, d, "snapshots.jsonl"))]
    names = [n for n in VARIANTS if not args.only or n in args.only.split(",")]
    os.makedirs(args.out, exist_ok=True)
    updown = {d: qqq_day_return(d) for d in days}
    json.dump({"root": ROOT, "days": days, "variants": {k: {"stop_atr": v[0], "target_atr": v[1]} for k, v in VARIANTS.items()},
               "daily_loss": DAILY_LOSS,
               "settings_base": {k: str(v) for k, v in Settings(daily_loss=DAILY_LOSS).__dict__.items()},
               "qqq_day_return": updown}, open(os.path.join(args.out, "params.json"), "w"), indent=1)
    all_rows, sums, base_count = [], [], None
    for name in names:
        t0 = _time.time()
        stop_atr, target_atr = VARIANTS[name]
        rows, blocked, missing = run_variant(name, stop_atr, target_atr, days, all_days, args.out)
        all_rows += rows
        s = summarize(name, rows, blocked, days, updown, base_count)
        s["stop_atr"], s["target_atr"] = stop_atr, target_atr
        s["unpriced_contracts"] = len(missing)
        if name == "baseline":
            base_count = s["trades"]
            s["trade_change"] = 0
        sums.append(s)
        print(f"{name:18} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
              f"win {s['win_pct']:4.1f}% ({_time.time() - t0:.0f}s)", flush=True)
    for s in sums:
        if s["variant"] != "baseline":
            s["vs_baseline_paired"] = paired_stats(all_rows, s["variant"])
    with open(os.path.join(args.out, "trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    json.dump(sums, open(os.path.join(args.out, "summary.json"), "w"), indent=1)
    with open(os.path.join(args.out, "daily.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["day", "qqq_return_pct"] + names)
        for d in days:
            w.writerow([d, round(100 * updown[d], 2)] +
                       [round(sum(r["pnl"] for r in all_rows if r["variant"] == n and r["day"] == d
                                  and r["pnl"] is not None)) for n in names])
    print(f"written: {args.out}")


if __name__ == "__main__":
    main()
