"""Is a strategy-and-ticker difference real, or sampling noise?

Three checks on the shared ledger (audit/baseline-results/trades.jsonl):
  1. Bootstrap confidence interval for the expectancy of each strategy-and-ticker cell.
  2. Agreement between the two instances on the sign of each cell's expectancy.
  3. First-half vs second-half agreement inside each instance (a crude walk-forward).
"""
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"
random.seed(11)


def boot(net, iters=4000):
    if len(net) < 5:
        return None, None
    means = []
    for _ in range(iters):
        means.append(mean(random.choices(net, k=len(net))))
    means.sort()
    return round(means[int(0.025 * iters)], 1), round(means[int(0.975 * iters)], 1)


def split_halves(rows):
    days = sorted({r["d"] for r in rows})
    cut = days[len(days) // 2] if days else None
    first = [r["net"] for r in rows if r["d"] < cut]
    second = [r["net"] for r in rows if r["d"] >= cut]
    return first, second


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    cells = defaultdict(list)
    for r in rows:
        cells[(r["p"], r["strategy"], r["tk"])].append(r)

    print(f"{'cell':22}{'n':>5}{'expect':>9}{'ci_low':>9}{'ci_high':>9}  verdict")
    verdict = {}
    for key in sorted(cells):
        rs = cells[key]
        net = [r["net"] for r in rs]
        lo, hi = boot(net)
        e = mean(net)
        if lo is None:
            v = "too few trades"
        elif lo > 0:
            v = "positive, interval excludes zero"
        elif hi < 0:
            v = "negative, interval excludes zero"
        else:
            v = "interval spans zero"
        verdict[key] = v
        name = "/".join(key)
        print(f"{name:22}{len(net):>5}{e:>9.1f}{lo if lo is not None else '-':>9}{hi if hi is not None else '-':>9}  {v}")

    print("\nSign agreement between instances, same strategy and ticker")
    pairs = {(s, t) for (_, s, t) in cells}
    agree = disagree = 0
    for s, t in sorted(pairs):
        a = cells.get(("5174", s, t))
        b = cells.get(("5175", s, t))
        if not a or not b:
            continue
        ea, eb = mean(x["net"] for x in a), mean(x["net"] for x in b)
        same = (ea > 0) == (eb > 0)
        agree += same
        disagree += not same
        print(f"  {s:6}{t:5} 5174 {ea:>9.1f} (n={len(a):>3})   5175 {eb:>9.1f} (n={len(b):>3})   {'same sign' if same else 'OPPOSITE SIGN'}")
    print(f"  agreement: {agree} of {agree + disagree}")

    print("\nFirst half against second half, inside each instance")
    for key in sorted(cells):
        first, second = split_halves(cells[key])
        if len(first) < 5 or len(second) < 5:
            continue
        ea, eb = mean(first), mean(second)
        print(f"  {'/'.join(key):22} early {ea:>9.1f} (n={len(first):>3})   late {eb:>9.1f} (n={len(second):>3})   {'same sign' if (ea > 0) == (eb > 0) else 'OPPOSITE SIGN'}")


if __name__ == "__main__":
    main()
