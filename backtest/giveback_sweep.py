"""Does exiting on a give-back of the peak open profit beat the close-based 2 ATR target on the new-code engine?

Replays every recorded paper day of the NEW-CODE engine (~/scalp-city-ema5, port 8011, view 5175: 1 ATR stop plus
a 2 ATR FIXED target on the underlying, no trail, daily loss cap effectively off) through its own engine, priced
from the real bid/ask its recorder saved in data/webull-ema5/.

Requested after reports/wick-target-2026-12-20. The rule comes from the single-trade comparison in
reports/qqq-vwap-1007-exits-2026-12-16 (in the V2 repo), where "giveback 25% of peak open P&L" was the best of
17 exit rules on one trade. This run puts it on all recorded days.

The rule, checked once per 1-minute bar close on the option itself:

    peak  = the highest premium seen since entry (bid or mid, per variant)
    exit  when  (px - entry) <= (1 - G) x (peak - entry)   and the trade has been in profit at all

So G = 0.25 exits after a quarter of the best unrealised gain is handed back. The 1 ATR underlying stop is kept as
a floor in every variant. The 2 ATR target is kept too, except in the _notgt variants where give-back replaces it.

Which price the rule reads matters, so both readings are run:
  _mid   the MID. The number a chart or a broker P&L column shows; flatters the rule.
  _bid   the BID, what the position could actually be sold for. Harsher: the spread is paid in and counted again out.

A bar with no recorded quote for the contract cannot be judged, so the position is HELD through that bar and the
bar is counted (no_quote_bars), the same policy as backtest/premium_exit_sweep.py.

Entries never depend on the exit rule, so the same signals fire in every variant and trades pair 1:1 by
day/bot/entry time. The paired table is that matched comparison.

Research only. Nothing in scalpcity/ is edited: the rule patches Bot._manage inside this process and is restored
afterwards.

Usage: ~/scalp-city/.venv/bin/python backtest/giveback_sweep.py --out reports/giveback-2026-12-20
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
from scalpcity.types import ET, Bar, OrderIntent
from replay_webull import stock_bars, trades as pair_trades
from premium_exit_sweep import qqq_day_return, summarize, paired_stats

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0

VARIANTS = {
    "baseline":            {},
    "give25_mid":          {"give": 0.25, "px": "mid"},
    "give40_mid":          {"give": 0.40, "px": "mid"},
    "give50_mid":          {"give": 0.50, "px": "mid"},
    "give25_bid":          {"give": 0.25, "px": "bid"},
    "give40_bid":          {"give": 0.40, "px": "bid"},
    "give25_mid_notgt":    {"give": 0.25, "px": "mid", "no_target": True},
    "give40_mid_notgt":    {"give": 0.40, "px": "mid", "no_target": True},
}


class GiveBack:
    """Patch Bot._manage to add a give-back-of-peak exit on the option premium. Restores the original on exit."""

    def __init__(self, cfg: dict, quotes):
        self.cfg, self.quotes, self.saved = cfg, quotes, None
        self.counts = {"priced_bars": 0, "no_quote_bars": 0, "giveback": 0, "stop": 0, "target": 0, "time": 0}
        self.peak: dict = {}

    def __enter__(self):
        if not self.cfg:
            return self
        self.saved = Bot._manage
        give, px_field = self.cfg["give"], self.cfg["px"]
        no_target = self.cfg.get("no_target", False)
        quotes, counts, peak = self.quotes, self.counts, self.peak

        def _manage(self, bar: Bar, now: datetime, ind) -> list:
            p = self.position
            sgn = 1 if p.right == "CALL" else -1
            why = self.exit_reason
            if why:
                pass
            elif now.astimezone(ET).time() >= self.s.flat_by:
                why = "TIME"
                counts["time"] += 1
            elif sgn * (bar.close - p.stop_und) <= 0:        # 1 ATR underlying stop kept as the floor
                why = "STOP"
                counts["stop"] += 1
                remember = getattr(self.trigger, "on_trade_exit", None)
                if remember is not None:
                    remember(p.right, "STOP")
            elif (not no_target) and sgn * (bar.close - p.target_und) >= 0:
                why = "TARGET"
                counts["target"] += 1
            elif p.entry_price is not None and p.contract:
                try:
                    q = quotes.get(p.contract, bar.end)
                except Exception:
                    q = None
                if q is None or q.bid <= 0 or q.ask < q.bid:
                    counts["no_quote_bars"] += 1
                else:
                    counts["priced_bars"] += 1
                    cur = q.bid if px_field == "bid" else (q.bid + q.ask) / 2
                    best = max(peak.get(self.bot_id, p.entry_price), cur)
                    peak[self.bot_id] = best
                    gain = best - p.entry_price
                    if gain > 0 and (cur - p.entry_price) <= (1 - give) * gain:
                        why = "GIVEBACK"
                        counts["giveback"] += 1
            if why:
                self.exit_reason = why
                self.pending = "exit"
                peak.pop(self.bot_id, None)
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
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    settings = Settings(daily_loss=DAILY_LOSS)
    patch = GiveBack(cfg, quotes)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/giveback-2026-12-20")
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
        print(f"{name:20} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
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
