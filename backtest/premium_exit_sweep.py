"""Does exiting on the option premium (+100% target, -50% stop) beat the ATR exits on the new-code engine?

Replays every recorded paper day of the NEW-CODE engine (~/scalp-city-ema5, port 8011, view 5175: 1 ATR stop plus
a 2 ATR fixed target on the UNDERLYING, no trail, daily loss cap effectively off) through its own engine, priced
from the real bid/ask its recorder saved in data/webull-ema5/.

The premium variants replace both underlying levels with levels on the option itself: sell when the premium is
2x what was paid (+100%), cut when it has halved (-50%). The 15:55 ET end-of-day flatten still applies, and
entries are untouched, so the same signals fire in every variant.

Which price the rule reads matters, so both readings are run:
  prem100_50_bid   the BID, i.e. what the position could actually be sold for. Realistic, and strictly harsher:
                   the spread is paid on the way in (filled at ask) and counted again on the way out.
  prem100_50_mid   the MID. Flatters the rule, but is the number a chart or a broker P&L column shows.

Variants:
  baseline         1.0 ATR stop / 2.0 ATR target, exactly as the live engine runs.
  prem100_50_bid   +100% / -50% of the entry premium, read on the bid.
  prem100_50_mid   +100% / -50% of the entry premium, read on the mid.
  atr0.5_1.5       0.5 ATR stop / 1.5 ATR target, carried over from reports/stop-target-2026-12-20 for context.

A bar with no recorded quote for the contract cannot be judged on premium, so the position is HELD through that
bar and the bar is counted (`no_quote_bars`). Falling back to the underlying ATR levels there was tried first and
is wrong: the ATR stop is usually already breached by then, so the first quote gap in a long hold fires a stale
stop and the rule under test never governs the exit (167 of 212 exits came out that way). A live engine would
still need some fallback; this run measures the premium rule itself.

Research only. Nothing in scalpcity/ is edited: the premium rule patches Bot._manage inside this process and is
restored afterwards.

Usage: ~/scalp-city/.venv/bin/python backtest/premium_exit_sweep.py --out reports/premium-exit-2026-12-20
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time as _time
from datetime import date, datetime, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity.bot import Bot, State
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET, Bar, OrderIntent
from replay_webull import stock_bars, trades as pair_trades

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0   # run_newcode.sh: --daily-loss 1000000, so the cap never binds on this engine

VARIANTS = {
    "baseline":       {"stop_atr": 1.0, "target_atr": 2.0},
    "prem100_50_bid": {"stop_atr": 1.0, "target_atr": 2.0, "premium": "bid", "take": 1.00, "cut": 0.50},
    "prem100_50_mid": {"stop_atr": 1.0, "target_atr": 2.0, "premium": "mid", "take": 1.00, "cut": 0.50},
    "atr0.5_1.5":     {"stop_atr": 0.5, "target_atr": 1.5},
}


class PremiumExit:
    """Replace Bot._manage's stop/target test with one on the option premium. Restores the original on exit."""

    def __init__(self, cfg: dict, quotes):
        self.cfg, self.quotes, self.saved = cfg, quotes, None
        self.counts = {"premium_bars": 0, "no_quote_bars": 0, "take": 0, "cut": 0}

    def __enter__(self):
        if not self.cfg.get("premium"):
            return self
        self.saved = Bot._manage
        side_field, take, cut = self.cfg["premium"], self.cfg["take"], self.cfg["cut"]
        quotes, counts, orig = self.quotes, self.counts, Bot._manage

        def _manage(self, bar: Bar, now: datetime, ind) -> list:
            p = self.position
            if p is None or p.entry_price is None or not p.contract or self.exit_reason:
                return orig(self, bar, now, ind)
            if now.astimezone(ET).time() >= self.s.flat_by:
                return orig(self, bar, now, ind)   # 15:55 ET flatten is unchanged
            try:
                q = quotes.get(p.contract, bar.end)
            except Exception:
                q = None
            if q is None or q.bid <= 0 or q.ask < q.bid:
                counts["no_quote_bars"] += 1
                self._set(State.MANAGING, "HOLDING", f"{p.right} held, no quote to price the premium rule")
                return []   # no quote: hold, never fire the stale underlying stop
            counts["premium_bars"] += 1
            px = q.bid if side_field == "bid" else (q.bid + q.ask) / 2
            change = (px - p.entry_price) / p.entry_price
            why = "TARGET" if change >= take else "STOP" if change <= -cut else None
            if why:
                counts["take" if why == "TARGET" else "cut"] += 1
                if why == "STOP":
                    remember = getattr(self.trigger, "on_trade_exit", None)
                    if remember is not None:
                        remember(p.right, "STOP")
                self.exit_reason = why
                self.pending = "exit"
                self._set(State.EXITING, f"EXIT_{why}",
                          f"closing {p.right}: premium {px:.2f} vs entry {p.entry_price:.2f} ({change*100:+.0f}%)")
                return [OrderIntent(self.bot_id, self.ticker, "SELL_CLOSE", p.right, p.qty, why, bar.close,
                                    contract=p.contract)]
            self._set(State.MANAGING, "HOLDING", f"{p.right} held, premium {change*100:+.0f}% of entry")
            return []

        Bot._manage = _manage
        return self

    def __exit__(self, *exc):
        if self.saved is not None:
            Bot._manage = self.saved


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    settings = Settings(daily_loss=DAILY_LOSS, stop_atr=cfg["stop_atr"], target_atr=cfg["target_atr"])
    patch = PremiumExit(cfg, quotes)
    with patch:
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
            for k, t in enumerate(pair_trades(evs)):
                reason, q = meta[k] if t["pnl"] is not None and k < len(meta) else ("", None)
                tk = t["bot"].split("-")[0]
                c = t.get("contract") or ""
                rows.append({"variant": name, "day": day, "bot": t["bot"], "ticker": tk,
                             "entry": t["entry"], "exit": t.get("exit"), "contract": c,
                             "side": "CALL" if len(c) > len(tk) + 6 and c[len(tk) + 6] == "C" else "PUT",
                             "qty": q, "in_px": t.get("in_px"), "out_px": t.get("out_px"),
                             "exit_reason": reason, "pnl": t["pnl"]})
    return rows, blocked, quotes.missing, dict(patch.counts)


