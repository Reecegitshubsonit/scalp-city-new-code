"""How much of each positive result is one day?

Leave-one-day-out: drop each trading day in turn and recompute the total. If
dropping a single day changes the sign of the result, the result is that day.
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"


def report(label, day_map):
    total = sum(sum(v) for v in day_map.values())
    n = sum(len(v) for v in day_map.values())
    by_day = sorted(((sum(v), d, len(v)) for d, v in day_map.items()), reverse=True)
    best_net, best_day, best_n = by_day[0]
    worst_net, worst_day, worst_n = by_day[-1]
    without_best = total - best_net
    flips = [(d, round(total - s, 1)) for s, d, _ in by_day if (total > 0) != ((total - s) > 0)]
    share = round(100 * best_net / total, 1) if total else None
    print(f"\n{label}: total {total:+.0f} over {len(day_map)} days, {n} trades")
    print(f"  best day   {best_day} {best_net:+.0f} ({best_n} trades), share of total {share}%")
    print(f"  worst day  {worst_day} {worst_net:+.0f} ({worst_n} trades)")
    print(f"  total without best day: {without_best:+.0f}")
    if flips:
        print(f"  SIGN FLIPS if any one of these days is dropped: {flips}")
    else:
        print("  no single day flips the sign")
    top3 = sum(s for s, _, _ in by_day[:3])
    print(f"  top 3 days supply {top3:+.0f} of {total:+.0f}; rest {total - top3:+.0f}")


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[(r["p"], r["strategy"], r["tk"])][r["d"]].append(r["net"])
        groups[(r["p"], r["strategy"], "ALL")][r["d"]].append(r["net"])
        groups[(r["p"], "ALL", "ALL")][r["d"]].append(r["net"])
    for key in sorted(groups):
        report("/".join(key), groups[key])


if __name__ == "__main__":
    main()
