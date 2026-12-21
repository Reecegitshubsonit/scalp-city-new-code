"""Re-price the baseline paper-day trades with Alpaca bars, on the days both sources cover."""
import csv, json, os, datetime as dt, statistics as st, math
CACHE = os.path.expanduser("~/scalp-city/data/cache")
HALF = {"SPY": 0.005, "QQQ": 0.010, "IWM": 0.010}
rows = [r for r in csv.DictReader(open(os.path.expanduser(
    "~/scalp-city-ema5/reports/stop-target-grid-2026-12-20/trades.csv")))
    if r["variant"] == "baseline" and r["pnl"] and r["day"] <= "2026-11-13"]
def alpaca_px(sym, day, hhmm, side):
    f = os.path.join(CACHE, f"option-{sym}-{day}.json")
    if not os.path.exists(f): return None
    want = dt.datetime.fromisoformat(f"{day}T{hhmm}:00-05:00")
    best = None
    for b in json.load(open(f)):
        t = dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00"))
        if t <= want and (best is None or t > best[0]):
            best = (t, float(b["c"]))
    if best is None or (want - best[0]).total_seconds() > 300: return None
    h = HALF[sym[:3]]
    return round(best[1] + h, 2) if side == "buy" else round(max(0.01, best[1] - h), 2)
out, missing = [], 0
for r in rows:
    a_in = alpaca_px(r["contract"], r["day"], r["entry"], "buy")
    a_out = alpaca_px(r["contract"], r["day"], r["exit"], "sell")
    if a_in is None or a_out is None: missing += 1; continue
    q = int(r["qty"])
    out.append({"day": r["day"], "bot": r["bot"], "sym": r["contract"], "qty": q,
                "wb": float(r["pnl"]),
                "al": round((a_out - a_in) * q * 100, 2),
                "w_in": float(r["in_px"]), "w_out": float(r["out_px"]), "a_in": a_in, "a_out": a_out})
print(f"trades on overlap days: {len(rows)}, repriced: {len(out)}, no Alpaca bar: {missing}")
wb = [t["wb"] for t in out]; al = [t["al"] for t in out]
d = [a - w for a, w in zip(al, wb)]
print(f"Webull-priced  net {sum(wb):+,.0f}  per trade {st.mean(wb):+.1f}")
print(f"Alpaca-priced  net {sum(al):+,.0f}  per trade {st.mean(al):+.1f}")
print(f"difference     net {sum(d):+,.0f}  per trade {st.mean(d):+.1f}  "
      f"t {st.mean(d)/(st.stdev(d)/math.sqrt(len(d))):+.2f}  median {st.median(d):+.1f}")
print(f"entry price: Alpaca - Webull mean {st.mean([t['a_in']-t['w_in'] for t in out]):+.3f}, "
      f"exit price mean {st.mean([t['a_out']-t['w_out'] for t in out]):+.3f}")
print(f"sign flips: Webull win & Alpaca loss {sum(1 for t in out if t['wb']>0>=t['al'])}, "
      f"Webull loss & Alpaca win {sum(1 for t in out if t['wb']<=0<t['al'])}, of {len(out)}")
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reprice.json"), "w"))
