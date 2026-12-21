"""A resting STOP order priced from recorded option quotes, with the take-profit left exactly as live.

Engine: ~/scalp-city-ema5, port 8011, view 5175 (1 ATR stop, 2 ATR fixed target on the underlying, no trail).
Priced from the real bid/ask and quoted greeks its recorder saved in data/webull-ema5/.

Pre-registered in reports/resting-stop-5175-2026-12-21/PREREGISTRATION.md. Read it before the numbers.

Two earlier runs agree the stop is the only part of the intrabar idea that pays, and both scored it with a
perfect fill at the level. This one prices it from the recorded quotes.

  baseline      exactly as live: stop and target on the bar close, both filled at the bar-end quote.
  rstop         stop fires on the bar extreme; filled at the bid corrected back to the stop level by
                delta x sgn x (stop_und - close), capped at the quoted ask. Target untouched.
  rstop_slip    the same, minus half the quoted spread, because a stop becomes a market order. PRIMARY CELL.
  rstop_nocap   the same as rstop, without the ask cap.
  fill_only     live close-based detection, but the corrected fill. Decomposition only; not consistent.

The correction is NOT clamped at zero: a bar that merely wicked through the stop and closed back the right side
of it gives a negative correction, i.e. a fill worse than the bar-end bid. That is the real cost of a wick stop.

Entries never depend on the exit rule, so the same signals fire in every variant and trades pair 1:1 by
day/bot/entry time.

Research only. Nothing in scalpcity/ is edited: the rule patches Bot._manage inside this process and is restored
afterwards.

Usage: ~/scalp-city/.venv/bin/python backtest/resting_stop_sweep.py --out reports/resting-stop-5175-2026-12-21
"""
import argparse
import csv
import json
import os
import sys
import time as _time
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scalpcity.bot import Bot, State
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET, Bar, Fill, OrderIntent
from replay_webull import stock_bars, trades as pair_trades
from premium_exit_sweep import qqq_day_return, summarize, paired_stats
from wick_target_sweep import GreekSource

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0

VARIANTS = {
    "baseline":    {},
    "rstop":       {"wick_stop": True, "correct": True, "cap": "ask"},
    "rstop_slip":  {"wick_stop": True, "correct": True, "cap": "ask", "slip": True},
    "rstop_nocap": {"wick_stop": True, "correct": True},
    "fill_only":   {"correct": True, "cap": "ask"},
}


class StopFillBroker(ModeledBroker):
    """Price a STOP exit back to the stop level with the recorder's quoted delta. TARGET and TIME keep live fills."""
    source = "modeled"

    def __init__(self, greeks: GreekSource, levels: dict, cfg: dict, stats: dict):
        self.greeks, self.levels, self.cfg, self.stats = greeks, levels, cfg, stats

    def execute(self, intent, contract, quote, ts):
        got = self.levels.get(intent.bot_id)
        if intent.kind != "SELL_CLOSE" or intent.reason != "STOP" or got is None or quote is None:
            return super().execute(intent, contract, quote, ts)
        stop, sgn = got
        delta = self.greeks.get(contract, ts)
        if delta is None:
            self.stats["no_delta"] = self.stats.get("no_delta", 0) + 1
            return super().execute(intent, contract, quote, ts)
        add = delta * sgn * (stop - intent.und_price)      # NOT clamped: a wick stop fills below the bar-end bid
        price = quote.bid + add
        if self.cfg.get("slip") and quote.ask > quote.bid:
            price -= (quote.ask - quote.bid) / 2
        if self.cfg.get("cap") == "ask":
            price = min(quote.ask, price)
        if price <= 0:
            return None
        self.stats["corrected"] = self.stats.get("corrected", 0) + 1
        self.stats["add_total"] = round(self.stats.get("add_total", 0.0) + add, 3)
        self.stats["add_negative"] = self.stats.get("add_negative", 0) + (1 if add < 0 else 0)
        return Fill(intent.bot_id, intent.kind, contract, intent.qty, round(price, 2), self.source, ts)


class RestingStop:
    """Patch Bot._manage: the stop may fire on the bar extreme. The target is left exactly as live."""

    def __init__(self, cfg: dict, levels: dict):
        self.cfg, self.levels, self.saved = cfg, levels, None
        self.counts = {"stop": 0, "stop_wick_only": 0, "target": 0, "time": 0}

    def __enter__(self):
        if not self.cfg:
            return self
        self.saved = Bot._manage
        wick_stop = self.cfg.get("wick_stop", False)
        levels, counts = self.levels, self.counts

        def _manage(self, bar: Bar, now: datetime, ind) -> list:
            p = self.position
            sgn = 1 if p.right == "CALL" else -1
            why = self.exit_reason
            stop_px = (bar.low if sgn > 0 else bar.high) if wick_stop else bar.close
            if why:
                pass
            elif now.astimezone(ET).time() >= self.s.flat_by:
                why = "TIME"
                counts["time"] += 1
                levels.pop(self.bot_id, None)
            elif sgn * (stop_px - p.stop_und) <= 0:
                why = "STOP"
                counts["stop"] += 1
                if wick_stop and sgn * (bar.close - p.stop_und) > 0:
                    counts["stop_wick_only"] += 1
                levels[self.bot_id] = (p.stop_und, sgn)
                remember = getattr(self.trigger, "on_trade_exit", None)
                if remember is not None:
                    remember(p.right, "STOP")
            elif sgn * (bar.close - p.target_und) >= 0:      # target: unchanged from live
                why = "TARGET"
                counts["target"] += 1
                levels.pop(self.bot_id, None)
            if why:
                self.exit_reason = why
                self.pending = "exit"
                self._set(State.EXITING, f"EXIT_{why}", f"closing {p.right}: {why.lower()}")
                return [OrderIntent(self.bot_id, self.ticker, "SELL_CLOSE", p.right, p.qty, why, bar.close,
                                    contract=p.contract)]
            self._set(State.MANAGING, "HOLDING", f"{p.right} held, stop {p.stop_und:.2f}, target {p.target_und:.2f}")
            return []

        Bot._manage = _manage
        return self

    def __exit__(self, *exc):
        if self.saved is not None:
            Bot._manage = self.saved


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    greeks, levels, fill_stats = GreekSource(ROOT), {}, {}
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    settings = Settings(daily_loss=DAILY_LOSS)
    patch = RestingStop(cfg, levels)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            broker = (StopFillBroker(greeks, levels, cfg, fill_stats) if cfg.get("correct") else ModeledBroker())
            eng = Engine(settings, log, broker, quotes)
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
    counts = dict(patch.counts)
    counts.update({f"fill_{k}": v for k, v in fill_stats.items()})
    return rows, blocked, quotes.missing, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/resting-stop-5175-2026-12-21")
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
        print(f"{name:14} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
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
