"""Decisive test: do the entry signals predict the underlying at all?

For every real paper trade (era-filtered), replays the V2 exit rule on the recorded
Webull 1-minute underlying bars from the trade's own entry bar, in ATR units:
  stop at -1.0 ATR on a bar close; once a close reaches +0.5 ATR the stop trails
  1.5 ATR behind the best close; otherwise exit at the 15:55 flatten.
Then does exactly the same from every other eligible minute of the same day, same
ticker, same direction, as a control. A signal with no information scores the same
as the control.

Read-only; makes no broker calls and does not touch scalpcity/.
Usage: .venv/bin/python backtest/signal_edge.py [stamp]
Writes signal-edge.md / .json into reports/paper-audit-<stamp>/.
"""
import csv
import json
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime

STAMP = sys.argv[1] if len(sys.argv) > 1 else datetime.now().date().isoformat()
DIR = f"/home/ronaldsecret/scalp-city/reports/paper-audit-{STAMP}"
BARDIRS = ["/home/ronaldsecret/scalp-city/data/webull",
           "/home/ronaldsecret/scalp-city-ema5/data/webull-ema5"]
WINDOW = ("09:30", "10:59")   # the live entry window
FLAT = "15:55"
STOP_ATR, TRAIL_ARM, TRAIL_ATR = 1.0, 0.5, 1.5


def load_bars(day, ticker):
    for root in BARDIRS:
        p = os.path.join(root, day, f"stock-{ticker}.live.jsonl")
        if os.path.exists(p):
            out = []
            for line in open(p):
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                out.append((d["time"][11:16], float(d["close"])))
            out.sort()
            return out
    return []


def run_rule(bars, i, sgn, atr):
    """V2 exit on closes from bar i. Returns (R, mfe_atr, mae_atr) in ATR units."""
    p0 = bars[i][1]
    stop = -STOP_ATR
    best = 0.0
    mfe = mae = 0.0
    armed = False
    for hm, px in bars[i + 1:]:
        mv = (px - p0) * sgn / atr
        mfe = max(mfe, mv)
        mae = min(mae, mv)
        best = max(best, mv)
        if not armed and best >= TRAIL_ARM:
            armed = True
        if armed:
            stop = max(stop, best - TRAIL_ATR)
        if mv <= stop:
            return mv, mfe, mae
        if hm >= FLAT:
            return mv, mfe, mae
    return (mv if bars[i + 1:] else 0.0), mfe, mae


def stats(xs):
    n = len(xs)
    if not n:
        return dict(n=0)
    sd = statistics.stdev(xs) if n > 1 else 0.0
    return dict(n=n, mean_R=round(sum(xs) / n, 4), median_R=round(statistics.median(xs), 4),
                sd=round(sd, 3), t=round((sum(xs) / n) / (sd / n ** 0.5), 2) if sd and n > 1 else None,
                pct_pos=round(sum(1 for x in xs if x > 0) / n * 100, 1))


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    rows = []
    with open(os.path.join(DIR, "trades.csv")) as fh:
        for r in csv.DictReader(fh):
            r["atr"] = f(r["atr"])
            if r["atr"] and r["in_t"] and r["dir"]:
                rows.append(r)

    barcache = {}
    real = defaultdict(list)       # scope -> list of R
    ctrl = defaultdict(list)
    real_mfe, ctrl_mfe = defaultdict(list), defaultdict(list)
    done_ctrl = set()
    per_bot = defaultdict(lambda: ([], []))

    for r in rows:
        day, tk, sgn = r["day"], r["ticker"], 1 if r["dir"] == "CALL" else -1
        key = (day, tk)
        if key not in barcache:
            barcache[key] = load_bars(day, tk)
        bars = barcache[key]
        if len(bars) < 30:
            continue
        hm = r["in_t"][11:16]
        idx = next((i for i, (t, _) in enumerate(bars) if t == hm), None)
        if idx is None or idx >= len(bars) - 2:
            continue
        atr = r["atr"]
        R, mfe, _ = run_rule(bars, idx, sgn, atr)
        scopes = ["all", f"engine:{r['engine']}"]
        if r["day"] >= "2026-11-11":
            scopes.append("eraD")
            if r["engine"] == "main":
                scopes.append("eraD_main")
        for s in scopes:
            real[s].append(R)
            real_mfe[s].append(mfe)
        per_bot[r["bot"]][0].append(R)

        # control: every eligible minute of the same day/ticker/direction, once per (day,tk,dir,atr-bucket)
        ck = (day, tk, sgn, round(atr, 3))
        if ck in done_ctrl:
            continue
        done_ctrl.add(ck)
        cR, cM = [], []
        for i, (t, _) in enumerate(bars):
            if not (WINDOW[0] <= t <= WINDOW[1]) or i >= len(bars) - 2:
                continue
            x, m, _ = run_rule(bars, i, sgn, atr)
            cR.append(x)
            cM.append(m)
        for s in scopes:
            ctrl[s] += cR
            ctrl_mfe[s] += cM
        per_bot[r["bot"]][1].extend(cR)

    out = dict(generated=datetime.now().isoformat(timespec="seconds"),
               rule=dict(stop_atr=STOP_ATR, trail_arm_atr=TRAIL_ARM, trail_atr=TRAIL_ATR,
                         window=WINDOW, flat=FLAT),
               scopes={}, by_bot={})
    for s in sorted(real):
        out["scopes"][s] = dict(signal=stats(real[s]), control=stats(ctrl[s]),
                                signal_mfe=round(sum(real_mfe[s]) / len(real_mfe[s]), 3) if real_mfe[s] else None,
                                control_mfe=round(sum(ctrl_mfe[s]) / len(ctrl_mfe[s]), 3) if ctrl_mfe[s] else None)
    for b, (sr, cr) in sorted(per_bot.items()):
        out["by_bot"][b] = dict(signal=stats(sr), control=stats(cr))

    with open(os.path.join(DIR, "signal-edge.json"), "w") as fh:
        json.dump(out, fh, indent=1)

    lines = [f"# Signal edge on the underlying, generated {out['generated']}\n",
             "Each real entry is replayed on the recorded Webull 1-minute closes with V2's exit rule "
             "(1 ATR stop, 1.5 ATR trail armed at 0.5 ATR, 15:55 flatten), scored in ATR units (R). "
             "The control repeats it from every minute of 09:30-10:59 on the same day, ticker and side. "
             "No option pricing, no spread, no fees: this measures the entry timing alone.\n",
             "| scope | signal n | signal mean R | signal t | control n | control mean R | edge (signal - control) | signal mean MFE | control mean MFE |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s, v in out["scopes"].items():
        sg, ct = v["signal"], v["control"]
        edge = round(sg.get("mean_R", 0) - ct.get("mean_R", 0), 4) if ct.get("n") else None
        lines.append(f"| {s} | {sg.get('n')} | {sg.get('mean_R')} | {sg.get('t')} | {ct.get('n')} | "
                     f"{ct.get('mean_R')} | {edge} | {v['signal_mfe']} | {v['control_mfe']} |")
    lines += ["\n## By bot\n",
              "| bot | signal n | signal mean R | signal t | control mean R | edge |", "|---|---:|---:|---:|---:|---:|"]
    for b, v in out["by_bot"].items():
        sg, ct = v["signal"], v["control"]
        edge = round(sg.get("mean_R", 0) - ct.get("mean_R", 0), 4) if ct.get("n") else None
        lines.append(f"| {b} | {sg.get('n')} | {sg.get('mean_R')} | {sg.get('t')} | {ct.get('mean_R')} | {edge} |")
    with open(os.path.join(DIR, "signal-edge.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
