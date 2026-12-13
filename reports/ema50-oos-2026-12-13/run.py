"""Out-of-sample search over the EMA50 trigger, 250 days of 1-minute bars.

Why this exists: on the 41 recorded paper days a variant search is worthless, because the promotion rule there has a
20% false-positive rate (20 coin-flip filters, 4 passed - see reports/ema50-1m-2026-12-13/report.md). The fix is a
set the variant was not chosen on. This script searches a 360-cell grid on
backtest/data/{SPY,QQQ,IWM}_1m_2025-11-17_2026-11-14.json, picks the winner on a training slice only, and reports it
on days it never saw.

Scoring is in 1-minute ATR units per trade ("R" in the repo's other backtests, where 1 ATR = the default stop), net
of the per-ticker round-trip option cost measured in reports/premium-fit-2026-11-17/report.md and carried in
backtest/trail_grid.COST_BY_TICKER (QQQ 0.094, SPY 0.079, IWM 0.313 ATR units). This set has no option snapshots, so
it cannot price real option P&L the way the paper-day replays do; it trades six times the days for that.

Exit is V2's as live: initial stop `stop` x the entry ATR, no fixed target, trail armed once a close is 0.5 entry-ATR
in favour and then held 1.5 x the CURRENT 1-minute ATR behind the best close, ratcheting in the trade's favour only
and never looser than the initial stop. Levels are checked intrabar against the bar's high/low, which is
conservative against live's close-based check; the same convention as backtest/trail_grid.run_exit.

Grid (360 cells), all pre-registered before any result was read:
  signal     1m  = close-vs-EMA50 cross on every 1-minute close (the engine's unused Ema50Cross)
             5m  = cross on completed 5-minute buckets (live Ema50Cross5m), fired on the bar that completes a bucket
  start      09:30 09:45 10:00 10:15 10:30     (live is 10:00, set by hand in commit 1c722d8 with no sweep)
  last entry 10:59 11:59 15:30                 (live is 10:59, backed by the nick-parity window_14 result)
  side       own | trend (cross must agree with EMA9 vs EMA21)
  stop       0.5 0.75 1.0 1.5 2.0 2.6 x the 1-minute ATR  (2.6 is about live's 5-minute-ATR stop width)

Splits:
  1) time split: pick the best cell on the first 150 days, report it on the last 100.
  2) 3-block cross-validation: for each block of ~83 days, pick the best cell on the other two, report it on the
     held-out block.
  3) a null column: the same search run against direction-shuffled signals, to show what the search returns when
     there is nothing to find.

Usage: .venv/bin/python reports/ema50-oos-2026-12-13/run.py [--out DIR] [--suffix 2025-11-17_2026-11-14]
"""
import argparse
import hashlib
import json
import math
import os
import statistics as st
import sys
from datetime import timedelta, time as T

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT_DIR, "backtest"))
os.chdir(ROOT_DIR)
import filters as F
from trail_grid import COST_BY_TICKER, load_range

TICKERS = ("SPY", "QQQ", "IWM")
FLAT = T(15, 55)
COOL = 2                 # minutes, live cooldown_s = 120
TRAIL_ARM, TRAIL_ATR = 0.5, 1.5    # live Settings.trail_arm_atr / trail_atr

SIGNALS = ("1m", "5m")
STARTS = (T(9, 30), T(9, 45), T(10, 0), T(10, 15), T(10, 30))
LASTS = (T(10, 59), T(11, 59), T(15, 30))
SIDES = ("own", "trend")
STOPS = (0.5, 0.75, 1.0, 1.5, 2.0, 2.6)


def cells():
    for sig in SIGNALS:
        for start in STARTS:
            for last in LASTS:
                for side in SIDES:
                    for stop in STOPS:
                        yield {"signal": sig, "start": start, "last": last, "side": side, "stop": stop}


