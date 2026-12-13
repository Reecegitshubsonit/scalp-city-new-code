"""Nick Fischer parity simulations: replay every recorded Webull paper day through the real Scalp City engine, with
Nick's rules switched on one at a time, priced from the real bid/ask the recorder saved.

Research only. Nothing in scalpcity/ is edited: each variant patches the engine inside this process
(Bot._manage, Bot._side, the range trigger and the bot specs) and restores it afterwards.

Variants (see VARIANTS below):
  baseline       V2 exactly as live: 1 ATR stop, 1.5 ATR trail armed at 0.5 ATR, no target, entries until 10:59 ET.
  calls_only     Nick's NO BEARS: any signal that would buy a put is skipped. Trend filter kept.
  window_14      Entries allowed until 13:59 ET on every bot (Nick checks 10:00-14:00). Live keeps 10:59.
  range_bufK     Range bot fires only when the close clears the 9:30-9:45 range by K x the 5-minute ATR (Nick: 0.3).
  pct_lockL      Nick's percent lock: arms when bid >= entry x (1+L); then exits when bid <= entry + 0.6 x (best bid - entry).
  tp_1.25        Option take-profit at bid >= 1.25 x entry.
  giveback_1.5   Nick's ATR trail instead of V2's: arms once a close is 1.5 entry-ATR in favour, exits on a close back
                 at half the best excursion from entry. 1 ATR initial stop kept.
  nick_exits     pct_lock 1.5% + tp 1.25 + giveback 1.5.
  nick_all_11    nick_exits + calls_only + range_buf0.3, live 11:00 cutoff kept (Reece's choice).
  nick_all_14    nick_all_11 with entries until 13:59.
  intrabar_stop  The stop and the armed trail are checked against bar.low (CALL) / bar.high (PUT) instead of bar.close,
                 using the trail level as of the previous close. Same 1 ATR distance, same entries. The exit still
                 fills from the snapshot quote at that bar's end, so this measures earlier detection only, NOT a
                 resting stop order filling at the stop level.
  intrabar_tight0.75 / intrabar_tight0.5
                 intrabar_stop with the initial stop at 0.75 / 0.5 ATR, to check the claim that a closer stop does not
                 shrink the overshoot.
  stop_0.75 / stop_0.5
                 Close-based as live, initial stop at 0.75 / 0.5 ATR. The control for the two above.

Premium exits are checked once per 1-minute bar close against the newest recorded snapshot at or before the bar end
(+10 s for the recorder's lag), never a later one. Exit and entry fills use the same SnapshotQuoteSource rule as
scripts/replay_webull.py. The modeled broker charges no fees.

Usage: .venv/bin/python backtest/nick_parity.py [--out reports/nick-parity-2026-12-04] [--only baseline,calls_only]
"""
import argparse
import csv
import dataclasses
import json
import os
import statistics
import sys
import time as _time
from datetime import date, time, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity import engine as engine_mod
from scalpcity.bot import Bot, effective_stop
from scalpcity.broker import ModeledBroker
from scalpcity.config import BOT_SPECS, TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.triggers import RangeBreak
from scalpcity.types import ET
from replay_webull import stock_bars, trades as pair_trades

ROOT = "data/webull"
FIRST_SNAPSHOT_DAY = "2026-10-14"

VARIANTS = {
    "baseline": {},
    "calls_only": {"calls_only": True},
    "window_14": {"window_end": time(13, 59)},
    "range_buf0.15": {"range_buf": 0.15},
    "range_buf0.3": {"range_buf": 0.3},
    "pct_lock1.5": {"pct_lock": 0.015},
    "pct_lock5": {"pct_lock": 0.05},
    "tp_1.25": {"tp": 1.25},
    "giveback_1.5": {"giveback": 1.5},
    "nick_exits": {"pct_lock": 0.015, "tp": 1.25, "giveback": 1.5},
    "nick_all_11": {"pct_lock": 0.015, "tp": 1.25, "giveback": 1.5, "calls_only": True, "range_buf": 0.3},
    "nick_all_14": {"pct_lock": 0.015, "tp": 1.25, "giveback": 1.5, "calls_only": True, "range_buf": 0.3,
                    "window_end": time(13, 59)},
    "intrabar_stop": {"intrabar_stop": True},
    "intrabar_tight0.75": {"intrabar_stop": True, "stop_atr": 0.75},
    "intrabar_tight0.5": {"intrabar_stop": True, "stop_atr": 0.5},
    "stop_0.75": {"stop_atr": 0.75},
    "stop_0.5": {"stop_atr": 0.5},
}
DAILY_LOSS = 800.0   # live value; --nocap sets it out of reach to isolate each rule from the loss-room gate
LOCK_KEEP = 0.6   # rules.md: exit level = entry + 0.6 x (best - entry), fitted on two of Nick's panels


