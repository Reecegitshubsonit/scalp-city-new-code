"""Day-level block bootstrap for every instance, strategy and ticker cell.

Trades inside one day share a regime and can overlap, so resampling single
trades understates the interval. This resamples whole trading days.
"""
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"
ITERS = 6000
random.seed(17)


def day_block(day_map, iters=ITERS):
    keys = list(day_map)
    if len(keys) < 4:
        return None
    per_trade = []
    per_day = []
    for _ in range(iters):
        pick = random.choices(keys, k=len(keys))
        vals = [x for k in pick for x in day_map[k]]
        per_trade.append(sum(vals) / len(vals))
        per_day.append(sum(vals) / len(pick))
    per_trade.sort()
    per_day.sort()
    lo = int(0.025 * iters)
    hi = int(0.975 * iters)
    return dict(
        trade_lo=round(per_trade[lo], 1),
        trade_hi=round(per_trade[hi], 1),
        day_lo=round(per_day[lo], 1),
        day_hi=round(per_day[hi], 1),
    )


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        cells[(r["p"], r["strategy"], r["tk"])][r["d"]].append(r["net"])
        cells[(r["p"], r["strategy"], "ALL")][r["d"]].append(r["net"])
        cells[(r["p"], "ALL", "ALL")][r["d"]].append(r["net"])

    print(f"{'cell':22}{'days':>6}{'n':>6}{'expect':>9}{'trade CI':>22}{'per-day CI':>24}  verdict")
    out = {}
    for key in sorted(cells):
        day_map = cells[key]
        n = sum(len(v) for v in day_map.values())
        exp = sum(sum(v) for v in day_map.values()) / n
        ci = day_block(day_map)
        if ci is None:
            print(f"{'/'.join(key):22}{len(day_map):>6}{n:>6}{exp:>9.1f}{'too few days':>22}")
            continue
        if ci["trade_lo"] > 0:
            v = "positive, excludes zero"
        elif ci["trade_hi"] < 0:
            v = "negative, excludes zero"
        else:
            v = "spans zero"
        out["/".join(key)] = dict(days=len(day_map), n=n, expect=round(exp, 1), verdict=v, **ci)
        print(
            f"{'/'.join(key):22}{len(day_map):>6}{n:>6}{exp:>9.1f}"
            f"{str((ci['trade_lo'], ci['trade_hi'])):>22}"
            f"{str((ci['day_lo'], ci['day_hi'])):>24}  {v}"
        )
    json.dump(out, open(Path(__file__).parent / "dayblock.json", "w"), indent=1)


if __name__ == "__main__":
    main()
