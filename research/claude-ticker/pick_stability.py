"""Is a per-ticker parameter choice stable in time, or does it move with the window?

For each instance, variant family and ticker, the best variant is selected on the
first half of the training days and again on the second half. A per-ticker
override is only meaningful if the same variant wins in both halves. The same
check is run on the pooled, all-ticker data for comparison.
"""
import gzip
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "audit" / "baseline-results"
SPLIT = "2026-12-01"
REF = {"entry": "base", "BUY_OPEN": "base", "LOSS_ROOM": "base",
       "exit": "original+0", "held": "original+0", "combo": "original+0"}


def main():
    tk = {}
    for line in open(RES / "trades.jsonl"):
        r = json.loads(line)
        tk[r["id"]] = r["tk"]
    rows = defaultdict(dict)
    days = set()
    for line in gzip.open(RES / "replay.jsonl.gz"):
        p, d, tid, group, name, t, u, net, q, prem, liq = json.loads(line)
        if d < SPLIT:
            rows[(p, group, name)][tid] = (d, net, tk.get(tid))
            days.add(d)
    mid = sorted(days)[len(days) // 2]
    print(f"training days {min(days)} to {max(days)}, halves split at {mid}\n")

    print(f"{'inst':6}{'family':10}{'ticker':8}{'first half':24}{'second half':24}  stable")
    tallies = defaultdict(lambda: [0, 0])
    for p, group in sorted({(p, g) for (p, g, _) in rows}):
        ref = rows.get((p, group, REF[group]))
        if not ref:
            continue
        names = sorted({n for (pp, gg, n) in rows if (pp, gg) == (p, group)} - {REF[group]})
        for tkr in ("IWM", "QQQ", "SPY", "pooled"):
            sel = {i: v for i, v in ref.items() if tkr == "pooled" or v[2] == tkr}
            if len(sel) < 30:
                continue
            halves = []
            for lo, hi in ((min(days), mid), (mid, SPLIT)):
                scores = {}
                for name in names:
                    cand = rows[(p, group, name)]
                    paired = [net - sel[i][1] for i, (d, net, t) in cand.items()
                              if i in sel and lo <= d < hi]
                    if len(paired) < 10:
                        continue
                    scores[name] = sum(paired)
                halves.append(max(scores, key=scores.get) if scores else None)
            if None in halves:
                continue
            stable = halves[0] == halves[1]
            key = "pooled" if tkr == "pooled" else "per ticker"
            tallies[key][0] += stable
            tallies[key][1] += 1
            print(f"{p:6}{group:10}{tkr:8}{halves[0]:24}{halves[1]:24}  {'yes' if stable else 'NO'}")

    print()
    for key, (ok, total) in tallies.items():
        print(f"  {key:12} same winner in both halves: {ok} of {total}")


if __name__ == "__main__":
    main()
