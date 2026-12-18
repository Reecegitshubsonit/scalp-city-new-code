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
  resting_stop   Detection stays exactly as live (close-based), but a STOP or TRAIL_STOP exit is priced AT the stop
                 level instead of at the bar-end bid: the recorded bid is corrected back by |delta| x the distance
                 from the exit bar's close to the stop level, using the quoted delta the recorder saved for that
                 contract. Models a resting stop order instead of a market SELL_CLOSE sent after the close.
                 Upper bound, not a fill: see the caveats in the report. `cap: "ask"` clips the corrected fill at
                 the recorded ask of the exit snapshot; the _nocap variants do not clip, because the ask in that
                 snapshot belongs to a later and worse underlying price and is not an upper bound on the bid that
                 existed when the underlying was at the stop level.
  delay_1bar / confirm_1bar / confirm_1bar_body
                 Wait one 1-minute bar after the signal, then enter at that bar's close. delay_1bar enters with no
                 condition (the control for the one-minute delay); confirm_1bar enters only if that close is beyond
                 the signal bar's close in the trade's direction; confirm_1bar_body only if that bar itself closes
                 green (CALL) / red (PUT). An unconfirmed signal is dropped, not retried.
  resting_stop_gamma / resting_stop_nocap / resting_stop_nocap_gamma
                 resting_stop with the convexity term 0.5 x gamma x distance^2 and/or without the ask clip.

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
from scalpcity.bot import Bot, State, effective_stop
from scalpcity.broker import ModeledBroker
from scalpcity.config import BOT_SPECS, TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.triggers import RangeBreak
from scalpcity.types import ET, Fill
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
    "resting_stop": {"resting_stop": True, "cap": "ask"},
    "resting_stop_gamma": {"resting_stop": True, "gamma": True, "cap": "ask"},
    "resting_stop_nocap": {"resting_stop": True},
    "resting_stop_nocap_gamma": {"resting_stop": True, "gamma": True},
    # The physically consistent version: a resting order triggers the moment the level is touched, so detection is
    # intrabar AND the fill is at the level. The resting_stop variants above keep close-based detection, which a
    # resting order cannot do.
    "resting_intrabar": {"resting_stop": True, "intrabar_stop": True},
    "resting_intrabar_gamma": {"resting_stop": True, "intrabar_stop": True, "gamma": True},
    "resting_intrabar_cap": {"resting_stop": True, "intrabar_stop": True, "cap": "ask"},
    # Wait one 1-minute bar after the signal before entering. delay_1bar is the control: it enters on the next bar
    # with no condition at all, so it isolates the cost of being one minute late from any edge in the condition.
    "delay_1bar": {"confirm": "any"},
    "confirm_1bar": {"confirm": "close"},
    "confirm_1bar_body": {"confirm": "body"},
}
DAILY_LOSS = 800.0   # live value; --nocap sets it out of reach to isolate each rule from the loss-room gate
LOCK_KEEP = 0.6   # rules.md: exit level = entry + 0.6 x (best - entry), fitted on two of Nick's panels


class GreekSource:
    """Quoted delta and gamma per contract from the recorder's own snapshots (data/webull/DAY/snapshots.jsonl).

    Same picking rule as SnapshotQuoteSource.get: the first snapshot within 60 s after `ts`, else the newest
    within 60 s before it. Returns (abs(delta), gamma) or None when the recorder saved neither.
    """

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
                                g[sn["symbol"]] = (abs(float(sn["delta"])), float(sn.get("gamma") or 0.0))
                            except (TypeError, ValueError, KeyError):
                                pass
                        rows.append((date_from_iso(snap["recorded_at"]), g))
            self._days[day] = sorted(rows, key=lambda r: r[0])
        return self._days[day]

    def get(self, contract: str, ts):
        day = ts.astimezone(ET).date().isoformat()
        rows = [(t, g[contract]) for t, g in self._load(day) if contract in g]
        later = [r for r in rows if ts <= r[0] <= ts + timedelta(seconds=60)]
        earlier = [r for r in rows if ts - timedelta(seconds=60) <= r[0] < ts]
        pick = later[0] if later else (earlier[-1] if earlier else None)
        return pick[1] if pick else None


def date_from_iso(s: str):
    from datetime import datetime as _dt
    return _dt.fromisoformat(s)


