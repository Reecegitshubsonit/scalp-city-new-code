#!/usr/bin/env python
"""Do the entry gates from reports/entry-signal-screen-2026-12-18 survive a real replay?

Replays recorded paper days through the new-code engine, priced from the bid/ask its recorder saved,
and applies each gate as a veto on the entry the live code would have taken.

Research only. Nothing in scalpcity/ is edited: each variant patches Bot._evaluate_flat and Bot._manage
inside this process and restores them afterwards, the same way backtest/entry_confirm.py does.

Gates (thresholds pre-registered in reports/gate-backtest-prereg-2026-12-21/prereg.md):
  breadth  both other index tickers must have closed in the trade's direction over the last 5 bars
  slope    session VWAP must have moved <= SLOPE_CUT x entry ATR the trade's way over the last 10 bars
  beN      the stop moves to the entry price once the underlying has travelled N ATR in favour

    ./backtest/gate_screen.py --root data/webull-ema5 --out reports/gates-<tag>
    ./backtest/gate_screen.py --root ~/scalp-city/data/webull --start 2026-10-14 --end 2026-10-28
"""
import argparse, json, os, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scalpcity.bot import Bot, State
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.types import ET
from replay_webull import stock_bars, trades as pair_trades

DAILY_LOSS = 1_000_000.0   # run_newcode.sh: --daily-loss 1000000, so the cap never binds on this engine
SLOPE_CUT = 0.368          # top-tercile cut fitted on 2026-10-29..2026-11-20 only

VARIANTS = {
    "baseline":      {},
    "breadth":       {"breadth": True},
    "slope":         {"slope": True},
    "breadth_slope": {"breadth": True, "slope": True},
    "be0.50":        {"be": 0.50},
    "be0.75":        {"be": 0.75},
    "be1.00":        {"be": 1.00},
    "all":           {"breadth": True, "slope": True, "be": 0.75},
}

# filled per day: ticker -> {bar start minute -> dict(c=close, vwap=session vwap through that bar)}
MARKET: dict = {}


def load_market(root, day, all_days):
    """Close and running session VWAP per minute, per ticker, for one day."""
    MARKET.clear()
    for t in TICKERS:
        series, pv, vol = {}, 0.0, 0.0
        for b in stock_bars(root, t, day):
            et = b.ts.astimezone(ET)
            if et.date().isoformat() != day:
                continue
            pv += ((b.high + b.low + b.close) / 3) * b.volume
            vol += b.volume
            series[et.hour * 60 + et.minute] = {"c": b.close, "vwap": (pv / vol) if vol else b.close}
        MARKET[t] = series


def breadth_ok(ticker, minute, sgn):
    """Both other tickers closed the trade's way over the last 5 bars. Missing data does not veto."""
    agree = seen = 0
    for other in TICKERS:
        if other == ticker:
            continue
        s = MARKET.get(other) or {}
        if minute not in s or (minute - 5) not in s:
            continue
        seen += 1
        if sgn * (s[minute]["c"] - s[minute - 5]["c"]) > 0:
            agree += 1
    if seen == 0:
        return True, None
    return (agree == seen), agree / seen


def slope_ok(ticker, minute, sgn, atr):
    """Session VWAP has NOT already run the trade's way. Missing data does not veto."""
    s = MARKET.get(ticker) or {}
    if minute not in s or (minute - 10) not in s or not atr:
        return True, None
    v = sgn * (s[minute]["vwap"] - s[minute - 10]["vwap"]) / atr
    return (v <= SLOPE_CUT), v


