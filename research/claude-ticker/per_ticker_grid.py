"""Does the best entry or exit variant differ by ticker?

Re-slices Codex's existing replay output per ticker. Nothing is recomputed: the
modeled results in audit/baseline-results/replay.jsonl.gz are joined to the
ticker of each trade in trades.jsonl.

For every instance, variant family, variant and ticker it reports the paired
difference against the family's reference (base for entries, original+0 for
exits), split into training days before December 2026 and test days from
December 1, with a day-level bootstrap interval on the test window.

The question is not which variant wins. It is whether the variant that wins on
one ticker would have been picked by looking at the other tickers, and whether a
per-ticker choice beats one universal choice out of sample.
"""
import gzip
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "audit" / "baseline-results"
SPLIT = "2026-12-01"
REF = {"entry": "base", "BUY_OPEN": "base", "LOSS_ROOM": "base",
       "exit": "original+0", "held": "original+0", "combo": "original+0"}
random.seed(37)


def load():
    tk = {}
    for line in open(RES / "trades.jsonl"):
        r = json.loads(line)
        tk[r["id"]] = r["tk"]
    rows = defaultdict(dict)   # (p, group, name) -> {id: net}
    for line in gzip.open(RES / "replay.jsonl.gz"):
        p, d, tid, group, name, t, u, net, q, prem, liq = json.loads(line)
        rows[(p, group, name)][tid] = (d, net, tk.get(tid))
    return rows


def day_ci(day_map, iters=3000):
    keys = list(day_map)
    if len(keys) < 4:
        return None
    tot = []
    for _ in range(iters):
        tot.append(sum(x for k in random.choices(keys, k=len(keys)) for x in day_map[k]))
    tot.sort()
    return round(tot[int(0.025 * iters)]), round(tot[int(0.975 * iters)])


def main():
    rows = load()
    groups = sorted({(p, g) for (p, g, _) in rows})
    best_rows = []
    for p, group in groups:
        ref = rows.get((p, group, REF[group]))
        if not ref:
            continue
        names = sorted({n for (pp, gg, n) in rows if (pp, gg) == (p, group)} - {REF[group]})
        for tk in ("IWM", "QQQ", "SPY"):
            ref_ids = {i: v for i, v in ref.items() if v[2] == tk}
            if not ref_ids:
                continue
            scored = []
            for name in names:
                cand = rows[(p, group, name)]
                paired = [(d, net - ref_ids[i][1]) for i, (d, net, t) in cand.items()
                          if i in ref_ids]
                if len(paired) < 20:
                    continue
                train = sum(x for d, x in paired if d < SPLIT)
                test_days = defaultdict(list)
                for d, x in paired:
                    if d >= SPLIT:
                        test_days[d].append(x)
                test = sum(x for v in test_days.values() for x in v)
                scored.append((train, name, len(paired), test, test_days))
            if not scored:
                continue
            scored.sort(reverse=True)
            train, name, npair, test, test_days = scored[0]
            ci = day_ci(test_days)
            best_rows.append(dict(p=p, group=group, tk=tk, chosen=name, paired=npair,
                                  train=round(train), test=round(test), ci=ci))

    print("Variant chosen on training days, and what it did in December, per ticker")
    print(f"{'inst':6}{'family':10}{'ticker':8}{'chosen':22}{'paired':>7}{'train':>10}{'December':>10}  December interval")
    for r in best_rows:
        print(f"{r['p']:6}{r['group']:10}{r['tk']:8}{r['chosen']:22}{r['paired']:>7}"
              f"{r['train']:>10}{r['test']:>10}  {r['ci']}")

    print("\nDo the tickers agree on the winner?")
    for p, group in groups:
        picks = {r["tk"]: r["chosen"] for r in best_rows if (r["p"], r["group"]) == (p, group)}
        if len(picks) > 1:
            agree = len(set(picks.values())) == 1
            print(f"  {p} {group:10} {picks}  {'same pick' if agree else 'DIFFERENT PICKS'}")

    print("\nPer-ticker choice against one universal choice, December only")
    for p, group in groups:
        ref = rows.get((p, group, REF[group]))
        if not ref:
            continue
        names = sorted({n for (pp, gg, n) in rows if (pp, gg) == (p, group)} - {REF[group]})
        uni_train = {}
        for name in names:
            cand = rows[(p, group, name)]
            uni_train[name] = sum(net - ref[i][1] for i, (d, net, t) in cand.items()
                                  if i in ref and d < SPLIT)
        if not uni_train:
            continue
        uni = max(uni_train, key=uni_train.get)
        uni_test = sum(net - ref[i][1] for i, (d, net, t) in rows[(p, group, uni)].items()
                       if i in ref and d >= SPLIT)
        split_test = sum(r["test"] for r in best_rows if (r["p"], r["group"]) == (p, group))
        print(f"  {p} {group:10} universal {uni:22} December {uni_test:>9.0f}   "
              f"per-ticker December {split_test:>9.0f}   "
              f"{'per-ticker better' if split_test > uni_test else 'universal better or equal'}")


if __name__ == "__main__":
    main()
