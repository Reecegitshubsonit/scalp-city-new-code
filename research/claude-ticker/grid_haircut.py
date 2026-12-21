"""Re-rank the exit grid after charging trailing variants the measured simulation advantage.

Measured on 136 matched trades over 2026-11-11..2026-12-18 (reports/fidelity-match-2026-12-20/report.md):
a simulated trailing exit beats the real one by $172.7 a trade, while a simulated hard stop is $64.0 worse.
Live V2 exits 117 of 199 trades on the trail (58.8%), so a trailing variant's expected advantage is
0.588*172.7 - 0.412*64.0 = $75.2 a trade. The reference original+0 is the real live exit and carries no bias.

The cause is visible in audit/replay.py:30-34: `g=s*(c-orig)/atr` and `best=max(best,g)` are both taken from
one-minute CLOSES, and the pct/usd/give family reads the option bar close `mark=b[j-1][3]`. A real trail is
hit on intrabar ticks, so every ratchet variant here survives noise the market had.
"""
import gzip, json, collections, random, statistics, sys
random.seed(13)
REF = 'original+0'
SHARE_TRAIL, ADV_TRAIL, ADV_STOP = 0.588, 172.7, 64.0
BASE_HAIRCUT = SHARE_TRAIL * ADV_TRAIL - (1 - SHARE_TRAIL) * ADV_STOP

def is_trailing(name: str) -> bool:
    """Ratchets from a high-water mark: giveback measured against the best level reached so far."""
    return (name.startswith(('atr', 'pct', 'usd', 'give', 'be', 'partial_atr'))
            or name in ('dynamic', 'chandelier', 'partial_dynamic'))

def is_level(name: str) -> bool:
    """Follows an indicator or structure level; path-dependent but not a high-water ratchet."""
    return name in ('prior', 'swing', 'ema', 'vwap', 'reversal', 'momentum', 'twoOpp')

rows = collections.defaultdict(dict)   # (p, trade id) -> {variant: net}
days = {}
for line in gzip.open('audit/baseline-results/replay.jsonl.gz', 'rt'):
    p, d, tid, group, name, t, u, net, q, premium, liquid = json.loads(line)
    if group != 'exit':
        continue
    rows[(p, tid)][name] = net
    days[(p, tid)] = (p, d, q, liquid)

print(f"trades with exit variants: {len(rows)}")
print(f"base haircut per trade: ${BASE_HAIRCUT:.1f} "
      f"({SHARE_TRAIL:.1%} trail x ${ADV_TRAIL} - {1-SHARE_TRAIL:.1%} stop x ${ADV_STOP})")

def rank(inst, haircut, liquid_only=False, day_from=None, topn=12):
    keys = [k for k in rows if days[k][0] == inst and REF in rows[k]
            and (not liquid_only or days[k][3])
            and (day_from is None or days[k][1] >= day_from)]
    if not keys:
        return []
    out = []
    names = set()
    for k in keys:
        names |= set(rows[k])
    for name in names:
        if name == REF:
            continue
        pair = [k for k in keys if name in rows[k]]
        if len(pair) < 50:
            continue
        charge = haircut if is_trailing(name) else 0.0
        raw = [rows[k][name] - rows[k][REF] for k in pair]
        adj = [rows[k][name] - charge * days[k][2] / 10.0 - rows[k][REF] for k in pair]
        byday = collections.defaultdict(list)
        for k, v in zip(pair, adj):
            byday[days[k][1]].append(v)
        dl = sorted(byday)
        boots = []
        for _ in range(1500):
            s = []
            for _ in range(len(dl)):
                s += byday[random.choice(dl)]
            boots.append(sum(s) / len(s))
        boots.sort()
        out.append(dict(name=name, n=len(pair), raw=sum(raw), adj=sum(adj),
                        adj_per=sum(adj) / len(pair), lo=boots[37], hi=boots[1462],
                        trail=is_trailing(name), level=is_level(name)))
    out.sort(key=lambda r: -r['adj'])
    return out

