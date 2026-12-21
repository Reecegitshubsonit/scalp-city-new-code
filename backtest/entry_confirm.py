"""Does waiting one candle for confirmation help the new-code engine?

Replays every recorded paper day of the NEW-CODE engine (~/scalp-city-ema5, port 8011, view 5175: 1 ATR stop plus
a 2 ATR fixed target, no trail, daily loss cap effectively off) through its own engine, priced from the real
bid/ask its recorder saved in data/webull-ema5/.

Research only. Nothing in scalpcity/ is edited: each variant patches Bot._evaluate_flat inside this process and
restores it afterwards.

Variants:
  baseline          enter at the close of the signal bar, exactly as live.
  delay_1bar        wait one 1-minute bar, then enter at that bar's close with NO condition. The control: it
                    isolates the cost of being one minute late from any edge in the condition itself.
  confirm_1bar      enter only if the next bar's close is beyond the signal bar's close in the trade's direction.
  confirm_1bar_body enter only if the next bar itself closes green (CALL) / red (PUT).
  against_1bar      the complement of confirm_1bar: enter ONLY if the next close is AGAINST the trade's direction
                    (a pullback). confirm_1bar and against_1bar together decompose delay_1bar.
  delay_2bar / delay_3bar
                    wait 2 or 3 bars, no condition, to see whether the delay effect scales with the wait.
  confirm_high      stronger than confirm_1bar: the next close must clear the SIGNAL BAR'S HIGH (CALL) or LOW
                    (PUT), not merely its close. A real breakout confirmation.
  confirm_atr0.25   the next close must be beyond the signal close by 0.25 x the 1-minute ATR at the signal, so a
                    one-tick move does not count as confirmation.
  confirm_within3   enter at the FIRST of the next 3 bars whose close is beyond the signal close in the trade's
                    direction; drop the signal only if none of the three confirms. Unlike confirm_1bar this does
                    not throw a signal away because the very next bar was flat, and unlike delay_3bar it does not
                    make every trade wait three bars.
  confirm_5m        wait for the next 5-minute candle boundary (a bar ending at :00, :05, :10 ...) and enter only
                    if that close is beyond the signal close in the trade's direction. The 5-minute version of
                    "wait one more candle", for the bots whose trigger is a 5-minute chart.

In every delayed variant the entry price, the 1 ATR stop, the 2 ATR target and the size all come from the
confirmation bar, as a live entry there would. An unconfirmed signal is dropped, not retried. A signal on the
last allowed bar of the entry window never enters, because its confirmation bar is outside the window.

Usage: ~/scalp-city/.venv/bin/python backtest/entry_confirm.py [--out reports/entry-confirm-ema5-2026-12-18]
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time as _time
from datetime import date, time, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity.bot import Bot, State
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity import engine as engine_mod
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET
from replay_webull import stock_bars, trades as pair_trades

ROOT = "data/webull-ema5"
DAILY_LOSS = 1_000_000.0   # run_newcode.sh: --daily-loss 1000000, so the cap never binds on this engine

VARIANTS = {
    "baseline": {},
    "delay_1bar": {"confirm": "any"},
    "confirm_1bar": {"confirm": "close"},
    "confirm_1bar_body": {"confirm": "body"},
    "against_1bar": {"confirm": "against"},
    "delay_2bar": {"confirm": "any", "bars": 2},
    "delay_3bar": {"confirm": "any", "bars": 3},
    "confirm_high": {"confirm": "high"},
    "confirm_atr0.25": {"confirm": "atr", "atr_mult": 0.25},
    "confirm_5m": {"confirm": "close5"},
    "confirm_within3": {"confirm": "within", "bars": 3},
}


class Patch:
    """Apply one variant's entry rule to Bot and record every entry's signal bar; undo on exit."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.counts = {"signals": 0, "confirmed": 0, "failed": 0, "out_of_window": 0}
        self.fires: dict = {}   # (day, bot_id, entry HH:MM) -> signal time, signal close, entry underlying

    def __enter__(self):
        self.saved = (Bot._evaluate_flat, Bot._fire)
        mode, wait = self.cfg.get("confirm"), int(self.cfg.get("bars", 1))
        self_cfg_atr_mult = float(self.cfg.get("atr_mult", 0.0))
        fires, counts = self.fires, self.counts
        orig_fire = Bot._fire

        def _fire(self, bar, ind, side, view=None):
            out = orig_fire(self, bar, ind, side, view)
            pend = getattr(self, "_confirm_pending", None)
            sig_t, sig_c = (pend[2], pend[1]) if pend else (bar.end, bar.close)   # pend = (side, close, time, left)
            et = bar.end.astimezone(ET)
            fires[(et.date().isoformat(), self.bot_id, et.strftime("%H:%M"))] = {
                "signal_time": sig_t.astimezone(ET).strftime("%H:%M"),
                "signal_close": round(sig_c, 4),
                "entry_und": round(bar.close, 4),
                "entry_atr": round(ind.atr.value, 4) if ind.atr.value else None,
            }
            return out
        Bot._fire = _fire

        if mode:
            orig_eval = Bot._evaluate_flat

            def _evaluate_flat(self, bar, now, ind, view):
                pend = getattr(self, "_confirm_pending", None)
                if pend is not None:
                    side, sig_close, sig_time, left, sig_hi, sig_lo, sig_atr = pend
                    if mode == "close5" and now.minute % 5 != 0:
                        # not a 5-minute candle boundary yet: keep waiting
                        self._confirm_pending = pend
                        self._set(State.IDLE, "AWAIT_CONFIRM", f"{side} signal at {sig_close:.2f}, waiting for the 5-minute close")
                        return []
                    if mode == "within" and left > 1:
                        sgn = 1 if side == "CALL" else -1
                        t_ok = (not self.locked and not self.paused and not self.stale
                                and now.time() < self.s.no_entry_from
                                and now.time() <= (self.spec.last_entry or self.s.last_entry))
                        if t_ok and sgn * (bar.close - sig_close) > 0:
                            counts["confirmed"] += 1
                            self._confirm_pending = (side, sig_close, sig_time, 0, sig_hi, sig_lo, sig_atr)
                            try:
                                return self._fire(bar, ind, side, view)
                            finally:
                                self._confirm_pending = None
                        self._confirm_pending = (side, sig_close, sig_time, left - 1, sig_hi, sig_lo, sig_atr)
                        self._set(State.IDLE, "AWAIT_CONFIRM", f"{side} signal at {sig_close:.2f}, {left - 1} bar(s) left to confirm")
                        return []
                    if left > 1:
                        # still waiting; this bar is not the decision bar
                        self._confirm_pending = (side, sig_close, sig_time, left - 1, sig_hi, sig_lo, sig_atr)
                        self._set(State.IDLE, "AWAIT_CONFIRM", f"{side} signal at {sig_close:.2f}, {left - 1} bar(s) to go")
                        return []
                    self._confirm_pending = None
                    t = now.time()
                    # The live gates again on the decision bar.
                    open_for_entry = (not self.locked and not self.paused and not self.stale
                                      and t < self.s.no_entry_from
                                      and t <= (self.spec.last_entry or self.s.last_entry)
                                      and (self.cooldown_until is None or now >= self.cooldown_until))
                    if open_for_entry:
                        sgn = 1 if side == "CALL" else -1
                        if mode == "any":
                            ok = True
                        elif mode == "body":
                            ok = sgn * (bar.close - bar.open) > 0
                        elif mode == "against":
                            ok = sgn * (bar.close - sig_close) < 0
                        elif mode == "high":
                            ok = bar.close > sig_hi if sgn > 0 else bar.close < sig_lo
                        elif mode == "within":
                            ok = sgn * (bar.close - sig_close) > 0
                        elif mode == "atr":
                            ok = sgn * (bar.close - sig_close) >= float(self_cfg_atr_mult) * (sig_atr or 0.0) > 0
                        else:
                            ok = sgn * (bar.close - sig_close) > 0
                        if ok:
                            counts["confirmed"] += 1
                            self._confirm_pending = (side, sig_close, sig_time, 0, sig_hi, sig_lo, sig_atr)   # read by _fire
                            try:
                                return self._fire(bar, ind, side, view)
                            finally:
                                self._confirm_pending = None
                        counts["failed"] += 1
                        self._set(State.IDLE, "CONFIRM_FAIL",
                                  f"{side} signal at {sig_close:.2f} not confirmed by the close {bar.close:.2f}")
                    else:
                        counts["out_of_window"] += 1
                        self._set(State.IDLE, "CONFIRM_WINDOW",
                                  f"{side} signal at {sig_close:.2f} could not be confirmed inside the window")
                    return []
                out = orig_eval(self, bar, now, ind, view)
                if out and self.position is not None and self.pending == "entry":
                    # The live code just fired: undo it, remember the side and the signal close, decide later.
                    side = self.position.right
                    self.position, self.pending = None, None
                    self._confirm_pending = (side, bar.close, bar.end, wait, bar.high, bar.low, ind.atr.value)
                    counts["signals"] += 1
                    self._set(State.IDLE, "AWAIT_CONFIRM", f"{side} signal at {bar.close:.2f}, waiting {wait} bar(s)")
                    return []
                return out
            Bot._evaluate_flat = _evaluate_flat
        return self

    def __exit__(self, *exc):
        Bot._evaluate_flat, Bot._fire = self.saved


