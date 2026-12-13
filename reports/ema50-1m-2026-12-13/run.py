"""EMA50 brain on 1-minute bars instead of 5-minute blocks, with and without the trend filter.

Replays every recorded Webull paper day through the real Scalp City engine, priced from the bid/ask the recorder
saved, exactly like backtest/nick_parity.py. Research only: nothing in scalpcity/ is edited. Each variant patches
engine_mod._TRIGGERS["ema50"], engine_mod.BOT_SPECS and Bot._qty in this process and restores them afterwards.

Variants:
  baseline            live rules: Ema50Cross5m, side="own", entries 10:00-10:59 ET, 1 ATR stop on the 5-minute ATR,
                      1.5 ATR trail armed at 0.5, quantity shrunk by atr_1m / atr_5m.
  ema50_1m            _TRIGGERS["ema50"] = Ema50Cross (scalpcity/triggers.py:148, the 1-minute class the live engine
                      does not use). Everything else unchanged. Its TriggerView.atr is None, so Bot._fire falls back
                      to the 1-minute ATR for the stop AND Bot._qty leaves quantity at Settings.contracts = 10.
  ema50_1m_sizematched
                      ema50_1m, quantity forced back to the baseline's rule: the trigger keeps its own 5-minute ATR
                      purely for sizing (max(1, round(contracts * atr_1m / atr_5m))), so the P&L difference against
                      baseline is not just leverage. The stop stays on the 1-minute ATR.
  ema50_1m_trend      ema50_1m with BOT_SPECS["ema50"].side flipped "own" -> "trend": the cross must agree with
                      EMA9/EMA21 or Bot._side skips it. The spec is patched, not the method.
  ema50_5m_trend      the live 5-minute brain with side="trend". Control that separates "1-minute helped" from
                      "the trend filter helped".

The whole engine runs (VWAP, EMA50 and Range bots on QQQ/SPY/IWM), because that is what live does and the engine-wide
daily loss cap is shared. Summaries are reported for the EMA50 bots alone AND for the whole engine; --nocap puts the
loss cap out of reach, which also removes nearly all cross-bot contamination.

Usage: .venv/bin/python reports/ema50-1m-2026-12-13/run.py [--out DIR] [--only baseline,ema50_1m] [--nocap]
"""
import argparse
import csv
import dataclasses
import json
import os
import statistics
import sys
import time as _time
from datetime import date, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
from scalpcity import engine as engine_mod
from scalpcity.bot import Bot
from scalpcity.broker import ModeledBroker
from scalpcity.config import BOT_SPECS, TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.quotes import SnapshotQuoteSource
from scalpcity.replay import ReplayFeed, run_replay
from scalpcity.triggers import Ema50Cross, Ema50Cross5m
from scalpcity.types import ET
from replay_webull import stock_bars, trades as pair_trades

ROOT = "data/webull"
FIRST_SNAPSHOT_DAY = "2026-10-14"
DAILY_LOSS = 800.0   # live value; --nocap sets it out of reach

VARIANTS = {
    "baseline": {},
    "ema50_1m": {"trigger": "1m"},
    "ema50_1m_sizematched": {"trigger": "1m", "size_5m": True},
    "ema50_1m_trend": {"trigger": "1m", "ema50_side": "trend"},
    "ema50_5m_trend": {"ema50_side": "trend"},
}


class Ema50Cross1mSized(Ema50Cross):
    """The 1-minute EMA50 cross, plus a 14-period Wilder ATR of 5-minute bars kept only for sizing.

    The trigger's TriggerView still carries atr=None, so the stop and target stay on the 1-minute ATR; `size_atr`
    is read by the patched Bot._qty so quantity matches what the 5-minute baseline would have traded.
    """

    def __init__(self, *a, **k):
        self._b5 = None            # (bucket start, high, low, close) of the 5-minute bar being built
        self._prev5_close = None
        self.size_atr = None
        super().__init__(*a, **k)

    def _feed5(self, bar) -> None:
        start = bar.ts.replace(minute=bar.ts.minute - bar.ts.minute % 5, second=0, microsecond=0)
        if self._b5 is not None and self._b5[0] != start:
            _, h, l, c = self._b5
            tr = h - l if self._prev5_close is None else max(h - l, abs(h - self._prev5_close), abs(l - self._prev5_close))
            self.size_atr = tr if self.size_atr is None else (self.size_atr * 13 + tr) / 14
            self._prev5_close = c
            self._b5 = None
        if self._b5 is None:
            self._b5 = (start, bar.high, bar.low, bar.close)
        else:
            s, h, l, _ = self._b5
            self._b5 = (s, max(h, bar.high), min(l, bar.low), bar.close)

    def warm_up(self, bars) -> None:
        """Prior-session 1-minute bars, oldest first: warm the 5-minute sizing ATR only. Never a signal."""
        for bar in bars:
            self._feed5(bar)

    def update(self, bar, ind):
        self._feed5(bar)
        return super().update(bar, ind)


