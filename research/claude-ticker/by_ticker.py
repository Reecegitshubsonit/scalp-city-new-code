"""Per-instance, per-strategy, per-ticker performance from the shared audit ledger.

Reads audit/baseline-results/trades.jsonl (produced by Codex's audit/ledger.py) and
writes a normalized breakdown. Read-only with respect to the audit directory.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"


def stats(rows):
    net = [r["net"] for r in rows]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x < 0]
    equity, peak, dd = 0.0, 0.0, 0.0
    for x in net:
        equity += x
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    caps = [r["capture"] for r in rows if r.get("capture") is not None]
    holds = [r["hold"] for r in rows if r.get("hold") is not None]
    return dict(
        n=len(net),
        net=round(sum(net), 2),
        wr=round(len(wins) / len(net), 3) if net else None,
        pf=round(-sum(wins) / sum(losses), 3) if losses else None,
        expect=round(mean(net), 2) if net else None,
        avg_win=round(mean(wins), 2) if wins else None,
        avg_loss=round(mean(losses), 2) if losses else None,
        dd=round(dd, 2),
        days=len({r["d"] for r in rows}),
        trades_per_day=round(len(net) / len({r["d"] for r in rows}), 2) if rows else None,
        capture=round(mean(caps), 1) if caps else None,
        hold=round(mean(holds), 1) if holds else None,
    )


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    out = {}
    groups = defaultdict(list)
    for r in rows:
        groups[(r["p"], r["strategy"], r["tk"])].append(r)
        groups[(r["p"], r["strategy"], "ALL")].append(r)
        groups[(r["p"], "ALL", r["tk"])].append(r)
        groups[(r["p"], "ALL", "ALL")].append(r)
    for key in sorted(groups):
        out["/".join(key)] = stats(groups[key])
    json.dump(out, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
