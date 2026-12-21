"""Does an intrabar ("wick") take-profit beat the close-based 2 ATR target on the new-code engine?

Replays every recorded paper day of the NEW-CODE engine (~/scalp-city-ema5, port 8011, view 5175: 1 ATR stop plus
a 2 ATR FIXED target on the underlying, no trail, daily loss cap effectively off) through its own engine, priced
from the real bid/ask its recorder saved in data/webull-ema5/.

Pre-registered in reports/wick-target-2026-12-20/PREREGISTRATION.md. Read it before reading the numbers.

Live, scalpcity/bot.py fires stop and target only on a bar CLOSE. These variants move the TARGET, the STOP, or
both to the bar's extreme (high for a CALL, low for a PUT):

  baseline              close / close, exactly as live.
  wick_tgt              target on the extreme, stop still on the close. DETECTION only: the position is still
                        sold at the bar-end quote, which belongs to a worse underlying price.
  wick_tgt_levelfill    wick_tgt, and the exit is priced back AT the target level with the recorder's own quoted
                        greeks:  fill = bid + |delta| x dist  (dist = sgn x (level - close of the exit bar)).
                        Upper bound, NOT a fill: no option quote exists at the instant a high prints.
  wick_tgt_levelfill_cap    the same, clipped at the recorded ask.
  wick_both             target AND stop on the extreme. The honesty control: a resting order cannot see only the
                        favourable side. THIS is the variant that answers the question.
  wick_both_levelfill   wick_both with both exits priced at their level.
  wick_both_levelfill_cap   the same, clipped at the ask.

Stop is tested before target, as live does, so a bar whose extremes touch both levels is a STOP.

Entries never depend on the exit rule, so the same signals fire in every variant and trades pair 1:1 by
day/bot/entry time. The paired table is that matched comparison.

Research only. Nothing in scalpcity/ is edited: the rule patches Bot._manage inside this process and is restored
afterwards.

Usage: ~/scalp-city/.venv/bin/python backtest/wick_target_sweep.py --out reports/wick-target-2026-12-20
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time as _time
from datetime import date, datetime, timedelta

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

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0   # run_newcode.sh: --daily-loss 1000000, so the cap never binds on this engine

VARIANTS = {
    "baseline":                 {},
    "wick_tgt":                 {"tgt": "wick"},
    "wick_tgt_levelfill":       {"tgt": "wick", "levelfill": True},
    "wick_tgt_levelfill_cap":   {"tgt": "wick", "levelfill": True, "cap": "ask"},
    "wick_both":                {"tgt": "wick", "stop": "wick"},
    "wick_both_levelfill":      {"tgt": "wick", "stop": "wick", "levelfill": True},
    "wick_both_levelfill_cap":  {"tgt": "wick", "stop": "wick", "levelfill": True, "cap": "ask"},
}


class GreekSource:
    """Quoted |delta| per contract from the recorder's own snapshots, same picking rule as SnapshotQuoteSource."""

    def __init__(self, root: str):
        self.root, self._days = root, {}

    def _load(self, day: str) -> list:
        if day not in self._days:
            rows = []
            path = os.path.join(self.root, day, "snapshots.jsonl")
            if os.path.exists(path):
                with open(path) as handle:
                    for line in handle:
                        snap = json.loads(line)
                        g = {}
                        for sn in snap.get("snapshots", []):
                            try:
                                g[sn["symbol"]] = abs(float(sn["delta"]))
                            except (TypeError, ValueError, KeyError):
                                pass
                        rows.append((datetime.fromisoformat(snap["recorded_at"]), g))
            self._days[day] = sorted(rows, key=lambda r: r[0])
        return self._days[day]

    def get(self, contract: str, ts):
        day = ts.astimezone(ET).date().isoformat()
        rows = [(t, g[contract]) for t, g in self._load(day) if contract in g]
        later = [r for r in rows if ts <= r[0] <= ts + timedelta(seconds=60)]
        earlier = [r for r in rows if ts - timedelta(seconds=60) <= r[0] < ts]
        pick = later[0] if later else (earlier[-1] if earlier else None)
        return pick[1] if pick else None


