"""How much of the bid/ask spread can the engine recover by working its orders instead of hitting the quote?

Engine: ~/scalp-city-ema5, port 8011, view 5175. Priced from the real bid/ask its recorder saved in
data/webull-ema5/. Pre-registered in reports/exit-fills-2026-12-21/PREREGISTRATION.md.

scalpcity/broker.py fills "buys at the ask, sells at the bid", so the engine pays the full spread on both legs.
reports/resting-stop-5175-2026-12-21 found that improving only the exit PRICE, with live timing untouched, was
+9.5 per trade at paired t +3.57 - the most solid cell in four runs. This run tests what is actually recoverable.

  baseline          ask / bid, exactly as live.
  exit_mid_ideal    every exit fills at the mid, no delay. The ceiling, not achievable.
  exit_mid_1bar     sell limit at this bar's mid; it fills at the limit only if the NEXT recorded quote's bid
                    reaches it, otherwise the position is sold at that next quote's bid, a minute later.
  entry_mid_1bar    the same idea on entries: buy limit at the mid, else buy at the next quote's ask.
  both_mid_1bar     both legs worked.

Nothing about WHEN a trade exits changes in any variant; only the price it gets. Entries and exits fire on the
same bars as live, so trades pair 1:1 by day/bot/entry time.

Research only. Nothing in scalpcity/ is edited: the broker is swapped inside this process.

Usage: ~/scalp-city/.venv/bin/python backtest/exit_fills_sweep.py --out reports/exit-fills-2026-12-21
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time as _time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import Fill
from replay_webull import stock_bars, trades as pair_trades
from premium_exit_sweep import qqq_day_return, summarize, paired_stats

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0

VARIANTS = {
    "baseline":       {},
    "exit_mid_ideal": {"exit": "mid"},
    "exit_mid_1bar":  {"exit": "mid1"},
    "entry_mid_1bar": {"entry": "mid1"},
    "both_mid_1bar":  {"entry": "mid1", "exit": "mid1"},
}


class WorkedOrderBroker(ModeledBroker):
    """Fill a leg at the mid when a resting limit there would have been taken within the next recorded quote."""
    source = "modeled"

    def __init__(self, cfg: dict, quotes: SnapshotQuoteSource, stats: dict):
        self.cfg, self.quotes, self.stats = cfg, quotes, stats

    def _next(self, contract, ts):
        try:
            return self.quotes.get(contract, ts + timedelta(seconds=60))
        except Exception:
            return None

    def execute(self, intent, contract, quote, ts):
        leg = "entry" if intent.kind == "BUY_OPEN" else "exit"
        mode = self.cfg.get(leg)
        if mode is None or quote is None or quote.ask <= quote.bid:
            return super().execute(intent, contract, quote, ts)
        mid = round((quote.bid + quote.ask) / 2, 2)
        self.stats[f"{leg}_spread"] = round(self.stats.get(f"{leg}_spread", 0.0) + (quote.ask - quote.bid), 3)
        self.stats[f"{leg}_n"] = self.stats.get(f"{leg}_n", 0) + 1
        if mode == "mid":
            price = mid
            self.stats[f"{leg}_at_mid"] = self.stats.get(f"{leg}_at_mid", 0) + 1
        else:
            nxt = self._next(contract, ts)
            if nxt is None or nxt.bid <= 0 or nxt.ask < nxt.bid:
                self.stats[f"{leg}_no_next"] = self.stats.get(f"{leg}_no_next", 0) + 1
                return super().execute(intent, contract, quote, ts)
            if leg == "exit":
                took = nxt.bid >= mid
                price = mid if took else nxt.bid
            else:
                took = nxt.ask <= mid
                price = mid if took else nxt.ask
            self.stats[f"{leg}_at_mid" if took else f"{leg}_missed"] = \
                self.stats.get(f"{leg}_at_mid" if took else f"{leg}_missed", 0) + 1
        if price <= 0:
            return None
        return Fill(intent.bot_id, intent.kind, contract, intent.qty, round(price, 2), self.source, ts)


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    stats = {}
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    settings = Settings(daily_loss=DAILY_LOSS)
    for day in days:
        i = all_days.index(day)
        use = all_days[max(0, i - 2): i + 1]
        bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
        log = EventLog(logdir, "replay")
        broker = WorkedOrderBroker(cfg, quotes, stats) if cfg else ModeledBroker()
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
    for leg in ("entry", "exit"):
        n = stats.get(f"{leg}_n")
        if n:
            stats[f"{leg}_avg_spread"] = round(stats[f"{leg}_spread"] / n, 4)
    return rows, blocked, quotes.missing, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/exit-fills-2026-12-21")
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
        print(f"{name:16} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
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