_STRIKES: dict = {}


def recorded_strikes(day: str, underlying: str, right: str) -> list:
    """Strikes this day's recording actually holds for one underlying and right, from the option-*.json names."""
    hit = _STRIKES.get((day, underlying, right))
    if hit is None:
        letter = "C" if right == "CALL" else "P"
        hit = sorted({int(f[-13:-5]) / 1000.0 for f in os.listdir(os.path.join(ROOT, day))
                      if f.startswith(f"option-{underlying}") and f.endswith(".json") and f[-14] == letter})
        _STRIKES[(day, underlying, right)] = hit
    return hit


_ORIG_OCC = engine_mod.occ_symbol
SNAP = {"on": False}
WINDOW = {"s": 60}
_DAY = {"value": None}


def snap_occ_symbol(underlying, expiry, right, strike):
    """occ_symbol, moved to the nearest strike the recording holds, so no entry is unpriceable.

    The replay drops a trade it cannot price, and a later entry drifts off the recorded chain more often
    than an immediate one, so dropping is not neutral between the variants: it deletes the signals that ran
    furthest, which are also the ones immediate entry wins on. Snapping buys a real recorded contract a
    strike or so from the money instead of deleting the signal.
    """
    day = _DAY["value"]
    if day:
        have = recorded_strikes(day, underlying, right)
        if have:
            strike = min(have, key=lambda k: (abs(k - strike), k))
    return _ORIG_OCC(underlying, expiry, right, strike)