class RangeBreakBuffer(RangeBreak):
    """RangeBreak whose levels are pushed out by `buf` x a 14-period Wilder ATR of 5-minute bars built from the 1-minute
    bars the trigger sees (warm-up days included). Formation and retry logic are the live trigger's own."""
    buf = 0.3

    def __init__(self, *a, **k):
        self._b5 = None          # (bucket start, high, low, close) of the 5-minute bar being built
        self._prev5_close = None
        self._atr5 = None
        self._n5 = 0
        super().__init__(*a, **k)

    def _feed5(self, bar):
        start = bar.ts.replace(minute=bar.ts.minute - bar.ts.minute % 5, second=0, microsecond=0)
        if self._b5 is not None and self._b5[0] != start:
            _, h, l, c = self._b5
            tr = h - l if self._prev5_close is None else max(h - l, abs(h - self._prev5_close), abs(l - self._prev5_close))
            self._n5 += 1
            self._atr5 = tr if self._atr5 is None else (self._atr5 * 13 + tr) / 14
            self._prev5_close = c
            self._b5 = None
        if self._b5 is None:
            self._b5 = (start, bar.high, bar.low, bar.close)
        else:
            s, h, l, _ = self._b5
            self._b5 = (s, max(h, bar.high), min(l, bar.low), bar.close)

    def update(self, bar, ind):
        self._feed5(bar)
        t = bar.ts.time()
        if self.start <= t < self.end or self.hi is None:
            return super().update(bar, ind)
        b = self.buf * (self._atr5 or 0.0)
        hi, lo = self.hi, self.lo
        self.hi, self.lo = hi + b, lo - b   # a close inside the buffer counts as still inside the range
        try:
            return super().update(bar, ind)
        finally:
            self.hi, self.lo = hi, lo


