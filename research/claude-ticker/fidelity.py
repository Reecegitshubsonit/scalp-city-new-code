"""Replay fill model versus the live paper book on identical days and the same configuration.

Matched window 2026-11-11..2026-12-18: V2 trailing-stop exit (commit b069ec6, 2026-11-11) is in force
on both sides. Live side is instance 5174 from Codex's normalised ledger; replay side is this project's
own harness over the same dates, fills priced from Alpaca 1-minute option trade bars.
"""
import csv, json, random, collections, sys, statistics
random.seed(11)
START, END = '2026-11-11', '2026-12-18'
REPLAY = sys.argv[1] if len(sys.argv) > 1 else 'reports/fidelity-match-2026-12-20/replay-default/trades.csv'

def ci(days, by_day, n=4000):
    if not days: return (float('nan'), float('nan'))
    out = []
    for _ in range(n):
        s = []
        for _ in range(len(days)): s += by_day[random.choice(days)]
        out.append(sum(s)/len(s) if s else 0.0)
    out.sort()
    return out[int(.025*n)], out[int(.975*n)]

live = [t for t in (json.loads(l) for l in open('audit/baseline-results/trades.jsonl'))
        if t['p'] == '5174' and START <= t['d'] <= END]
rep = [r for r in csv.DictReader(open(REPLAY)) if START <= r['entry_time'][:10] <= END]
for r in rep:
    r['day'] = r['entry_time'][:10]; r['net'] = float(r['pnl'])
    r['emin'] = r['entry_time'][11:16]; r['xmin'] = r['exit_time'][11:16]

print(f"window {START}..{END}")
print(f"  live  : {len(live):4d} trades on {len({t['d'] for t in live}):2d} days, net ${sum(t['net'] for t in live):>10,.0f}")
print(f"  replay: {len(rep):4d} trades on {len({r['day'] for r in rep}):2d} days, net ${sum(r['net'] for r in rep):>10,.0f}")

print("\nper strategy and ticker")
print(f"  {'cell':14s} {'live n':>6s} {'rep n':>6s} {'live net':>10s} {'rep net':>10s} {'live/tr':>8s} {'rep/tr':>8s}")
for tk in ('QQQ','SPY','IWM'):
    for st in ('VWAP','EMA50','RANGE'):
        bot = f"{tk}-{st}"
        L = [t for t in live if t['bot'] == bot]; R = [r for r in rep if r['bot'] == bot]
        print(f"  {bot:14s} {len(L):6d} {len(R):6d} {sum(t['net'] for t in L):10,.0f} {sum(r['net'] for r in R):10,.0f} "
              f"{(sum(t['net'] for t in L)/len(L) if L else 0):8,.0f} {(sum(r['net'] for r in R)/len(R) if R else 0):8,.0f}")

# --- trade-level match: same day, same bot, same contract, entry minute within 2 minutes
lkey = collections.defaultdict(list)
for t in live: lkey[(t['d'], t['bot'], t['contract'])].append(t)
matched, rep_only = [], []
used = set()
for r in rep:
    k = (r['day'], r['bot'], r['contract'])
    cands = [t for t in lkey.get(k, []) if id(t) not in used]
    if not cands: rep_only.append(r); continue
    emin = r['entry_time'][11:16]
    def mins(s): h, m = s.split(':'); return int(h)*60+int(m)
    cands.sort(key=lambda t: abs(mins(t['entry']['time'][11:16]) - mins(emin)))
    best = cands[0]
    if abs(mins(best['entry']['time'][11:16]) - mins(emin)) <= 2:
        used.add(id(best)); matched.append((r, best))
    else:
        rep_only.append(r)
live_only = [t for t in live if id(t) not in used]
print(f"\nmatched trades (same day, bot, contract, entry minute within 2): {len(matched)}")
print(f"  replay-only {len(rep_only)}   live-only {len(live_only)}")

if matched:
    de = [float(r['entry_price']) - t['entry']['fill_price'] for r, t in matched]
    dx = [float(r['exit_price']) - t['exit']['fill_price'] for r, t in matched]
    dn = [r['net'] - t['net'] for r, t in matched]
    sq = [t['entry'].get('quote_ask', 0) - t['entry'].get('quote_bid', 0) for r, t in matched]
    rq = [float(r['entry_ask']) - float(r['entry_bid']) for r, t in matched]
    qty_same = sum(1 for r, t in matched if int(r['qty']) == t['qty'])
    print(f"  same contract count on both sides: {qty_same}/{len(matched)}")
    print(f"  entry price, replay minus live : mean ${statistics.mean(de):+.3f} median ${statistics.median(de):+.3f}")
    print(f"  exit  price, replay minus live : mean ${statistics.mean(dx):+.3f} median ${statistics.median(dx):+.3f}")
    print(f"  modelled spread  mean ${statistics.mean(rq):.3f}   live spread mean ${statistics.mean(sq):.3f}")
    print(f"  net per matched trade, replay minus live: mean ${statistics.mean(dn):+,.1f} median ${statistics.median(dn):+,.1f}")
    by = collections.defaultdict(list)
    for (r, t), v in zip(matched, dn): by[r['day']].append(v)
    lo, hi = ci(sorted(by), by)
    print(f"  day-block 95% CI on that difference: ({lo:+,.1f}, {hi:+,.1f})")
    same_exit = sum(1 for r, t in matched if r['exit_time'][11:16] == t['exit']['time'][11:16])
    print(f"  identical exit minute: {same_exit}/{len(matched)}")

# --- day-level net, paired
dl = collections.defaultdict(float); dr = collections.defaultdict(float)
for t in live: dl[t['d']] += t['net']
for r in rep: dr[r['day']] += r['net']
days = sorted(set(dl) | set(dr))
diff = {d: [dr.get(d, 0.0) - dl.get(d, 0.0)] for d in days}
lo, hi = ci(days, diff)
tot = sum(v[0] for v in diff.values())
print(f"\nday-level net, replay minus live over {len(days)} days: ${tot:+,.0f} total, "
      f"${tot/len(days):+,.0f} per day, day-block 95% CI (${lo:+,.0f}, ${hi:+,.0f})")
agree = sum(1 for d in days if (dr.get(d, 0) > 0) == (dl.get(d, 0) > 0))
print(f"  same sign on {agree}/{len(days)} days")
print(f"  {'day':12s} {'live':>9s} {'replay':>9s} {'diff':>9s} {'live n':>6s} {'rep n':>6s}")
ln = collections.Counter(t['d'] for t in live); rn = collections.Counter(r['day'] for r in rep)
for d in days:
    print(f"  {d:12s} {dl.get(d,0):9,.0f} {dr.get(d,0):9,.0f} {dr.get(d,0)-dl.get(d,0):9,.0f} {ln.get(d,0):6d} {rn.get(d,0):6d}")