def cell_name(c):
    return f"{c['signal']}|{c['start']:%H:%M}-{c['last']:%H:%M}|{c['side']}|stop{c['stop']}"


def five_minute_signals(rows):
    """Live Ema50Cross5m, on this bar series: EMA50 of completed 5-minute closes, cross between consecutive buckets.

    Returns {row index: "CALL"|"PUT"}. The EMA carries across days, as warm_up does live, but `prev` is cleared at
    each session start so an overnight gap never counts as a cross. A bucket that does not end on the :04/:09/... bar
    updates the EMA and never fires, same as the live trigger's on-time rule.
    """
    out = {}
    ema = F.Ema(50)
    n = 0
    day = None
    prev = None               # (close, level) of this session's last completed bucket
    cur = None                # (bucket start, close) being built
    for k, r in enumerate(rows):
        if r["t"].date() != day:
            day, prev, cur = r["t"].date(), None, None
        minute = r["t"].minute
        start = minute - minute % 5
        if cur is not None and cur[0] != start:
            cur = None        # bucket ended late (a gap): drop it, the live trigger would not fire on it
        cur = (start, r["c"])
        if minute % 5 != 4:
            continue
        level = ema.u(cur[1])
        n += 1
        if prev is not None and n >= 50:
            pc, pl = prev
            if pc < pl and cur[1] > level:
                out[k] = "CALL"
            elif pc > pl and cur[1] < level:
                out[k] = "PUT"
        prev = (cur[1], level)
        cur = None
    return out


def signal_table(ticker, rows, shuffle_seed=None):
    """Per signal timeframe, the list of (row index, direction) the EMA50 trigger produces over the whole file.

    With `shuffle_seed`, each direction is replaced by a deterministic coin flip on the bar's clock time. The signal
    times are unchanged, so the null keeps the real trade frequency and loses only the information.
    """
    five = five_minute_signals(rows)
    table = {}
    for which in SIGNALS:
        events = []
        for k, r in enumerate(rows):
            d = r["sig"].get("ema50") if which == "1m" else five.get(k)
            if not d:
                continue
            if shuffle_seed is not None:
                key = f"{shuffle_seed}|{ticker}|{which}|{r['t'].isoformat()}".encode()
                d = "CALL" if hashlib.md5(key).digest()[0] % 2 else "PUT"
            events.append((k, d))
        table[which] = events
    return table


def simulate(ticker, rows, events, cell):
    """V2's exit on one ticker's signal list under one cell. Returns one dict per trade, R in 1-minute ATR units."""
    stop_atr, side_rule = cell["stop"], cell["side"]
    start, last = cell["start"], cell["last"]
    trades = []
    free_until = None         # cooldown, and the open trade's own exit time
    for k, direction in events:
        x = rows[k]
        end = x["t"] + timedelta(minutes=1)
        if not (start <= end.time() <= last):
            continue
        if free_until is not None and end < free_until:
            continue
        if side_rule == "trend":
            if (direction == "CALL") != (x["e9"] > x["e21"]):
                continue
        ent, atr0 = x["c"], x["atr"]
        if not atr0:
            continue
        call = direction == "CALL"
        stop = ent - stop_atr * atr0 if call else ent + stop_atr * atr0
        best, level, armed = ent, stop, False
        why, R, exit_end = "TIME", 0.0, end
        j = k + 1
        while j < len(rows):
            y = rows[j]
            h, l, c = F.bars_hl[(ticker, y["i"])]
            yend = y["t"] + timedelta(minutes=1)
            if y["t"].date() != x["t"].date():      # never carry a trade overnight
                R = ((rows[j - 1]["c"] - ent) if call else (ent - rows[j - 1]["c"])) / atr0
                exit_end = rows[j - 1]["t"] + timedelta(minutes=1)
                break
            hit = l <= level if call else h >= level
            if hit:
                why = "STOP" if level == stop else "TRAIL"
                R = ((level - ent) if call else (ent - level)) / atr0
                exit_end = yend
                break
            if (c > best) if call else (c < best):
                best = c
            fav = (best - ent) if call else (ent - best)
            if not armed and fav >= TRAIL_ARM * atr0:
                armed = True
            if armed and y["atr"]:
                cand = best - TRAIL_ATR * y["atr"] if call else best + TRAIL_ATR * y["atr"]
                cand = max(cand, stop) if call else min(cand, stop)
                level = max(level, cand) if call else min(level, cand)
            if yend.time() >= FLAT or j == len(rows) - 1:
                R = ((c - ent) if call else (ent - c)) / atr0
                exit_end = yend
                break
            j += 1
        trades.append({"ticker": ticker, "day": x["t"].date(), "dir": direction, "why": why, "R": R,
                       "net": R - COST_BY_TICKER[ticker]})
        free_until = exit_end + timedelta(minutes=COOL)
    return trades