class Patch:
    """Apply one variant's rules to the engine classes; undo on exit."""

    def __init__(self, cfg: dict, quotes: SnapshotQuoteSource):
        self.cfg, self.quotes = cfg, quotes

    def decision_bid(self, contract, ts):
        day = ts.astimezone(ET).date().isoformat()
        best = None
        for t, q in self.quotes._load(day):
            if t > ts + timedelta(seconds=10):
                break
            if t >= ts - timedelta(seconds=90) and contract in q:
                best = q[contract]
        try:
            bid = float(best[0]) if best else 0.0
        except (TypeError, ValueError):
            bid = 0.0
        return bid if bid > 0 else None

    def __enter__(self):
        cfg, patch = self.cfg, self
        self.saved = (Bot._manage, Bot._side, engine_mod._TRIGGERS["range"], engine_mod.BOT_SPECS)
        orig_manage, orig_side = Bot._manage, Bot._side

        if cfg.get("calls_only"):
            def _side(self, signal, ind):
                s = orig_side(self, signal, ind)
                return s if s == "CALL" else None
            Bot._side = _side

        if cfg.get("range_buf") is not None:
            RangeBreakBuffer.buf = cfg["range_buf"]
            engine_mod._TRIGGERS["range"] = RangeBreakBuffer

        if cfg.get("window_end"):
            engine_mod.BOT_SPECS = {k: dataclasses.replace(v, last_entry=cfg["window_end"] if v.last_entry else None)
                                    for k, v in BOT_SPECS.items()}

        if cfg.get("intrabar_stop"):
            inner = orig_manage

            def _manage(self, bar, now, ind):
                p = self.position
                # The stop level as of the PREVIOUS bar close: the live trail only moves on a close, and this bar's
                # close does not exist while the bar is trading. Breach is bar.low for a CALL, bar.high for a PUT.
                if p is not None and not self.exit_reason and now.astimezone(ET).time() < self.s.flat_by:
                    sgn = 1 if p.right == "CALL" else -1
                    stop = effective_stop(p)
                    touch = bar.low if sgn > 0 else bar.high
                    if sgn * (touch - stop) <= 0:
                        why = "TRAIL_STOP" if stop != p.stop_und else "STOP"
                        p.exit_win = why == "TRAIL_STOP" and sgn * (stop - p.entry_und) >= 0
                        remember = getattr(self.trigger, "on_trade_exit", None)
                        if remember is not None and not p.exit_win:
                            remember(p.right, "STOP")
                        self.exit_reason = why
                return inner(self, bar, now, ind)
            Bot._manage = _manage
            orig_manage = _manage   # so a later exit patch wraps this one

        lock, tp, gb = cfg.get("pct_lock"), cfg.get("tp"), cfg.get("giveback")
        if lock or tp or gb:
            def _manage(self, bar, now, ind):
                p = self.position
                if p is not None and p.entry_price and not self.exit_reason and now.astimezone(ET).time() < self.s.flat_by:
                    sgn = 1 if p.right == "CALL" else -1
                    why = None
                    if lock or tp:
                        bid = patch.decision_bid(p.contract, bar.end)
                        if bid is not None:
                            p._best_bid = max(getattr(p, "_best_bid", bid), bid)
                            if tp and bid >= p.entry_price * tp:
                                why = "TP"
                            elif lock and p._best_bid >= p.entry_price * (1 + lock) and \
                                    bid <= p.entry_price + LOCK_KEEP * (p._best_bid - p.entry_price):
                                why = "PCT_LOCK"
                    if gb and not why:
                        best = getattr(p, "_gb_best", p.entry_und)
                        best = max(best, bar.close) if sgn > 0 else min(best, bar.close)
                        p._gb_best = best
                        if sgn * (best - p.entry_und) >= gb * (p.entry_atr or 0.0) > 0:
                            level = p.entry_und + 0.5 * (best - p.entry_und)
                            if sgn * (bar.close - level) <= 0:
                                why = "GIVEBACK"
                    if why:
                        self.exit_reason = why
                return orig_manage(self, bar, now, ind)
            Bot._manage = _manage
        return self

    def __exit__(self, *exc):
        Bot._manage, Bot._side, engine_mod._TRIGGERS["range"], engine_mod.BOT_SPECS = self.saved


