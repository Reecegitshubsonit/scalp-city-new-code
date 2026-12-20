"""Holding time as a parameter with a mechanism, tested as a curve rather than a winner.

Picking the best of fifty variants is selection. A monotonic response across an
ordered parameter is harder to fake, so this reports the whole time-stop curve
for both instances and every ticker, paired against the logged exit, with a
day-level interval and a training and December split.
"""
import gzip
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "audit" / "baseline-results"
SPLIT = "2026-12-01"
LADDER = ["time3", "time5", "time10", "time15", "time20", "time30", "time45"]
random.seed(41)


def day_ci(day_map, iters=3000):
    keys = list(day_map)
    if len(keys) < 4:
        return None
    tot = sorted(sum(x for k in random.choices(keys, k=len(keys)) for x in day_map[k])
                 for _ in range(iters))
    return round(tot[int(0.025 * iters)]), round(tot[int(0.975 * iters)])


def main():
    tk = {}
    for line in open(RES / "trades.jsonl"):
        r = json.loads(line)
        tk[r["id"]] = r["tk"]
    rows = defaultdict(dict)
    for line in gzip.open(RES / "replay.jsonl.gz"):
        p, d, tid, group, name, t, u, net, q, prem, liq = json.loads(line)
        if group in ("exit", "held"):
            rows[(p, group, name)][tid] = (d, net, tk.get(tid))

    for group in ("exit", "held"):
        for p in ("5174", "5175"):
            ref = rows.get((p, group, "original+0"))
            if not ref:
                continue
            print(f"\n{p} {group}: paired difference against the logged exit")
            print(f"{'variant':10}{'scope':8}{'n':>6}{'train':>10}{'December':>10}  December interval")
            for name in LADDER:
                cand = rows.get((p, group, name))
                if not cand:
                    continue
                for scope in ("all", "IWM", "QQQ", "SPY"):
                    paired = [(d, net - ref[i][1]) for i, (d, net, t) in cand.items()
                              if i in ref and (scope == "all" or t == scope)]
                    if len(paired) < 20:
                        continue
                    train = sum(x for d, x in paired if d < SPLIT)
                    dec = defaultdict(list)
                    for d, x in paired:
                        if d >= SPLIT:
                            dec[d].append(x)
                    test = sum(x for v in dec.values() for x in v)
                    print(f"{name:10}{scope:8}{len(paired):>6}{train:>10.0f}{test:>10.0f}  {day_ci(dec)}")


if __name__ == "__main__":
    main()