def show(title, res, topn=12):
    print(f"\n{title}")
    print(f"  {'variant':18s} {'kind':6s} {'n':>5s} {'raw delta':>11s} {'adj delta':>11s} {'adj/trade':>10s} {'95% CI/trade':>22s}")
    for r in res[:topn]:
        kind = 'trail' if r['trail'] else ('level' if r['level'] else 'fixed')
        print(f"  {r['name']:18s} {kind:6s} {r['n']:5d} {r['raw']:11,.0f} {r['adj']:11,.0f} {r['adj_per']:10,.1f} "
              f"  ({r['lo']:+8,.1f}, {r['hi']:+8,.1f})")

def drop_unstopped(res):
    # audit/replay.py never intersects time* with stop1, so those variants run with no stop at all
    return [r for r in res if not r['name'].startswith('time')]

for inst in ('5174', '5175'):
    res = rank(inst, BASE_HAIRCUT)
    show(f"=== {inst}: top variants after the haircut ===", res)
    raw_order = sorted(res, key=lambda r: -r['raw'])
    show(f"--- {inst}: the same set ranked by RAW delta, for contrast ---", raw_order)
    tr = [r for r in res if r['trail']]
    fx = [r for r in res if not r['trail'] and not r['level']]
    print(f"  trailing variants in the top 10 by raw delta : {sum(1 for r in raw_order[:10] if r['trail'])}/10")
    print(f"  trailing variants in the top 10 after haircut: {sum(1 for r in res[:10] if r['trail'])}/10")
    if tr and fx:
        print(f"  best trailing after haircut: {tr[0]['name']} ${tr[0]['adj']:,.0f}   "
              f"best non-trailing: {fx[0]['name']} ${fx[0]['adj']:,.0f}")
    st = drop_unstopped(res)
    show(f"--- {inst}: after the haircut, with the unstopped time* family removed ---", st, topn=10)
    r13 = next((i + 1 for i, r in enumerate(st) if r['name'] == 'rr1/3'), None)
    r13raw = next((i + 1 for i, r in enumerate(sorted(st, key=lambda r: -r['raw'])) if r['name'] == 'rr1/3'), None)
    print(f"  rr1/3 rank: {r13raw} by raw delta -> {r13} after the haircut, of {len(st)} variants")

print("\n=== haircut sensitivity, 5174: where does rr1/3 overtake the best trailing variant? ===")
print(f"  {'haircut':>8s} {'best variant':18s} {'kind':6s} {'adj delta':>11s} {'rr1/3 rank':>11s} {'rr1/3 adj':>11s}")
for h in (0.0, 50.0, 75.2, 100.0, 150.0, 172.7, 250.0):
    res = rank('5174', h)
    pos = next((i + 1 for i, r in enumerate(res) if r['name'] == 'rr1/3'), None)
    r13 = next((r for r in res if r['name'] == 'rr1/3'), None)
    b = res[0]
    kind = 'trail' if b['trail'] else ('level' if b['level'] else 'fixed')
    print(f"  {h:8,.1f} {b['name']:18s} {kind:6s} {b['adj']:11,.0f} {str(pos):>11s} "
          f"{(r13['adj'] if r13 else float('nan')):11,.0f}")

print("\n=== V2-era paper days only (2026-11-11 onward), after the haircut, time* removed ===")
for inst in ('5174', '5175'):
    res = drop_unstopped(rank(inst, BASE_HAIRCUT, day_from='2026-11-11'))
    if not res:
        print(f"  {inst}: too few trades"); continue
    show(f"--- {inst}, V2 era ---", res, topn=10)
    print(f"  trailing variants in the top 10: {sum(1 for r in res[:10] if r['trail'])}/10")
    r13 = next((i + 1 for i, r in enumerate(res) if r['name'] == 'rr1/3'), None)
    r13raw = next((i + 1 for i, r in enumerate(sorted(res, key=lambda r: -r['raw'])) if r['name'] == 'rr1/3'), None)
    print(f"  rr1/3 rank: {r13raw} by raw delta -> {r13} after the haircut, of {len(res)} variants")

print("\n=== fillable subset only (size <= 1/10 of the option bar volume), haircut applied, time* removed ===")
for inst in ('5174', '5175'):
    res = drop_unstopped(rank(inst, BASE_HAIRCUT, liquid_only=True))
    if not res:
        print(f"  {inst}: fewer than 50 fillable trades per variant, nothing to rank"); continue
    show(f"--- {inst}, fillable only ---", res, topn=10)