def settings_for(cfg: dict) -> Settings:
    # ENTRY_CONFIRM_BARS exercises the real Settings.entry_confirm_bars path in scalpcity/bot.py, so the
    # shipped flag can be checked against this harness's monkey-patched delay_Nbar variants.
    return Settings(daily_loss=DAILY_LOSS, entry_confirm_bars=int(os.environ.get("ENTRY_CONFIRM_BARS", "0")))


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT, timedelta(seconds=WINDOW["s"]), timedelta(seconds=WINDOW["s"]))
    engine_mod.occ_symbol = snap_occ_symbol if SNAP["on"] else _ORIG_OCC
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    patch = Patch(cfg)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
            _DAY["value"] = day
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            eng = Engine(settings_for(cfg), log, ModeledBroker(), quotes)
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
                f = patch.fires.get((day, t["bot"], t["entry"]), {})
                rows.append({"variant": name, "day": day, "bot": t["bot"], "ticker": tk,
                             "entry": t["entry"], "exit": t.get("exit"), "contract": c,
                             "side": "CALL" if len(c) > len(tk) + 6 and c[len(tk) + 6] == "C" else "PUT",
                             "qty": q, "in_px": t.get("in_px"), "out_px": t.get("out_px"),
                             "exit_reason": reason, "pnl": t["pnl"],
                             "signal_time": f.get("signal_time"), "signal_close": f.get("signal_close"),
                             "entry_und": f.get("entry_und"), "entry_atr": f.get("entry_atr")})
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
        "by_side": by_side, "confirm_counts": counts,
        "blocked": blocked, "unpriced_open": sum(1 for r in rows if r["pnl"] is None),
    }


def main():
    global ROOT
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/entry-confirm-ema5-2026-12-18")
    ap.add_argument("--only", default="")
    ap.add_argument("--last-day", default=None)
    ap.add_argument("--root", default=None, help="data root to replay (default: %s)" % ROOT)
    ap.add_argument("--quote-window", type=int, default=60,
                    help="seconds either side of a decision in which a recorded snapshot counts (default 60)")
    ap.add_argument("--snap-strikes", action="store_true",
                    help="choose the nearest strike the recording holds, instead of dropping an unpriceable entry")
    args = ap.parse_args()
    if args.root:
        ROOT = args.root
    SNAP["on"] = bool(args.snap_strikes)
    WINDOW["s"] = int(args.quote_window)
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
        print(f"{name:18} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
              f"win {s['win_pct']:4.1f}% ({_time.time() - t0:.0f}s)", flush=True)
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