def qqq_day_return(day):
    b = stock_bars(ROOT, "QQQ", day)
    b = [x for x in b if x.ts.astimezone(ET).date().isoformat() == day
         and time(9, 30) <= x.ts.astimezone(ET).time() < time(16, 0)]
    return (b[-1].close / b[0].open - 1) if b else 0.0


def summarize(name, rows, blocked, days, updown, base_count, counts):
    closed = [r for r in rows if r["pnl"] is not None]
    n = len(closed)
    tot = sum(r["pnl"] for r in closed)
    per = tot / n if n else 0.0
    daily = {d: sum(r["pnl"] for r in closed if r["day"] == d) for d in days}
    half = len(days) // 2
    avg = lambda xs: (sum(r["pnl"] for r in xs) / len(xs)) if xs else 0.0
    h1 = [r for r in closed if r["day"] in days[:half]]
    h2 = [r for r in closed if r["day"] in days[half:]]
    up = [r for r in closed if updown[r["day"]] > 0]
    dn = [r for r in closed if updown[r["day"]] <= 0]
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
    hold = []
    for r in closed:
        if r["entry"] and r["exit"]:
            h, m = int(r["entry"][:2]), int(r["entry"][3:5])
            h2_, m2 = int(r["exit"][:2]), int(r["exit"][3:5])
            hold.append((h2_ * 60 + m2) - (h * 60 + m))
    return {
        "variant": name, "trades": n, "trade_change": n - base_count if base_count is not None else 0,
        "net": round(tot), "per_trade": round(per, 1), "t": round(t, 2),
        "win_pct": round(100 * len(wins) / n, 1) if n else 0.0,
        "avg_win": round(sum(wins) / len(wins)) if wins else 0, "wins": len(wins),
        "avg_loss": round(sum(losses) / len(losses)) if losses else 0, "losses": len(losses),
        "median_hold_min": round(statistics.median(hold)) if hold else 0,
        "half1_per_trade": round(avg(h1), 1), "half2_per_trade": round(avg(h2), 1),
        "up_days_per_trade": round(avg(up), 1), "down_days_per_trade": round(avg(dn), 1),
        "worst_trade": round(min((r["pnl"] for r in closed), default=0)),
        "worst_day": round(min(daily.values(), default=0)), "best_day": round(max(daily.values(), default=0)),
        "losing_days": sum(1 for v in daily.values() if v < 0),
        "by_reason": {k: {"trades": c, "net": round(s)} for k, (c, s) in sorted(by_reason.items())},
        "by_bot": by_bot, "by_side": by_side, "exit_counts": counts,
        "blocked": blocked, "unpriced_open": sum(1 for r in rows if r["pnl"] is None),
    }


def paired_stats(all_rows, name, base="baseline"):
    """Same signal in both variants: key on day/bot/entry time, which the exit rule cannot change."""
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
    ap.add_argument("--out", default="reports/premium-exit-2026-12-20")
    ap.add_argument("--only", default="")
    ap.add_argument("--last-day", default=None)
    args = ap.parse_args()
    all_days = sorted(d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)))
    last = args.last_day or (all_days[-2] if all_days[-1] == date.today().isoformat() else all_days[-1])
    days = [d for d in all_days if d <= last and os.path.exists(os.path.join(ROOT, d, "snapshots.jsonl"))]
    names = [n for n in VARIANTS if not args.only or n in args.only.split(",")]
    os.makedirs(args.out, exist_ok=True)
    updown = {d: qqq_day_return(d) for d in days}
    json.dump({"root": ROOT, "days": days, "variants": VARIANTS, "daily_loss": DAILY_LOSS,
               "settings_base": {k: str(v) for k, v in Settings(daily_loss=DAILY_LOSS).__dict__.items()},
               "qqq_day_return": updown}, open(os.path.join(args.out, "params.json"), "w"), indent=1)
    all_rows, sums, base_count = [], [], None
    for name in names:
        t0 = _time.time()
        rows, blocked, missing, counts = run_variant(name, VARIANTS[name], days, all_days, args.out)
        all_rows += rows
        s = summarize(name, rows, blocked, days, updown, base_count, counts)
        s["unpriced_contracts"] = len(missing)
        if name == "baseline":
            base_count = s["trades"]
            s["trade_change"] = 0
        sums.append(s)
        print(f"{name:16} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
              f"win {s['win_pct']:4.1f}% hold {s['median_hold_min']:3}m ({_time.time() - t0:.0f}s)", flush=True)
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