class RestingStopBroker(ModeledBroker):
    """ModeledBroker, except a stop exit is priced at the stop level rather than at the bar-end bid.

    The engine sends SELL_CLOSE after the bar closes, so the recorded bid already reflects the overshoot past the
    stop. A resting stop order would have triggered at the level. This adds the premium back:

        fill = bid + |delta| x dist                      (+ 0.5 x gamma x dist^2 when `gamma`)
        dist = max(0, sgn x (stop_level - close_of_exit_bar))      in underlying dollars

    and never above the quoted ask (a seller cannot beat the offer). Only STOP and TRAIL_STOP are corrected;
    TIME, TARGET and every premium-based exit keep the real bid. `levels` is filled in by the Patch below.
    """
    source = "modeled"

    def __init__(self, greeks: GreekSource, levels: dict, use_gamma: bool, stats: dict, cap: str | None):
        self.greeks, self.levels, self.use_gamma, self.stats, self.cap = greeks, levels, use_gamma, stats, cap

    def execute(self, intent, contract, quote, ts):
        if intent.kind != "SELL_CLOSE" or intent.reason not in ("STOP", "TRAIL_STOP"):
            return super().execute(intent, contract, quote, ts)
        got = self.levels.get(intent.bot_id)
        g = self.greeks.get(contract, ts)
        if got is None or g is None:
            self.stats["skipped"] = self.stats.get("skipped", 0) + 1
            return super().execute(intent, contract, quote, ts)
        stop, sgn = got
        dist = max(0.0, sgn * (stop - intent.und_price))
        delta, gamma = g
        add = delta * dist + (0.5 * gamma * dist * dist if self.use_gamma else 0.0)
        price = quote.bid + add
        if self.cap == "ask":
            price = min(quote.ask, price)
        if price <= 0:
            return None
        self.stats["corrected"] = self.stats.get("corrected", 0) + 1
        self.stats["added_premium"] = self.stats.get("added_premium", 0.0) + (price - quote.bid)
        self.stats["dist"] = self.stats.get("dist", 0.0) + dist
        self.stats["over_ask"] = self.stats.get("over_ask", 0) + (1 if quote.bid + add > quote.ask else 0)
        return Fill(intent.bot_id, intent.kind, contract, intent.qty, round(price, 2), self.source, ts)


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
        self.levels: dict = {}          # bot_id -> (stop level in force at the exit, sgn)
        self.greeks = GreekSource(ROOT)
        self.stats: dict = {}           # RestingStopBroker counters, accumulated over every day

    def broker(self):
        """RestingStopBroker for the resting_stop variants, the live ModeledBroker otherwise."""
        if not self.cfg.get("resting_stop"):
            return ModeledBroker()
        return RestingStopBroker(self.greeks, self.levels, bool(self.cfg.get("gamma")), self.stats,
                                 self.cfg.get("cap"))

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
        self.saved = (Bot._manage, Bot._side, Bot._evaluate_flat, engine_mod._TRIGGERS["range"], engine_mod.BOT_SPECS)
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

        if cfg.get("resting_stop"):
            inner_rs = orig_manage

            def _manage(self, bar, now, ind):
                out = inner_rs(self, bar, now, ind)
                # After the live close-based decision: the trail has been updated with this bar's close, so
                # effective_stop() is the level that was actually in force when the exit fired.
                p = self.position
                if p is not None and self.exit_reason in ("STOP", "TRAIL_STOP"):
                    patch.levels[self.bot_id] = (effective_stop(p), 1 if p.right == "CALL" else -1)
                return out
            Bot._manage = _manage
            orig_manage = _manage

        if cfg.get("confirm"):
            mode = cfg["confirm"]
            orig_eval = Bot._evaluate_flat

            def _evaluate_flat(self, bar, now, ind, view):
                pend = getattr(self, "_confirm_pending", None)
                if pend is not None:
                    self._confirm_pending = None
                    side, sig_close = pend
                    t = now.time()
                    # The live gates again on the confirmation bar: a signal on the last allowed bar never enters.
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
                        else:
                            ok = sgn * (bar.close - sig_close) > 0
                        if ok:
                            # Entry price, stop, target and size all come from THIS bar, as a live entry here would.
                            return self._fire(bar, ind, side, view)
                        self._set(State.IDLE, "CONFIRM_FAIL",
                                  f"{side} signal at {sig_close:.2f} not confirmed by the next bar close {bar.close:.2f}")
                    else:
                        self._set(State.IDLE, "CONFIRM_WINDOW", f"{side} signal at {sig_close:.2f} could not be confirmed in the window")
                    return []
                out = orig_eval(self, bar, now, ind, view)
                if out and self.position is not None and self.pending == "entry":
                    # The live code just fired. Undo it, remember the side and the signal close, decide next bar.
                    side = self.position.right
                    self.position, self.pending = None, None
                    self._confirm_pending = (side, bar.close)
                    self._set(State.IDLE, "AWAIT_CONFIRM", f"{side} signal at {bar.close:.2f}, waiting one bar for confirmation")
                    return []
                return out
            Bot._evaluate_flat = _evaluate_flat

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
        Bot._manage, Bot._side, Bot._evaluate_flat, engine_mod._TRIGGERS["range"], engine_mod.BOT_SPECS = self.saved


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
    patch = Patch(cfg, quotes)
    with patch:
        for day in days:
            i = all_days.index(day)
            use = all_days[max(0, i - 2): i + 1]
            bars = {t: [b for d in use for b in stock_bars(ROOT, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            broker = patch.broker()
            eng = Engine(settings_for(cfg), log, broker, quotes)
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
    if patch.stats:
        print(f"  resting-stop fills: {patch.stats.get('corrected', 0)} corrected, "
              f"{patch.stats.get('skipped', 0)} left at the bid (no level or no greeks), "
              f"{patch.stats.get('over_ask', 0)} above the recorded ask, "
              f"mean added premium {patch.stats.get('added_premium', 0.0) / max(1, patch.stats.get('corrected', 0)):.3f}, "
              f"mean distance {patch.stats.get('dist', 0.0) / max(1, patch.stats.get('corrected', 0)):.3f} underlying $")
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
