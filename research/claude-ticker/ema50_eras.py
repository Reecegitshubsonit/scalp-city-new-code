"""EMA50 split by configuration era, not by a hand-picked date.

Two commits changed the EMA50 rules on the 5174 checkout:
  2026-10-28 (1c722d8) EMA50 moved to five-minute bars, own cross direction, 10:00-11:00 ET
  2026-11-06 (f417936) five-minute EMA50 sized to a one-minute stop's risk, flat at 11:00 ET

So an era boundary is the first trading day on or after each commit date.
"""
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"
ERAS = [
    ("A one-minute EMA50, trend side", "0000-00-00", "2026-10-28"),
    ("B five-minute EMA50, own side", "2026-10-28", "2026-11-06"),
    ("C five-minute, risk-sized", "2026-11-06", "9999-99-99"),
]


def summarize(rows, label):
    if not rows:
        print(f"  {label:34} no trades")
        return
    net = [r["net"] for r in rows]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x < 0]
    qtys = sorted({r["qty"] for r in rows})
    days = len({r["d"] for r in rows})
    print(
        f"  {label:34} n={len(net):>4} days={days:>3} net={sum(net):>9.0f} "
        f"expect={mean(net):>8.1f} wr={len(wins) / len(net):.3f} "
        f"pf={(-sum(wins) / sum(losses) if losses else float('inf')):>5.2f} qty={qtys}"
    )


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    ema = [r for r in rows if r["strategy"] == "EMA50"]
    for p in ("5174", "5175"):
        print(f"\ninstance {p}")
        inst = [r for r in ema if r["p"] == p]
        for label, lo, hi in ERAS:
            summarize([r for r in inst if lo <= r["d"] < hi], label)
        summarize(inst, "all eras")
        print("  by ticker inside era C")
        for tk in ("IWM", "QQQ", "SPY"):
            summarize([r for r in inst if r["d"] >= "2026-11-06" and r["tk"] == tk], f"    C {tk}")

    print("\nera C combined across both instances, by ticker")
    for tk in ("IWM", "QQQ", "SPY"):
        summarize([r for r in ema if r["d"] >= "2026-11-06" and r["tk"] == tk], f"  {tk}")
    summarize([r for r in ema if r["d"] >= "2026-11-06"], "  all tickers")

    print("\nholding minutes and contract size, era C")
    cc = [r for r in ema if r["d"] >= "2026-11-06"]
    if cc:
        holds = [r["hold"] for r in cc if r.get("hold") is not None]
        print(f"  mean hold {mean(holds):.1f} min, median qty {sorted(r['qty'] for r in cc)[len(cc) // 2]}")


if __name__ == "__main__":
    main()