class LevelFillBroker(ModeledBroker):
    """ModeledBroker, except a STOP or TARGET exit is priced AT its level instead of at the bar-end bid.

        fill = bid + |delta| x dist      dist = max(0, sgn x (level - close of the exit bar))

    For a CALL target the level is above the close, so the option was worth more when price was there; for a stop
    it is below, so `dist` is 0 and nothing is added unless detection was intrabar. TIME exits keep the real bid.
    """
    source = "modeled"

    def __init__(self, greeks: GreekSource, levels: dict, stats: dict, cap: str | None):
        self.greeks, self.levels, self.stats, self.cap = greeks, levels, stats, cap

    def execute(self, intent, contract, quote, ts):
        if intent.kind != "SELL_CLOSE" or intent.reason not in ("STOP", "TARGET"):
            return super().execute(intent, contract, quote, ts)
        got = self.levels.get(intent.bot_id)
        delta = self.greeks.get(contract, ts)
        if got is None or delta is None:
            self.stats["skipped"] = self.stats.get("skipped", 0) + 1
            return super().execute(intent, contract, quote, ts)
        level, sgn = got
        dist = max(0.0, sgn * (level - intent.und_price))
        price = quote.bid + delta * dist
        if self.cap == "ask":
            price = min(quote.ask, price)
        if price <= 0:
            return None
        self.stats["corrected"] = self.stats.get("corrected", 0) + 1
        self.stats["added_premium"] = self.stats.get("added_premium", 0.0) + (price - quote.bid)
        self.stats["over_ask"] = self.stats.get("over_ask", 0) + (1 if quote.bid + delta * dist > quote.ask else 0)
        return Fill(intent.bot_id, intent.kind, contract, intent.qty, round(price, 2), self.source, ts)


class WickExit:
    """Patch Bot._manage so the stop and/or target is tested against the bar's extreme. Restores on exit."""

    def __init__(self, cfg: dict, levels: dict):
        self.cfg, self.levels, self.saved = cfg, levels, None
        self.counts = {"tgt_wick_only": 0, "stop_wick_only": 0, "stop": 0, "target": 0, "time": 0}

    def __enter__(self):
        if not self.cfg:
            return self
        self.saved = Bot._manage
        tgt_wick = self.cfg.get("tgt") == "wick"
        stop_wick = self.cfg.get("stop") == "wick"
        levels, counts = self.levels, self.counts

        def _manage(self, bar: Bar, now: datetime, ind) -> list:
            p = self.position
            sgn = 1 if p.right == "CALL" else -1
            why = self.exit_reason
            stop_px = (bar.low if sgn > 0 else bar.high) if stop_wick else bar.close
            tgt_px = (bar.high if sgn > 0 else bar.low) if tgt_wick else bar.close
            if why:
                pass
            elif now.astimezone(ET).time() >= self.s.flat_by:
                why = "TIME"
                counts["time"] += 1
            elif sgn * (stop_px - p.stop_und) <= 0:          # stop first, exactly as live orders the checks
                why = "STOP"
                counts["stop"] += 1
                if stop_wick and sgn * (bar.close - p.stop_und) > 0:
                    counts["stop_wick_only"] += 1
                remember = getattr(self.trigger, "on_trade_exit", None)
                if remember is not None:
                    remember(p.right, "STOP")
            elif sgn * (tgt_px - p.target_und) >= 0:
                why = "TARGET"
                counts["target"] += 1
                if tgt_wick and sgn * (bar.close - p.target_und) < 0:
                    counts["tgt_wick_only"] += 1
            if why:
                self.exit_reason = why
                self.pending = "exit"
                levels[self.bot_id] = ((p.stop_und if why == "STOP" else p.target_und), sgn)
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
    patch = WickExit(cfg, levels)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]   # two prior recorded days warm up the indicators
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            broker = (LevelFillBroker(greeks, levels, fill_stats, cfg.get("cap"))
                      if cfg.get("levelfill") else ModeledBroker())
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
    counts.update({f"fill_{k}": (round(v, 2) if isinstance(v, float) else v) for k, v in fill_stats.items()})
    return rows, blocked, quotes.missing, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/wick-target-2026-12-20")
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
        print(f"{name:24} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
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