class Patch:
    """Apply one variant's rules to the engine classes; undo on exit. Also collects per-entry stop distances."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.fires: list = []   # (day, bot_id, HH:MM, qty, stop distance in underlying $, 1-minute ATR at entry)

    def __enter__(self):
        cfg, patch = self.cfg, self
        self.saved = (engine_mod._TRIGGERS["ema50"], engine_mod.BOT_SPECS, Bot._qty, Bot._fire)
        orig_qty, orig_fire = Bot._qty, Bot._fire

        if cfg.get("trigger") == "1m":
            engine_mod._TRIGGERS["ema50"] = Ema50Cross1mSized if cfg.get("size_5m") else Ema50Cross

        if cfg.get("ema50_side"):
            engine_mod.BOT_SPECS = {k: (dataclasses.replace(v, side=cfg["ema50_side"]) if k == "ema50" else v)
                                    for k, v in BOT_SPECS.items()}

        if cfg.get("size_5m"):
            def _qty(self, ind, view=None):
                own = getattr(self.trigger, "size_atr", None)
                if not own:
                    return orig_qty(self, ind, view)
                atr1 = ind.atr.value
                if not atr1 or atr1 <= 0:
                    q = self.s.ema50_fallback_contracts
                    return q, f", qty {q} (fallback: no 1m ATR)"
                q = max(1, min(self.s.contracts, int(self.s.contracts * atr1 / own + 0.5)))
                return q, f", qty {q} (size-matched: 1m ATR {atr1:.3f} / 5m ATR {own:.3f})"
            Bot._qty = _qty

        def _fire(self, bar, ind, side, view=None):
            out = orig_fire(self, bar, ind, side, view)
            p = self.position
            if p is not None:
                # Bars are America/New_York-aware, and EventLog keys on bar.end, so this matches pair_trades' entry key.
                end = bar.end.astimezone(ET)
                patch.fires.append((end.date().isoformat(), self.bot_id, end.strftime("%H:%M"), p.qty,
                                    round(abs(p.entry_und - p.stop_und), 4), ind.atr.value))
            return out
        Bot._fire = _fire
        return self

    def __exit__(self, *exc):
        engine_mod._TRIGGERS["ema50"], engine_mod.BOT_SPECS, Bot._qty, Bot._fire = self.saved


def settings_for(cfg: dict) -> Settings:
    return Settings(daily_loss=DAILY_LOSS)


def run_variant(name, cfg, days, all_days, out):
    quotes = SnapshotQuoteSource(ROOT)
    rows, blocked, skips = [], {}, {}
    logdir = os.path.join(out, "logs", name)
    os.makedirs(logdir, exist_ok=True)
    patch = Patch(cfg)
    with patch:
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
                if e.get("kind") == "state_change" and e.get("reason_code") == "TREND_FILTER_SKIP":
                    skips[e.get("bot")] = skips.get(e.get("bot"), 0) + 1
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
    stops = {(d, b, t): dist for d, b, t, _q, dist, _a in patch.fires}
    for r in rows:
        r["stop_dist"] = stops.get((r["day"], r["bot"], r["entry"]))
    return rows, blocked, skips, quotes.missing


def qqq_day_return(day):
    b = stock_bars(ROOT, "QQQ", day)
    b = [x for x in b if x.ts.astimezone(ET).date().isoformat() == day and time(9, 30) <= x.ts.astimezone(ET).time() < time(16, 0)]
    return (b[-1].close / b[0].open - 1) if b else 0.0


def stats(closed, days):
    """net, per-trade, t, both halves and the medians, for whatever subset of trades is passed in."""
    n = len(closed)
    if not n:
        return {"trades": 0, "net": 0, "per_trade": 0.0, "t": 0.0, "half1_per_trade": 0.0, "half2_per_trade": 0.0,
                "win_pct": 0.0, "median_stop_dist": None, "median_qty": None}
    tot = sum(r["pnl"] for r in closed)
    per = tot / n
    sd = statistics.pstdev([r["pnl"] for r in closed]) if n > 1 else 0.0
    half = len(days) // 2
    h1 = [r for r in closed if r["day"] in days[:half]]
    h2 = [r for r in closed if r["day"] in days[half:]]
    avg = lambda xs: round(sum(r["pnl"] for r in xs) / len(xs), 1) if xs else 0.0
    dists = [r["stop_dist"] for r in closed if r.get("stop_dist") is not None]
    qtys = [r["qty"] for r in closed if r.get("qty")]
    return {"trades": n, "net": round(tot), "per_trade": round(per, 1),
            "t": round(per / (sd / n ** 0.5), 2) if sd else 0.0,
            "half1_trades": len(h1), "half1_per_trade": avg(h1),
            "half2_trades": len(h2), "half2_per_trade": avg(h2),
            "win_pct": round(100 * sum(1 for r in closed if r["pnl"] > 0) / n, 1),
            "median_stop_dist": round(statistics.median(dists), 3) if dists else None,
            "median_qty": statistics.median(qtys) if qtys else None,
            "worst_trade": round(min(r["pnl"] for r in closed)),
            "best_trade": round(max(r["pnl"] for r in closed))}


def summarize(name, rows, blocked, skips, days):
    closed = [r for r in rows if r["pnl"] is not None]
    ema = [r for r in closed if r["bot"].endswith("-EMA50")]
    out = {"variant": name, "ema50": stats(ema, days), "engine": stats(closed, days),
           "ema50_by_ticker": {t: stats([r for r in ema if r["ticker"] == t], days) for t in TICKERS},
           "ema50_by_exit": {}, "trend_filter_skips": skips, "blocked": blocked,
           "unpriced_open": sum(1 for r in rows if r["pnl"] is None)}
    for r in ema:
        k = r["exit_reason"] or "?"
        c, s = out["ema50_by_exit"].get(k, (0, 0.0))
        out["ema50_by_exit"][k] = (c + 1, s + r["pnl"])
    out["ema50_by_exit"] = {k: {"trades": c, "net": round(s)} for k, (c, s) in sorted(out["ema50_by_exit"].items())}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("reports", "ema50-1m-2026-12-13"))
    ap.add_argument("--only", default="")
    ap.add_argument("--nocap", action="store_true")
    ap.add_argument("--last-day", default=None)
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
               "daily_loss": DAILY_LOSS, "nocap": bool(args.nocap),
               "settings_base": {k: str(v) for k, v in dataclasses.asdict(Settings()).items()},
               "qqq_day_return": updown}, open(os.path.join(args.out, "params.json"), "w"), indent=1)
    all_rows, sums = [], []
    for name in names:
        t0 = _time.time()
        rows, blocked, skips, missing = run_variant(name, VARIANTS[name], days, all_days, args.out)
        all_rows += rows
        s = summarize(name, rows, blocked, skips, days)
        s["unpriced_contracts"] = len(missing)
        sums.append(s)
        e = s["ema50"]
        print(f"{name:22} EMA50 trades {e['trades']:4} net {e['net']:+7} per {e['per_trade']:+7.1f} "
              f"t {e['t']:+.2f} med_stop {e['median_stop_dist']} med_qty {e['median_qty']} "
              f"| engine net {s['engine']['net']:+7} ({_time.time() - t0:.0f}s)", flush=True)
    with open(os.path.join(args.out, "trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    json.dump(sums, open(os.path.join(args.out, "summary.json"), "w"), indent=1)
    with open(os.path.join(args.out, "daily.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["day", "qqq_return_pct"] + [f"{n}_ema50" for n in names] + [f"{n}_engine" for n in names])
        for d in days:
            ema = [round(sum(r["pnl"] for r in all_rows if r["variant"] == n and r["day"] == d
                             and r["bot"].endswith("-EMA50") and r["pnl"] is not None)) for n in names]
            eng = [round(sum(r["pnl"] for r in all_rows if r["variant"] == n and r["day"] == d
                             and r["pnl"] is not None)) for n in names]
            w.writerow([d, round(100 * updown[d], 2)] + ema + eng)
    print(f"written: {args.out}")


if __name__ == "__main__":
    main()
