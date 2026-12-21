"""Does a RESTING premium limit as the take-profit beat the close-based 2 ATR target on the new-code engine?

Engine: ~/scalp-city-ema5, port 8011, view 5175 (1 ATR stop, 2 ATR fixed target on the underlying, no trail).
Priced from the real bid/ask its recorder saved in data/webull-ema5/.

Pre-registered in reports/resting-premium-2026-12-20/PREREGISTRATION.md. Read it before the numbers.

reports/wick-target-2026-12-20 showed that reacting to the bar's extreme beats the close rule but cannot be run:
the engine sees only finished 1-minute bars, and a broker cannot rest an order on an UNDERLYING level. This run
tests the form a broker CAN hold. At the entry fill both distances are converted to option prices with the delta
the recorder quoted for that contract:

    target_premium = entry_price + delta_entry x (2 ATR distance)    resting LIMIT SELL
    stop_premium    = entry_price - delta_entry x (1 ATR distance)   resting STOP

Detection is the underlying bar extreme, because that is when a resting order would have been hit. The fill is
the order's OWN price, not a guess at what the option was worth mid-bar, which is what the previous run had to
assume.

  baseline          exactly as live: both levels on the underlying, both checked on the bar close.
  rest_tgt          target rests at target_premium; stop stays close-based as live.
  rest_both         target rests at target_premium; stop rests at stop_premium and fills there.
  rest_both_slip    rest_both, but the stop fills at stop_premium minus half the exit snapshot's quoted spread,
                    because a stop becomes a market order when touched while a limit does not. THE PRIMARY CELL.

Entries never depend on the exit rule, so the same signals fire in every variant and trades pair 1:1 by
day/bot/entry time.

Research only. Nothing in scalpcity/ is edited: the rule patches Bot._manage inside this process and is restored
afterwards.

Usage: ~/scalp-city/.venv/bin/python backtest/resting_premium_sweep.py --out reports/resting-premium-2026-12-20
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
    "baseline":       {},
    "rest_tgt":       {"rest_tgt": True},
    "rest_both":      {"rest_tgt": True, "rest_stop": True},
    "rest_both_slip": {"rest_tgt": True, "rest_stop": True, "slip": True},
    # A real resting limit fills the moment the OPTION's bid reaches it, which can be before the underlying
    # reaches 2 ATR (delta rises as the trade wins). These also watch the option quote at each bar close.
    "rest_both_slip_optbid": {"rest_tgt": True, "rest_stop": True, "slip": True, "watch_bid": True},
    "rest_both_optbid": {"rest_tgt": True, "rest_stop": True, "watch_bid": True},
}


class RestingFillBroker(ModeledBroker):
    """Fill a SELL_CLOSE at the resting order's own price instead of the bar-end bid.

    `levels[bot_id]` is (price, kind) put there by the patched _manage. A LIMIT sell fills at its price; a STOP
    becomes a market order, so with `slip` it fills half the quoted spread below its price. Never above the ask
    for a limit, never below zero.
    """
    source = "modeled"

    def __init__(self, levels: dict, slip: bool, stats: dict):
        self.levels, self.slip, self.stats = levels, slip, stats

    def execute(self, intent, contract, quote, ts):
        got = self.levels.get(intent.bot_id)
        if intent.kind != "SELL_CLOSE" or got is None or intent.reason not in ("TARGET", "STOP"):
            return super().execute(intent, contract, quote, ts)
        price, kind = got
        if kind == "STOP" and self.slip and quote is not None and quote.ask > quote.bid:
            price -= (quote.ask - quote.bid) / 2
        if kind == "TARGET" and quote is not None and quote.ask > 0:
            price = min(price, quote.ask)      # a seller cannot beat the offer
        if price <= 0:
            return None
        self.stats[f"filled_{kind}"] = self.stats.get(f"filled_{kind}", 0) + 1
        if quote is not None:
            self.stats["vs_bid"] = self.stats.get("vs_bid", 0.0) + (price - quote.bid)
        return Fill(intent.bot_id, intent.kind, contract, intent.qty, round(price, 2), self.source, ts)


def _bid_at(quotes, contract, ts):
    """The option bid the recorder saved for this bar end, or None."""
    if quotes is None or not contract:
        return None
    try:
        q = quotes.get(contract, ts)
    except Exception:
        return None
    return q.bid if q is not None and q.bid > 0 else None


class RestingPremium:
    """Patch Bot._manage: convert both ATR distances to option prices at entry, detect on the bar extreme."""

    def __init__(self, cfg: dict, greeks: GreekSource, levels: dict, quotes=None):
        self.cfg, self.greeks, self.levels, self.quotes, self.saved = cfg, greeks, levels, quotes, None
        self.counts = {"no_delta": 0, "target": 0, "stop": 0, "time": 0, "tgt_wick_only": 0, "stop_wick_only": 0,
                       "tgt_by_optbid": 0}
        self.prem: dict = {}

    def __enter__(self):
        if not self.cfg:
            return self
        self.saved = Bot._manage
        rest_tgt, rest_stop = self.cfg.get("rest_tgt", False), self.cfg.get("rest_stop", False)
        watch_bid, quotes = self.cfg.get("watch_bid", False), self.quotes
        greeks, levels, counts, prem = self.greeks, self.levels, self.counts, self.prem

        def _manage(self, bar: Bar, now: datetime, ind) -> list:
            p = self.position
            sgn = 1 if p.right == "CALL" else -1
            key = self.bot_id
            # price the resting orders once, at the entry fill, from the delta quoted then
            if key not in prem and p.entry_price is not None and p.contract:
                d = greeks.get(p.contract, p.opened_at or bar.end)
                if d is None:
                    counts["no_delta"] += 1
                    prem[key] = None
                else:
                    prem[key] = (p.entry_price + d * abs(p.target_und - p.entry_und),
                                 p.entry_price - d * abs(p.entry_und - p.stop_und))
            got = prem.get(key)
            why = self.exit_reason
            hi = bar.high if sgn > 0 else bar.low      # the extreme in the trade's favour
            lo = bar.low if sgn > 0 else bar.high      # the extreme against it
            if why:
                pass
            elif now.astimezone(ET).time() >= self.s.flat_by:
                why = "TIME"
                counts["time"] += 1
            elif (rest_stop and got) and sgn * (lo - p.stop_und) <= 0:
                why = "STOP"
                counts["stop"] += 1
                if sgn * (bar.close - p.stop_und) > 0:
                    counts["stop_wick_only"] += 1
                levels[key] = (got[1], "STOP")
                remember = getattr(self.trigger, "on_trade_exit", None)
                if remember is not None:
                    remember(p.right, "STOP")
            elif (not rest_stop) and sgn * (bar.close - p.stop_und) <= 0:
                why = "STOP"
                counts["stop"] += 1
                levels.pop(key, None)                  # live stop: fill at the bar-end quote
                remember = getattr(self.trigger, "on_trade_exit", None)
                if remember is not None:
                    remember(p.right, "STOP")
            elif (rest_tgt and got) and (sgn * (hi - p.target_und) >= 0 or (watch_bid and _bid_at(
                    quotes, p.contract, bar.end) is not None and _bid_at(quotes, p.contract, bar.end) >= got[0])):
                why = "TARGET"
                counts["target"] += 1
                if sgn * (hi - p.target_und) < 0:
                    counts["tgt_by_optbid"] += 1
                elif sgn * (bar.close - p.target_und) < 0:
                    counts["tgt_wick_only"] += 1
                levels[key] = (got[0], "TARGET")
            elif sgn * (bar.close - p.target_und) >= 0:
                why = "TARGET"
                counts["target"] += 1
                levels.pop(key, None)
            if why:
                self.exit_reason = why
                self.pending = "exit"
                prem.pop(key, None)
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
    patch = RestingPremium(cfg, greeks, levels, quotes)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            broker = (RestingFillBroker(levels, cfg.get("slip", False), fill_stats) if cfg else ModeledBroker())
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
    ap.add_argument("--out", default="reports/resting-premium-2026-12-20")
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
