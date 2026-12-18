#!/usr/bin/env python3
"""Stage 2: are the four survivors the same signal, and does a gate built on the first half
of the period still work on the second half it never saw?

Reads features.csv written by run.py. Writes stage2.json and prints the tables.
"""
import csv, json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
rows = []
for r in csv.DictReader(open(os.path.join(HERE, 'features.csv'))):
    d = dict(r)
    for k, v in list(d.items()):
        if k not in ('engine', 'day', 'bot', 'ticker', 'side', 'entry'):
            d[k] = float(v) if v not in ('', None) else None
    rows.append(d)

def summ(sub):
    if not sub:
        return None
    f = [r['fwd10'] for r in sub]
    return dict(n=len(sub), fwd10=round(st.mean(f), 3),
                hit=round(100 * sum(1 for x in f if x > 0) / len(sub), 1),
                pnl=round(sum(r['pnl'] for r in sub)),
                pnl_per_trade=round(sum(r['pnl'] for r in sub) / len(sub), 1))

def cuts(sub, feat, q):
    v = sorted(r[feat] for r in sub if r.get(feat) is not None)
    return v[int(len(v) * q)] if v else None

out = {}

# --- are vwap_slope_10 and run_5 the same thing wearing two hats?
hi_s = cuts(rows, 'vwap_slope_10', 0.67)
hi_r = cuts(rows, 'run_5', 0.67)
cross = {}
for a in ('slope_low', 'slope_high'):
    for b in ('run_low', 'run_high'):
        sub = [r for r in rows
               if r.get('vwap_slope_10') is not None and r.get('run_5') is not None
               and ((r['vwap_slope_10'] > hi_s) == (a == 'slope_high'))
               and ((r['run_5'] > hi_r) == (b == 'run_high'))]
        cross['%s & %s' % (a, b)] = summ(sub)
out['slope_x_run'] = dict(slope_cut=round(hi_s, 3), run_cut=round(hi_r, 3), cells=cross)

# --- breadth against slope
cross2 = {}
for a in ('breadth_all_agree', 'breadth_not_all'):
    for b in ('slope_low', 'slope_high'):
        sub = [r for r in rows
               if r.get('breadth_agree') is not None and r.get('vwap_slope_10') is not None
               and ((r['breadth_agree'] >= 0.999) == (a == 'breadth_all_agree'))
               and ((r['vwap_slope_10'] > hi_s) == (b == 'slope_high'))]
        cross2['%s & %s' % (a, b)] = summ(sub)
out['breadth_x_slope'] = cross2

# --- gate fitted on the first half only, then applied to the second half
days = sorted({r['day'] for r in rows})
mid = days[len(days) // 2]
h1 = [r for r in rows if r['day'] < mid]
h2 = [r for r in rows if r['day'] >= mid]
slope_cut_h1 = cuts(h1, 'vwap_slope_10', 0.67)

def gate(r):
    """Skip when the other two indices do not both agree, or when VWAP has already run."""
    if r.get('breadth_agree') is None or r['breadth_agree'] < 0.999:
        return False
    if r.get('vwap_slope_10') is None or r['vwap_slope_10'] > slope_cut_h1:
        return False
    return True

out['gate'] = dict(
    fitted_on=dict(days=len(set(r['day'] for r in h1)), first=days[0], last=max(r['day'] for r in h1)),
    slope_cut_from_h1=round(slope_cut_h1, 3),
    in_sample_h1=dict(kept=summ([r for r in h1 if gate(r)]), skipped=summ([r for r in h1 if not gate(r)])),
    out_of_sample_h2=dict(kept=summ([r for r in h2 if gate(r)]), skipped=summ([r for r in h2 if not gate(r)])),
    out_of_sample_by_engine={e: dict(kept=summ([r for r in h2 if r['engine'] == e and gate(r)]),
                                     skipped=summ([r for r in h2 if r['engine'] == e and not gate(r)]))
                             for e in ('regular', 'newcode')},
    all_days=dict(kept=summ([r for r in rows if gate(r)]), skipped=summ([r for r in rows if not gate(r)])),
)

# --- what the gate does to the trades that died inside four minutes is the real question,
#     so split the skipped set by whether the trade was a fast loser
out['baseline'] = summ(rows)
json.dump(out, open(os.path.join(HERE, 'stage2.json'), 'w'), indent=1)

print('slope x run (cuts %.2f / %.2f)' % (hi_s, hi_r))
for k, v in out['slope_x_run']['cells'].items():
    print('  %-26s %s' % (k, v))
print('breadth x slope')
for k, v in cross2.items():
    print('  %-34s %s' % (k, v))
g = out['gate']
print('gate fitted on %s..%s, slope cut %.3f' % (days[0], g['fitted_on']['last'], slope_cut_h1))
print('  in-sample  h1 kept   ', g['in_sample_h1']['kept'])
print('  in-sample  h1 skipped', g['in_sample_h1']['skipped'])
print('  OUT-SAMPLE h2 kept   ', g['out_of_sample_h2']['kept'])
print('  OUT-SAMPLE h2 skipped', g['out_of_sample_h2']['skipped'])
for e, v in g['out_of_sample_by_engine'].items():
    print('   h2 %-8s kept %s' % (e, v['kept']))
    print('   h2 %-8s skip %s' % (e, v['skipped']))
