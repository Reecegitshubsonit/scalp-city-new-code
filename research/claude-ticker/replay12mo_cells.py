"""The per-ticker question re-asked on the 12-month option-priced replay.

reports/ticker-compare-12mo-2026-12-15 already holds 3,240 closed trades over 248
trading days, priced from Alpaca one-minute option trade bars on unchanged engine
settings. That is three times the paper sample and it was produced before this
investigation, so it is an independent read on the same question.
"""
import csv
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "reports" / "ticker-compare-12mo-2026-12-15" / "trades.csv"
random.seed(59)


def day_ci(day_map, iters=4000):
    keys = list(day_map)
    if len(keys) < 4:
        return None
    per_trade = sorted(
        (lambda v: sum(v) / len(v))([x for k in random.choices(keys, k=len(keys)) for x in day_map[k]])
        for _ in range(iters)
    )
    return round(per_trade[int(0.025 * iters)], 1), round(per_trade[int(0.975 * iters)], 1)


def main():
    rows = list(csv.DictReader(open(CSV)))
    for r in rows:
        r["pnl"] = float(r["pnl"])
        r["strategy"] = r["bot"].split("-")[1]
        r["d"] = r["entry_time"][:10]
        r["premium"] = float(r["entry_price"]) * int(r["qty"]) * 100

    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        cells[(r["strategy"], r["ticker"])][r["d"]].append(r["pnl"])
        cells[(r["strategy"], "ALL")][r["d"]].append(r["pnl"])
        cells[("ALL", r["ticker"])][r["d"]].append(r["pnl"])
        cells[("ALL", "ALL")][r["d"]].append(r["pnl"])

    print(f"{'cell':16}{'n':>6}{'days':>6}{'net':>10}{'expect':>9}{'wr':>7}{'pf':>7}"
          f"{'day-block interval':>24}  verdict")
    for key in sorted(cells):
        dm = cells[key]
        net = [x for v in dm.values() for x in v]
        wins = [x for x in net if x > 0]
        losses = [x for x in net if x < 0]
        ci = day_ci(dm)
        if ci is None:
            continue
        verdict = "positive" if ci[0] > 0 else "negative" if ci[1] < 0 else "spans zero"
        print(f"{'/'.join(key):16}{len(net):>6}{len(dm):>6}{sum(net):>10.0f}{mean(net):>9.1f}"
              f"{len(wins) / len(net):>7.3f}{(-sum(wins) / sum(losses) if losses else 0):>7.3f}"
              f"{str(ci):>24}  {verdict}")

    print("\nSize-neutral: return on premium paid, per trade, in percent")
    print(f"{'cell':16}{'n':>6}{'mean %':>9}{'t':>8}")
    for key in sorted(cells):
        sel = [r for r in rows
               if (key[0] in ("ALL", r["strategy"])) and (key[1] in ("ALL", r["ticker"]))
               and r["premium"] > 0]
        if len(sel) < 20:
            continue
        ret = [100 * r["pnl"] / r["premium"] for r in sel]
        t = mean(ret) / (pstdev(ret) / len(ret) ** 0.5) if pstdev(ret) else 0
        print(f"{'/'.join(key):16}{len(ret):>6}{mean(ret):>9.2f}{t:>8.2f}")

    print("\nTicker differences inside each strategy, return on premium, Welch t")
    for strat in ("ALL", "RANGE", "VWAP", "EMA50"):
        grp = {}
        for tkr in ("QQQ", "SPY", "IWM"):
            sel = [100 * r["pnl"] / r["premium"] for r in rows
                   if (strat == "ALL" or r["strategy"] == strat) and r["ticker"] == tkr and r["premium"] > 0]
            if len(sel) > 20:
                grp[tkr] = sel
        for a, b in (("QQQ", "SPY"), ("QQQ", "IWM"), ("SPY", "IWM")):
            if a in grp and b in grp:
                x, y = grp[a], grp[b]
                se = (pstdev(x) ** 2 / len(x) + pstdev(y) ** 2 / len(y)) ** 0.5
                d = mean(x) - mean(y)
                print(f"  {strat:6}{a} − {b}: {d:+7.2f}%/trade   t {d / se if se else 0:+6.2f}")


if __name__ == "__main__":
    main()
