"""Re-fit Settings.half_spread from THIS engine's own recorded option quotes.

Engine ~/scalp-city-ema5 (5175). Reads data/webull-ema5/<day>/snapshots.jsonl only.
The live value was fitted on the V2 engine's quotes in reports/premium-fit-2026-11-17 (in ~/scalp-city) and
reports/exit-fills-2026-12-21 found the quotes here run about 60% wider than it implies.

Method, matching the original fit: restrict to the $0.50-$20 premium band the bots actually trade, drop crossed,
zero and delayed quotes, and report the MEDIAN full spread per ticker. half_spread = median full / 2.
Also reports the band restricted to 09:30-11:00 ET, which is when this engine actually trades, and the subset of
contracts the engine really held, since those are the quotes a fill model is asked about.

Usage: ~/scalp-city/.venv/bin/python reports/spread-fit-5175-2026-12-22/run.py
"""
import json, os, glob, statistics, collections, sys

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data/webull-ema5")
LOGS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "logs-ema5")
LO, HI = 0.50, 20.0
TICKERS = ("SPY", "QQQ", "IWM")


def traded_contracts():
    """Contracts the live engine actually filled, from its own event logs."""
    out = set()
    for f in sorted(glob.glob(os.path.join(LOGS, "*-live.jsonl"))):
        for line in open(f):
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if ev.get("reason_code") == "ENTRY_FILL" and ev.get("contract"):
                out.add(ev["contract"])
    return out


def main():
    held = traded_contracts()
    print(f"contracts the live engine filled: {len(held)}")
    rows = collections.defaultdict(list)       # (ticker, scope) -> full spreads
    kept = dropped = 0
    days = sorted(d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)))
    for day in days:
        p = os.path.join(ROOT, day, "snapshots.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p):
            try:
                snap = json.loads(line)
            except Exception:
                continue
            hhmm = snap.get("recorded_at", "")[11:16]
            for sn in snap.get("snapshots", []):
                sym = sn.get("symbol") or ""
                tk = next((t for t in TICKERS if sym.startswith(t)), None)
                if tk is None:
                    continue
                try:
                    bid, ask = float(sn["bid"]), float(sn["ask"])
                    delay = float(sn.get("delay_minutes") or 0)
                except (TypeError, ValueError, KeyError):
                    dropped += 1
                    continue
                mid = (bid + ask) / 2
                if bid <= 0 or ask <= 0 or ask < bid or delay > 0 or not (LO <= mid <= HI):
                    dropped += 1
                    continue
                kept += 1
                full = ask - bid
                rows[(tk, "all")].append(full)
                if "09:30" <= hhmm < "11:00":
                    rows[(tk, "window")].append(full)
                if sym in held:
                    rows[(tk, "traded")].append(full)
                    if "09:30" <= hhmm < "11:00":
                        rows[(tk, "traded_window")].append(full)
    print(f"quotes kept {kept:,}  dropped {dropped:,}  days {len(days)}\n")
    print(f"{'ticker':7} {'scope':15} {'n':>9} {'median full':>12} {'mean full':>10} {'p75':>7} {'-> half_spread':>15}")
    out = {}
    for tk in TICKERS:
        for scope in ("all", "window", "traded", "traded_window"):
            v = rows.get((tk, scope)) or []
            if len(v) < 50:
                continue
            med = statistics.median(v)
            p75 = statistics.quantiles(v, n=4)[2]
            print(f"{tk:7} {scope:15} {len(v):9,} {med:12.4f} {statistics.fmean(v):10.4f} {p75:7.4f} {med/2:15.4f}")
            out[f"{tk}_{scope}"] = {"n": len(v), "median_full": round(med, 4), "mean_full": round(statistics.fmean(v), 4),
                                    "p75_full": round(p75, 4), "half_spread": round(med / 2, 4)}
    live = {"SPY": 0.005, "QQQ": 0.010, "IWM": 0.010}
    print(f"\n{'ticker':7} {'live half_spread':>17} {'fitted (traded_window)':>23} {'ratio':>7}")
    rec = {}
    for tk in TICKERS:
        f = out.get(f"{tk}_traded_window") or out.get(f"{tk}_traded") or out.get(f"{tk}_window")
        if not f:
            continue
        rec[tk] = f["half_spread"]
        print(f"{tk:7} {live[tk]:17.4f} {f['half_spread']:23.4f} {f['half_spread']/live[tk]:7.2f}x")
    print("\nrecommended Settings.half_spread =", json.dumps(rec))
    json.dump({"root": "data/webull-ema5", "days": days, "band": [LO, HI], "live_half_spread": live,
               "fitted": out, "recommended": rec},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