def score(trades):
    """n, mean net ATR units per trade, t of the net, win rate after cost."""
    if len(trades) < 3:
        return {"n": len(trades), "net": 0.0, "t": 0.0, "win": 0.0}
    v = [x["net"] for x in trades]
    m = st.mean(v)
    se = st.stdev(v) / math.sqrt(len(v))
    return {"n": len(v), "net": round(m, 4), "t": round(m / se, 2) if se else 0.0,
            "win": round(100 * sum(1 for x in v if x > 0) / len(v), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("reports", "ema50-oos-2026-12-13"))
    ap.add_argument("--suffix", default="2025-11-17_2026-11-14")
    ap.add_argument("--null-seeds", type=int, default=5)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    rows_by_t, tables, null_tables = {}, {}, {}
    for t in TICKERS:
        bars = load_range(t, args.suffix)
        for i, (s, o, h, l, c, v) in enumerate(bars):
            F.bars_hl[(t, i)] = (h, l, c)
        rows_by_t[t] = F.prepare(bars)
        tables[t] = signal_table(t, rows_by_t[t])
        null_tables[t] = [signal_table(t, rows_by_t[t], shuffle_seed=s) for s in range(1, args.null_seeds + 1)]
    days = sorted({r["t"].date() for r in rows_by_t["SPY"]})
    print(f"days {days[0]}..{days[-1]} ({len(days)}); costs {COST_BY_TICKER}")
    print(f"signals per ticker: " + ", ".join(f"{t} 1m {len(tables[t]['1m'])} / 5m {len(tables[t]['5m'])}" for t in TICKERS))

    grid = list(cells())
    print(f"{len(grid)} cells\n")
    all_trades = {}
    for c in grid:
        name = cell_name(c)
        all_trades[name] = [x for t in TICKERS for x in simulate(t, rows_by_t[t], tables[t][c["signal"]], c)]
    null_trades = []
    for seed_i in range(args.null_seeds):
        d = {}
        for c in grid:
            d[cell_name(c)] = [x for t in TICKERS
                               for x in simulate(t, rows_by_t[t], null_tables[t][seed_i][c["signal"]], c)]
        null_trades.append(d)

    sel = lambda tr, ds: [x for x in tr if x["day"] in ds]
    MIN_N = 100   # a cell with fewer trades on the training slice is not eligible: pre-registered

    def search(table, train_days, test_days):
        """Pick the cell with the best training net (>= MIN_N trades there), then report it on the test days."""
        elig = [(n, sel(tr, train_days)) for n, tr in table.items()]
        elig = [(n, s) for n, s in elig if len(s) >= MIN_N]
        if not elig:
            return None
        best = max(elig, key=lambda kv: score(kv[1])["net"])
        name = best[0]
        return {"cell": name, "train": score(best[1]), "test": score(sel(table[name], test_days))}

    live = cell_name({"signal": "5m", "start": T(10, 0), "last": T(10, 59), "side": "own", "stop": 1.0})
    out = {"days": [str(days[0]), str(days[-1])], "n_days": len(days), "cells": len(grid),
           "cost": COST_BY_TICKER, "min_n_train": MIN_N, "live_cell": live,
           "live_full_sample": score(all_trades[live])}

    half = 150
    train, test = set(days[:half]), set(days[half:])
    out["time_split"] = {"train_days": half, "test_days": len(days) - half, "real": search(all_trades, train, test),
                         "nulls": [search(nt, train, test) for nt in null_trades]}
    print("TIME SPLIT  train = first 150 days, test = last", len(days) - half)
    r = out["time_split"]["real"]
    print(f"  real  best-on-train {r['cell']}")
    print(f"        train n{r['train']['n']:5} net {r['train']['net']:+.4f} t {r['train']['t']:+5.2f}"
          f"  ->  TEST n{r['test']['n']:5} net {r['test']['net']:+.4f} t {r['test']['t']:+5.2f}")
    for i, nr in enumerate(out["time_split"]["nulls"], 1):
        print(f"  null{i} best-on-train train net {nr['train']['net']:+.4f}  ->  TEST net {nr['test']['net']:+.4f} "
              f"t {nr['test']['t']:+5.2f}  ({nr['cell']})")

    b = len(days) // 3
    blocks = [set(days[:b]), set(days[b:2 * b]), set(days[2 * b:])]
    out["cv"] = []
    print("\n3-BLOCK CROSS-VALIDATION  (cell chosen on the other two blocks)")
    for i, held in enumerate(blocks):
        tr_days = set().union(*[x for j, x in enumerate(blocks) if j != i])
        res = search(all_trades, tr_days, held)
        nulls = [search(nt, tr_days, held) for nt in null_trades]
        out["cv"].append({"block": i + 1, "real": res, "nulls": nulls})
        print(f"  block {i + 1} ({len(held)} days)  {res['cell']}")
        print(f"          train net {res['train']['net']:+.4f}  ->  HELD-OUT n{res['test']['n']:5} "
              f"net {res['test']['net']:+.4f} t {res['test']['t']:+5.2f}")
        print(f"          nulls held-out net: " + " ".join(f"{x['test']['net']:+.4f}" for x in nulls))

    full = sorted(((score(tr)["net"], score(tr)["t"], score(tr)["n"], n) for n, tr in all_trades.items()), reverse=True)
    out["full_sample_top10"] = [{"cell": n, "net": v, "t": t_, "n": nn} for v, t_, nn, n in full[:10]]
    out["full_sample_positive"] = sum(1 for v, _, _, _ in full if v > 0)
    out["full_sample_t_ge_2"] = sum(1 for _, t_, _, _ in full if t_ >= 2)
    print(f"\nFULL SAMPLE (for reference only - this is the set the search ran on)")
    print(f"  cells with positive net after cost: {out['full_sample_positive']} of {len(grid)}; with t >= +2: {out['full_sample_t_ge_2']}")
    for e in out["full_sample_top10"][:5]:
        print(f"  {e['cell']:46} n{e['n']:5} net {e['net']:+.4f} t {e['t']:+5.2f}")
    lf = out["live_full_sample"]
    print(f"  live cell {live}: n{lf['n']} net {lf['net']:+.4f} t {lf['t']:+.2f}")

    json.dump(out, open(os.path.join(args.out, "results.json"), "w"), indent=1)
    with open(os.path.join(args.out, "grid.csv"), "w") as fh:
        fh.write("cell,signal,start,last,side,stop,n,net_atr_per_trade,t,win_pct\n")
        for c in grid:
            n = cell_name(c)
            s = score(all_trades[n])
            fh.write(f"{n},{c['signal']},{c['start']:%H:%M},{c['last']:%H:%M},{c['side']},{c['stop']},"
                     f"{s['n']},{s['net']},{s['t']},{s['win']}\n")
    print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
