import json, csv, random, math, collections, datetime
random.seed(7)

def dayblock(days, vals_by_day, n=4000):
    # bootstrap over whole days, report mean per trade
    tr = {d: vals_by_day[d] for d in days}
    out = []
    for _ in range(n):
        s = []
        for _ in range(len(days)):
            s += tr[random.choice(days)]
        out.append(sum(s)/len(s) if s else 0.0)
    out.sort()
    return out[int(.025*n)], out[int(.975*n)]

def report(tag, recs):
    # recs: list of (day, pnl)
    if not recs:
        print(tag, "no trades"); return
    by = collections.defaultdict(list)
    for d, p in recs: by[d].append(p)
    days = sorted(by)
    pn = [p for _, p in recs]
    n = len(pn); net = sum(pn)
    wins = [p for p in pn if p > 0]; losses = [p for p in pn if p <= 0]
    lo, hi = dayblock(days, by)
    dayt = {d: sum(v) for d, v in by.items()}
    best = max(dayt, key=dayt.get); worst = min(dayt, key=dayt.get)
    tot_wo_best = net - dayt[best]
    top3 = sorted(dayt.values(), reverse=True)[:3]
    pf = (sum(wins) / -sum(losses)) if losses and sum(losses) < 0 else float('inf')
    print(f"{tag}: n={n} days={len(days)} net=${net:,.0f} exp=${net/n:,.1f}/trade "
          f"wr={100*len(wins)/n:.1f}% pf={pf:.2f} "
          f"avgwin=${(sum(wins)/len(wins) if wins else 0):,.0f} avgloss=${(sum(losses)/len(losses) if losses else 0):,.0f}")
    print(f"    dayblock 95% CI per trade: ({lo:,.1f}, {hi:,.1f})  "
          f"best {best} ${dayt[best]:,.0f}  worst {worst} ${dayt[worst]:,.0f}  "
          f"net w/o best ${tot_wo_best:,.0f}  top3 share {100*sum(top3)/net if net else float('nan'):.0f}%")
    pos = sum(1 for v in dayt.values() if v > 0)
    print(f"    winning days {pos}/{len(days)}  flips sign if drop best: {'yes' if (net>0)!=(tot_wo_best>0) else 'no'}")
    return net, n, lo, hi

print("=== 12-month option-priced replay (2025-11-17..2026-11-13) ===")
rep = list(csv.DictReader(open('reports/ticker-compare-12mo-2026-12-15/trades.csv')))
for r in rep:
    r['day'] = r['entry_time'][:10]
    r['strategy'] = r['bot'].split('-')[1]
    r['pnl'] = float(r['pnl'])
for tk in ('QQQ','SPY','IWM'):
    recs = [(r['day'], r['pnl']) for r in rep if r['strategy']=='EMA50' and r['ticker']==tk]
    report(f"  EMA50/{tk}", recs)

qq = [r for r in rep if r['strategy']=='EMA50' and r['ticker']=='QQQ']
print("\n  EMA50/QQQ exit reasons:")
er = collections.Counter(r['exit_reason'] for r in qq)
for k,c in er.most_common():
    s = [float(r['pnl']) for r in qq if r['exit_reason']==k]
    print(f"    {k:14s} n={c:4d} net=${sum(s):>10,.0f} exp=${sum(s)/c:>8,.1f}")

print("\n  EMA50/QQQ by quarter:")
qs = collections.defaultdict(list)
for r in qq:
    d = datetime.date.fromisoformat(r['day']); qs[f"{d.year}Q{(d.month-1)//3+1}"].append((r['day'], r['pnl']))
for k in sorted(qs): report(f"    {k}", qs[k])

print("\n  EMA50/QQQ halves (chronological):")
qq_sorted = sorted(qq, key=lambda r: r['entry_time'])
h = len(qq_sorted)//2
report("    first half", [(r['day'], r['pnl']) for r in qq_sorted[:h]])
report("    second half", [(r['day'], r['pnl']) for r in qq_sorted[h:]])

print("\n=== Paper ledger ===")
paper = [json.loads(l) for l in open('audit/baseline-results/trades.jsonl')]
for inst in ('5174','5175'):
    ds = sorted({r['d'] for r in paper if r['p']==inst})
    print(f"  {inst}: {len(ds)} trading days {ds[0]}..{ds[-1]}")
for inst in ('5174','5175'):
    for tk in ('QQQ','SPY','IWM'):
        recs = [(r['d'], r['net']) for r in paper if r['p']==inst and r['bot']==f"{tk}-EMA50"]
        report(f"  {inst} EMA50/{tk}", recs)

print("\n=== Paper EMA50/QQQ last 30 trading days per instance ===")
for inst in ('5174','5175'):
    ds = sorted({r['d'] for r in paper if r['p']==inst})[-30:]
    recs = [(r['d'], r['net']) for r in paper if r['p']==inst and r['bot']=='QQQ-EMA50' and r['d'] in ds]
    report(f"  {inst} EMA50/QQQ last{len(ds)}d", recs)

print("\n=== Paper EMA50/QQQ detail (5174) ===")
q = [r for r in paper if r['p']=='5174' and r['bot']=='QQQ-EMA50']
er = collections.Counter(r['exit']['reason'] if isinstance(r['exit'],dict) and 'reason' in r['exit'] else str(r['exit']) for r in q)
for k,c in er.most_common(10): print(f"    {k[:40]:40s} n={c}")