def settings_for(cfg: dict) -> Settings:
    s = Settings(daily_loss=DAILY_LOSS)   # live: --daily-loss 800 engine-wide, QQQ exempt
    if cfg.get("window_end"):
        e = cfg["window_end"]
        s = dataclasses.replace(s, last_entry=e, no_entry_from=time(e.hour, e.minute + 1) if e.minute < 59 else time(e.hour + 1, 0))
    if cfg.get("stop_atr") is not None:
        s = dataclasses.replace(s, stop_atr=cfg["stop_atr"])
    if cfg.get("giveback"):
        s = dataclasses.replace(s, trail_enabled=False, target_atr=1e6)   # Nick's trail replaces V2's; no fixed target
    return s


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    rows, blocked = [], {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    with Patch(cfg, quotes):
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            eng = Engine(settings_for(cfg), log, ModeledBroker(), quotes)
            run_replay(eng, ReplayFeed(bars), date.fromisoformat(day))
            evs = log.read(date.fromisoformat(day))
            for e in evs:
                if e.get("kind") == "order_rejected":
                    blocked[e.get("reason_code")] = blocked.get(e.get("reason_code"), 0) + 1
            # exit reason and filled qty per closed trade, in the same order pair_trades() closes them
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
    b = [x for x in b if x.ts.astimezone(ET).date().isoformat() == day and time(9, 30) <= x.ts.astimezone(ET).time() < time(16, 0)]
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
    by_reason = {}
    for r in closed:
        k = r["exit_reason"] or "?"
        c, s = by_reason.get(k, (0, 0.0))
        by_reason[k] = (c + 1, s + r["pnl"])
    q = [r for r in closed if r["ticker"] == "QQQ"]
    per_contract = [r["pnl"] / r["qty"] for r in q if r["qty"]]
    after11 = [r for r in closed if r["entry"] >= "11:00"]
    return {
        "variant": name, "trades": n, "trade_change": n - base_count if base_count is not None else 0,
        "net": round(tot), "per_trade": round(per, 1), "t": round(t, 2),
        "half1_per_trade": round(avg(h1), 1), "half2_per_trade": round(avg(h2), 1),
        "up_days_per_trade": round(avg(up), 1), "up_trades": len(up),
        "down_days_per_trade": round(avg(dn), 1), "down_trades": len(dn),
        "worst_trade": round(min((r["pnl"] for r in closed), default=0)), "worst_day": round(min(daily.values(), default=0)),
        "best_day": round(max(daily.values(), default=0)), "losing_days": sum(1 for v in daily.values() if v < 0),
        "qqq_trades": len(q), "qqq_net": round(sum(r["pnl"] for r in q)),
        "qqq_per_contract": round(sum(per_contract) / len(per_contract), 1) if per_contract else 0.0,
        "after_11_trades": len(after11), "after_11_net": round(sum(r["pnl"] for r in after11)),
        "win_pct": round(100 * sum(1 for r in closed if r["pnl"] > 0) / n, 1) if n else 0.0,
        "by_reason": {k: {"trades": c, "net": round(s)} for k, (c, s) in sorted(by_reason.items())},
        "blocked": blocked, "unpriced_open": sum(1 for r in rows if r["pnl"] is None),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/nick-parity-2026-12-04")
    ap.add_argument("--only", default="")
    ap.add_argument("--nocap", action="store_true")
    ap.add_argument("--last-day", default=None, help="last day to include (default: newest complete day)")
    args = ap.parse_args()
    global DAILY_LOSS
    if args.nocap:
        DAILY_LOSS = 1e9
    all_days = sorted(d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)))
    last = args.last_day or (all_days[-2] if all_days[-1] == date.today().isoformat() else all_days[-1])
    days = [d for d in all_days if FIRST_SNAPSHOT_DAY <= d <= last and os.path.exists(os.path.join(ROOT, d, "snapshots.jsonl"))]
    names = [n for n in VARIANTS if not args.only or n in args.only.split(",")]
    os.makedirs(args.out, exist_ok=True)
    updown = {d: qqq_day_return(d) for d in days}
    json.dump({"days": days, "variants": {n: {k: str(v) for k, v in VARIANTS[n].items()} for n in names},
               "lock_keep": LOCK_KEEP, "daily_loss": DAILY_LOSS, "settings_base": {k: str(v) for k, v in dataclasses.asdict(Settings()).items()},
               "qqq_day_return": updown}, open(os.path.join(args.out, "params.json"), "w"), indent=1)
    all_rows, sums = [], []
    base_count = None
    for name in names:
        t0 = _time.time()
        rows, blocked, missing = run_variant(name, VARIANTS[name], days, all_days, args.out)
        all_rows += rows
        s = summarize(name, rows, blocked, days, updown, base_count)
        s["unpriced_contracts"] = len(missing)
        if name == "baseline":
            base_count = s["trades"]
            s["trade_change"] = 0
        sums.append(s)
        print(f"{name:14} trades {s['trades']:4} net {s['net']:+7} per {s['per_trade']:+7.1f} t {s['t']:+.2f} "
              f"({_time.time() - t0:.0f}s)", flush=True)
    with open(os.path.join(args.out, "trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    json.dump(sums, open(os.path.join(args.out, "summary.json"), "w"), indent=1)
    with open(os.path.join(args.out, "daily.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["day", "qqq_return_pct"] + names)
        for d in days:
            w.writerow([d, round(100 * updown[d], 2)] + [round(sum(r["pnl"] for r in all_rows if r["variant"] == n and r["day"] == d and r["pnl"] is not None)) for n in names])
    print(f"written: {args.out}")


if __name__ == "__main__":
    main()
