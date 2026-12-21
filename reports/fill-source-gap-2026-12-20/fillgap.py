"""Compare the Webull recorded bid/ask with the Alpaca-modeled fill price for the same contract and minute."""
import json, os, glob, statistics as st, collections, datetime as dt, sys
WB = os.path.expanduser("~/scalp-city-ema5/data/webull-ema5")
CACHE = os.path.expanduser("~/scalp-city/data/cache")
HALF = {"SPY": 0.005, "QQQ": 0.010, "IWM": 0.010}
days = sorted(d for d in os.listdir(WB) if d <= "2026-11-13")
rows = []
for day in days:
    # Webull: last snapshot per (symbol, minute)
    wb = {}
    p = os.path.join(WB, day, "snapshots.jsonl")
    if not os.path.exists(p): continue
    for line in open(p):
        try: rec = json.loads(line)
        except Exception: continue
        ts = rec.get("recorded_at", "")[:16]
        for s in rec.get("snapshots", []):
            try: b, a = float(s["bid"]), float(s["ask"])
            except (KeyError, TypeError, ValueError): continue
            if b <= 0 or a <= 0 or a < b: continue
            wb[(s["symbol"], ts)] = (b, a)
    syms = {k[0] for k in wb}
    for sym in syms:
        f = os.path.join(CACHE, f"option-{sym}-{day}.json")
        if not os.path.exists(f): continue
        tk = sym[:3]
        try: bars = json.load(open(f))
        except Exception: continue
        for bar in bars:
            t = dt.datetime.fromisoformat(bar["t"].replace("Z", "+00:00")).astimezone()
            key = (sym, t.isoformat()[:16])
            if key not in wb: continue
            wbid, wask = wb[key]
            close = float(bar["c"]); h = HALF[tk]
            rows.append({"day": day, "sym": sym, "tk": tk, "wbid": wbid, "wask": wask,
                         "wmid": (wbid + wask) / 2, "close": close,
                         "abid": close - h, "aask": close + h})
print(f"matched contract-minutes: {len(rows)} over {len({r['day'] for r in rows})} days, {len({r['sym'] for r in rows})} contracts")
def stats(name, xs):
    xs = sorted(xs)
    print(f"  {name:34} n={len(xs):6} mean {st.mean(xs):+.4f}  median {st.median(xs):+.4f}  "
          f"p10 {xs[len(xs)//10]:+.3f}  p90 {xs[9*len(xs)//10]:+.3f}")
band = [r for r in rows if 0.5 <= r["wmid"] <= 20]
print(f"\nin the $0.50-$20 premium band: {len(band)}")
for tag, data in (("ALL", rows), ("BAND", band)):
    print(f"\n{tag}:")
    stats("Alpaca mid - Webull mid", [r["close"] - r["wmid"] for r in data])
    stats("buy: Alpaca ask - Webull ask", [r["aask"] - r["wask"] for r in data])
    stats("sell: Webull bid - Alpaca bid", [r["wbid"] - r["abid"] for r in data])
    stats("round trip cost difference", [(r["aask"] - r["wask"]) + (r["wbid"] - r["abid"]) for r in data])
    stats("Webull full spread", [r["wask"] - r["wbid"] for r in data])
print("\nper ticker, BAND, round-trip cost difference (Alpaca minus Webull, $ per contract):")
for tk in ("SPY", "QQQ", "IWM"):
    xs = [(r["aask"] - r["wask"]) + (r["wbid"] - r["abid"]) for r in band if r["tk"] == tk]
    if xs: print(f"  {tk} n={len(xs):6} mean {st.mean(xs):+.4f} median {st.median(xs):+.4f}")
json.dump({"matched": len(rows), "band": len(band)}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fillgap_counts.json"), "w"))