class Patch:
    """Apply one variant's gates to Bot; undo on exit."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.counts = {"fired": 0, "blocked_breadth": 0, "blocked_slope": 0, "be_armed": 0}

    def __enter__(self):
        self.saved = (Bot._evaluate_flat, Bot._manage)
        cfg, counts = self.cfg, self.counts
        orig_eval, orig_manage = Bot._evaluate_flat, Bot._manage

        if cfg.get("breadth") or cfg.get("slope"):
            def _evaluate_flat(self, bar, now, ind, view):
                out = orig_eval(self, bar, now, ind, view)
                if not (out and self.position is not None and self.pending == "entry"):
                    return out
                sgn = 1 if self.position.right == "CALL" else -1
                et = bar.ts.astimezone(ET)
                minute = et.hour * 60 + et.minute
                atr = ind.atr.value
                if cfg.get("breadth"):
                    ok, frac = breadth_ok(self.ticker, minute, sgn)
                    if not ok:
                        self.position, self.pending = None, None
                        counts["blocked_breadth"] += 1
                        self._set(State.IDLE, "BREADTH_SKIP",
                                  f"{'CALL' if sgn > 0 else 'PUT'} signal skipped: {frac:.0%} of the other indices agree")
                        return []
                if cfg.get("slope"):
                    ok, v = slope_ok(self.ticker, minute, sgn, atr)
                    if not ok:
                        self.position, self.pending = None, None
                        counts["blocked_slope"] += 1
                        self._set(State.IDLE, "VWAP_RUN_SKIP",
                                  f"{'CALL' if sgn > 0 else 'PUT'} signal skipped: VWAP already ran {v:.2f} ATR")
                        return []
                counts["fired"] += 1
                return out
            Bot._evaluate_flat = _evaluate_flat

        arm = cfg.get("be")
        if arm:
            def _manage(self, bar, now, ind):
                p = self.position
                if p is not None and not getattr(self, "_be_done", False):
                    sgn = 1 if p.right == "CALL" else -1
                    a = abs(p.entry_und - p.stop_und) / self.s.stop_atr if self.s.stop_atr else None
                    if a and sgn * (bar.close - p.entry_und) >= arm * a:
                        if sgn * (p.entry_und - p.stop_und) > 0:
                            self.position = p.__class__(**{**p.__dict__, "stop_und": p.entry_und})
                            counts["be_armed"] += 1
                        self._be_done = True
                out = orig_manage(self, bar, now, ind)
                if self.position is None:
                    self._be_done = False
                return out
            Bot._manage = _manage
        return self

    def __exit__(self, *exc):
        Bot._evaluate_flat, Bot._manage = self.saved


def run_variant(name, cfg, root, days, out):
    quotes = SnapshotQuoteSource(root)
    rows = []
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    with Patch(cfg) as patch:
        for i, day in enumerate(days):
            load_market(root, day, days)
            use = days[max(0, i - 2): i + 1]
            bars = {t: [b for d in use for b in stock_bars(root, t, d)] for t in TICKERS}
            log = EventLog(logdir, "replay")
            eng = Engine(Settings(daily_loss=DAILY_LOSS), log, ModeledBroker(), quotes)
            run_replay(eng, ReplayFeed(bars), date.fromisoformat(day))
            evs = log.read(date.fromisoformat(day))
            last_exit = {}
            for e in evs:
                b, code = e.get("bot"), str(e.get("reason_code", ""))
                if e.get("kind") == "state_change" and code.startswith("EXIT_") and code != "EXIT_RETRY":
                    last_exit[b] = code[5:]
            for t in pair_trades(evs):
                rows.append({"variant": name, "day": day, "bot": t["bot"], "entry": t["entry"],
                             "exit": t.get("exit"), "pnl": t["pnl"],
                             "exit_reason": last_exit.get(t["bot"], "")})
    return rows, dict(patch.counts), quotes.missing


def summarise(rows):
    closed = [r for r in rows if r["pnl"] is not None]
    n = len(closed)
    tot = sum(r["pnl"] for r in closed)
    w = sum(1 for r in closed if r["pnl"] > 0)
    return {"trades": n, "pnl": round(tot, 2), "per_trade": round(tot / n, 2) if n else 0.0,
            "win_pct": round(100 * w / n, 1) if n else 0.0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/webull-ema5")
    ap.add_argument("--start", default=None)
    ap.add_argument("--end", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS))
    a = ap.parse_args()
    root = os.path.expanduser(a.root)
    days = sorted(d for d in os.listdir(root)
                  if os.path.isdir(os.path.join(root, d))
                  and os.path.exists(os.path.join(root, d, "snapshots.jsonl")))
    if a.start:
        days = [d for d in days if d >= a.start]
    if a.end:
        days = [d for d in days if d <= a.end]
    os.makedirs(a.out, exist_ok=True)
    out = {"root": root, "days": days, "n_days": len(days), "slope_cut": SLOPE_CUT, "variants": {}}
    allrows = []
    for name in a.variants:
        rows, counts, missing = run_variant(name, VARIANTS[name], root, days, a.out)
        s = summarise(rows)
        s["counts"] = counts
        s["quotes_missing"] = len(missing) if hasattr(missing, "__len__") else missing
        out["variants"][name] = s
        allrows += rows
        print("%-14s %s" % (name, s))
    json.dump(out, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    json.dump(allrows, open(os.path.join(a.out, "trades.json"), "w"), indent=1)
    print("days", len(days), days[0], "->", days[-1])


if __name__ == "__main__":
    main()
