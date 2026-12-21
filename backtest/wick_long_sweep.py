"""Wick vs close detection for the stop and the target, over two years of 1-minute bars, in ATR units.

Why this exists: reports/wick-target-2026-12-20 ran the five wick variants on the 35 days that have recorded
option quotes, and reports/resting-premium-2026-12-20 then showed that most of that run's edge came from the
fill assumption rather than from the detection. This run isolates DETECTION on a much larger sample, where
premium is not modelled at all: every result is in ATR units on the underlying (1 ATR = the old R), so no option
price, spread or theta assumption enters.

What it cannot answer: dollars. An ATR of favourable movement is not a fixed number of dollars of option premium,
and the fill question that decided the previous two runs is out of scope here by construction. Read it as "does
reacting to the extreme pick better exits at all", nothing more.

Rules: the live 5175 set as far as the underlying can express it - entries until 10:59 ET, 1 ATR stop, 2 ATR
target, 2-minute cooldown, stop checked before target within a bar. Bars come from ~/scalp-city/backtest/data.

  close   both levels checked against the bar CLOSE, as the live engine does.
  wick    both levels checked against the bar extreme (low/high), stop first.
  wick_tgt_only   target on the extreme, stop still on the close. Reported because it is the shape that looks
                  best from a chart; it is not a rule a broker can execute on one side only.

Usage: ~/scalp-city/.venv/bin/python backtest/wick_long_sweep.py
"""
import collections
import json
import math
import os
import statistics as st
import sys
from datetime import datetime, timedelta, time as T

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filters as F

DATA = "/home/ronaldsecret/scalp-city/backtest/data"
FILES = ["{t}_1m_2024-11-15_2025-11-14.json", "{t}_1m_2025-11-17_2026-11-14.json",
         "{t}_1m_2026-11-10_2026-12-19.json"]
F.LAST_ENTRY = T(10, 59)    # the live 5175 entry window
F.FLAT = T(15, 55)


def load_long(t):
    out, seen = [], set()
    for pat in FILES:
        path = os.path.join(DATA, pat.format(t=t))
        if not os.path.exists(path):
            continue
        for b in json.load(open(path)):
            s = datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(F.ET)
            if T(9, 30) <= s.time() < T(16, 0) and s not in seen:
                seen.add(s)
                out.append((s, b["o"], b["h"], b["l"], b["c"], b["v"]))
    return sorted(out, key=lambda r: r[0])


def run(t, rows, cfg):
    """filters.run, with the detection source switchable. Same entries, cooldown and re-entry block."""
    detect_stop = cfg.get("detect_stop", "wick")
    detect_tgt = cfg.get("detect_tgt", "wick")
    trades = []
    byday = collections.defaultdict(list)
    for r in rows:
        byday[r["t"].date()].append(r)
    for day, xs in byday.items():
        for bot in ("vwap", "ema50", "range"):
            k = 0
            free_at = None
            block = None
            while k < len(xs) - 1:
                x = xs[k]
                end = x["t"] + timedelta(minutes=1)
                if end.time() > F.LAST_ENTRY or (bot == "range" and end.time() < T(9, 45)) or (free_at and end < free_at):
                    k += 1
                    continue
                if bot == "ema50" and end.time() < T(10, 0):      # the EMA50 bot is a 10:00-10:59 bot live
                    k += 1
                    continue
                sig = F.signal(xs, k, bot, cfg)
                if not sig:
                    k += 1
                    continue
                ent, atr = x["c"], x["atr"]
                sa, ta = cfg.get("stop", 1.0), cfg.get("tgt", 2.0)
                up = sig == "CALL"
                stop = ent - sa * atr if up else ent + sa * atr
                tgt = ent + ta * atr if up else ent - ta * atr
                j, why, R, exit_end = k + 1, "TIME", 0.0, None
                while j < len(xs):
                    y = xs[j]
                    h, l, c = F.bars_hl[(t, y["i"])]
                    yend = y["t"] + timedelta(minutes=1)
                    s_px = c if detect_stop == "close" else (l if up else h)
                    t_px = c if detect_tgt == "close" else (h if up else l)
                    hit_s = s_px <= stop if up else s_px >= stop
                    hit_t = t_px >= tgt if up else t_px <= tgt
                    if hit_s:
                        # a close-detected stop has already overshot; price it where it actually closed
                        R = -sa if detect_stop == "wick" else ((c - ent) if up else (ent - c)) / atr
                        why, exit_end = "STOP", yend
                        break
                    if hit_t:
                        R = ta if detect_tgt == "wick" else ((c - ent) if up else (ent - c)) / atr
                        why, exit_end = "TARGET", yend
                        break
                    if yend.time() >= F.FLAT or j == len(xs) - 1:
                        R = ((c - ent) if up else (ent - c)) / atr
                        exit_end = yend
                        break
                    j += 1
                trades.append(dict(t=t, bot=bot, day=day, R=R, why=why, dir=sig))
                if why == "STOP":
                    block = sig
                free_at = exit_end + timedelta(minutes=F.COOL)
                while k < len(xs) and xs[k]["t"] + timedelta(minutes=1) < free_at:
                    k += 1
    return trades


VARIANTS = [
    ("close  (as live)", dict(detect_stop="close", detect_tgt="close")),
    ("wick   (both sides)", dict(detect_stop="wick", detect_tgt="wick")),
    ("wick_tgt_only", dict(detect_stop="close", detect_tgt="wick")),
    ("wick_stop_only", dict(detect_stop="wick", detect_tgt="close")),
]


def main():
    allrows = {}
    for t in F.TICKERS:
        bars = load_long(t)
        for i, (s, o, h, l, c, v) in enumerate(bars):
            F.bars_hl[(t, i)] = (h, l, c)
        allrows[t] = F.prepare(bars)
    days = sorted({r["t"].date() for r in allrows["SPY"]})
    print(f"days {len(days)}  {days[0]} .. {days[-1]}")
    nb = len(days) // 60
    blocks = [set(days[i * 60:(i + 1) * 60]) for i in range(nb)]
    print(f"blocks of 60 trading days: {nb}\n")
    base = None
    print(f"{'variant':22} {'trades':>7} {'win%':>6} {'avgATR':>8} {'t':>7} {'after 0.2':>10} {'blocks>0':>9} {'vs close':>9}")
    for label, cfg in VARIANTS:
        tr = [x for t in F.TICKERS for x in run(t, allrows[t], cfg)]
        R = [x["R"] for x in tr]
        m = st.mean(R)
        se = st.stdev(R) / math.sqrt(len(R))
        w = 100 * sum(1 for r in R if r > 0) / len(R)
        pos = sum(1 for b in blocks if st.mean([x["R"] for x in tr if x["day"] in b] or [0]) > 0)
        if base is None:
            base = m
            vs = ""
        else:
            vs = f"{m - base:+.3f}"
        print(f"{label:22} {len(R):7d} {w:6.1f} {m:+8.3f} {m/se:+7.2f} {m-F.COST_R:+10.3f} {pos:6d}/{nb} {vs:>9}")
    print("\nCost sensitivity 0.2 ATR/trade is the project's measured option drag; it is not modelled per trade here.")


if __name__ == "__main__":
    main()
