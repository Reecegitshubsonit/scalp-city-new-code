#!/usr/bin/env python3
"""What, at entry time, predicts whether the underlying goes the trade's way?

Outcome is the UNDERLYING's forward move in the trade's own direction, in ATRs, at +10 and +15
minutes from the entry bar. That deliberately ignores the stop, the target and the option, so it
measures the entry alone and cannot be rescued or ruined by exit rules.

Features are built only from bars up to and including the entry bar, plus the indicator values
the engine itself logged at entry. Nothing after the entry bar is used.

Bars: data/webull/<day>/stock-<TKR>.live.jsonl (recorded during the session), falling back to
stock-<TKR>.json. Trades: both engines' live logs.

Writes results.json, features.csv and screen.csv next to this file.
"""
import csv, glob, json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
BARS = '/home/ronaldsecret/scalp-city/data/webull'
START = '2026-10-29'
ENGINES = {'regular': '/home/ronaldsecret/scalp-city/logs',
           'newcode': '/home/ronaldsecret/scalp-city-ema5/logs-ema5'}
TKRS = ('QQQ', 'SPY', 'IWM')

def mins(hm):
    return int(hm[:2]) * 60 + int(hm[3:5])

def load_bars(day, tkr):
    """Minute bars of one ticker, keyed by minutes-from-midnight ET. Last write per minute wins."""
    live = os.path.join(BARS, day, 'stock-%s.live.jsonl' % tkr)
    out = {}
    if os.path.exists(live):
        for ln in open(live):
            try:
                b = json.loads(ln)
            except Exception:
                continue
            out[mins(b['time'][11:16])] = dict(o=float(b['open']), h=float(b['high']),
                                               l=float(b['low']), c=float(b['close']),
                                               v=float(b['volume']))
        return out
    j = os.path.join(BARS, day, 'stock-%s.json' % tkr)
    if not os.path.exists(j):
        return out
    for b in json.load(open(j)):
        # the .json file stamps bars in UTC; 14:30Z is the 09:30 ET open
        m = mins(b['time'][11:16]) - 5 * 60
        out[m] = dict(o=float(b['open']), h=float(b['high']), l=float(b['low']),
                      c=float(b['close']), v=float(b['volume']))
    return out

def load_trades(logdir):
    trades = []
    for path in sorted(glob.glob(os.path.join(logdir, '*-live.jsonl'))):
        day = os.path.basename(path)[:10]
        if day < START:
            continue
        openb = {}
        for ln in open(path):
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get('mode') != 'live':
                continue
            bot, kind = e.get('bot'), e['kind']
            if kind == 'fill' and e.get('reason_code') == 'ENTRY_FILL':
                i = e.get('inputs') or {}
                openb[bot] = dict(day=day, bot=bot, ticker=e['ticker'],
                                  side='PUT' if 'P00' in e['contract'] else 'CALL',
                                  entry=e['time'][11:16], und=i.get('price'), vwap=i.get('vwap'),
                                  ema9=i.get('ema9'), ema21=i.get('ema21'), ema50=i.get('ema50'),
                                  atr=i.get('atr'))
            if kind == 'trade_closed' and bot in openb:
                t = openb.pop(bot)
                t['pnl'] = e['pnl']
                trades.append(t)
    return trades

def feats(t, bars, allbars):
    """Entry-time features. sign = +1 for CALL, -1 for PUT, so every feature is 'in my direction'."""
    m = mins(t['entry'])
    if m not in bars or not t.get('atr'):
        return None
    sg = 1.0 if t['side'] == 'CALL' else -1.0
    atr = t['atr']
    past = sorted(k for k in bars if k <= m)
    if len(past) < 6:
        return None
    cur = bars[m]
    prev = [bars[k] for k in past[-21:-1]]
    f = {}

    # --- volume: recorded every minute, used by nothing in the engine.
    # The baseline is the 20 prior bars, or whatever exists near the open (at least 5).
    v20 = st.mean(b['v'] for b in prev) if len(prev) >= 5 else None
    f['rvol'] = (cur['v'] / v20) if v20 else None
    v3 = st.mean(bars[k]['v'] for k in past[-3:])
    v10 = st.mean(bars[k]['v'] for k in past[-13:-3]) if len(past) >= 13 else None
    f['vol_ratio_3_10'] = (v3 / v10) if v10 else None

    # --- shape of the entry bar
    rng = cur['h'] - cur['l']
    f['body_frac'] = (abs(cur['c'] - cur['o']) / rng) if rng else None
    f['bar_with_dir'] = sg * (cur['c'] - cur['o']) / atr

    # --- how far the move has already run
    f['run_5'] = sg * (cur['c'] - bars[past[-6]]['c']) / atr if len(past) >= 6 else None
    f['run_15'] = sg * (cur['c'] - bars[past[-16]]['c']) / atr if len(past) >= 16 else None
    streak = 0
    for k in reversed(past[:-1]):
        if sg * (bars[k]['c'] - bars[k]['o']) > 0:
            streak += 1
        else:
            break
    f['streak_with_dir'] = streak

    # --- position inside the day's range so far
    hi = max(bars[k]['h'] for k in past)
    lo = min(bars[k]['l'] for k in past)
    f['pos_in_range'] = (((cur['c'] - lo) / (hi - lo)) if hi > lo else 0.5)
    if sg < 0:
        f['pos_in_range'] = 1 - f['pos_in_range']

    # --- VWAP slope: is the level itself moving my way
    f['vwap_slope_10'] = (sg * (t['vwap'] - vwap_at(bars, past, 10)) / atr
                          if t.get('vwap') and vwap_at(bars, past, 10) else None)

    # --- the engine's own levels
    f['dist_vwap'] = sg * (cur['c'] - t['vwap']) / atr if t.get('vwap') else None
    f['dist_ema50'] = sg * (cur['c'] - t['ema50']) / atr if t.get('ema50') else None
    if t.get('ema9') and t.get('ema21') and t.get('ema50'):
        up = t['ema9'] > t['ema21'] > t['ema50']
        dn = t['ema9'] < t['ema21'] < t['ema50']
        f['ema_stack_with_dir'] = 1 if (up and sg > 0) or (dn and sg < 0) else (-1 if (up or dn) else 0)

    # --- volatility regime
    f['atr_pct'] = atr / cur['c'] * 100
    o45 = [k for k in past if k <= 9 * 60 + 44]
    if o45:
        orh = max(bars[k]['h'] for k in o45)
        orl = min(bars[k]['l'] for k in o45)
        f['open_range_atr'] = (orh - orl) / atr
        f['beyond_open_range'] = sg * (cur['c'] - (orh if sg > 0 else orl)) / atr
    f['mins_since_open'] = m - (9 * 60 + 30)

    # --- breadth: do the other two indices agree, right now
    agree = same = 0
    for other in TKRS:
        if other == t['ticker']:
            continue
        ob = allbars.get(other) or {}
        if m not in ob:
            continue
        opast = sorted(k for k in ob if k <= m)
        if len(opast) < 6:
            continue
        same += 1
        if sg * (ob[m]['c'] - ob[opast[-6]]['c']) > 0:
            agree += 1
    f['breadth_agree'] = (agree / same) if same else None
    return f

def vwap_at(bars, past, back):
    """Session VWAP as of `back` bars ago, from the recorded bars."""
    if len(past) <= back:
        return None
    ks = past[:-back]
    pv = sum(((bars[k]['h'] + bars[k]['l'] + bars[k]['c']) / 3) * bars[k]['v'] for k in ks)
    v = sum(bars[k]['v'] for k in ks)
    return pv / v if v else None

def fwd(t, bars, n):
    m = mins(t['entry'])
    if m not in bars or not t.get('atr'):
        return None
    later = [k for k in bars if k > m]
    if not later:
        return None
    k = min((x for x in later if x >= m + n), default=None)
    if k is None:
        return None
    sg = 1.0 if t['side'] == 'CALL' else -1.0
    return sg * (bars[k]['c'] - bars[m]['c']) / t['atr']

rows = []
for eng, logdir in ENGINES.items():
    for t in load_trades(logdir):
        allb = {tk: load_bars(t['day'], tk) for tk in TKRS}
        b = allb.get(t['ticker']) or {}
        f = feats(t, b, allb)
        if f is None:
            continue
        r = dict(engine=eng, **{k: t[k] for k in ('day', 'bot', 'ticker', 'side', 'entry', 'pnl')})
        r.update(f)
        for n in (10, 15, 30):
            r['fwd%d' % n] = fwd(t, b, n)
        if r['fwd10'] is not None:
            rows.append(r)

FEATURES = ['rvol', 'vol_ratio_3_10', 'body_frac', 'bar_with_dir', 'run_5', 'run_15',
            'streak_with_dir', 'pos_in_range', 'vwap_slope_10', 'dist_vwap', 'dist_ema50',
            'ema_stack_with_dir', 'atr_pct', 'open_range_atr', 'beyond_open_range',
            'mins_since_open', 'breadth_agree']

def summarise(sub):
    if not sub:
        return None
    f10 = [r['fwd10'] for r in sub]
    return dict(n=len(sub), fwd10=round(st.mean(f10), 3),
                hit=round(100 * sum(1 for x in f10 if x > 0) / len(sub), 1),
                pnl_per_trade=round(sum(r['pnl'] for r in sub) / len(sub), 1))

CATEGORICAL = {
    'ema_stack_with_dir': {'low': (-1,), 'mid': (0,), 'high': (1,)},
    'breadth_agree': {'low': (0.0,), 'mid': (0.5,), 'high': (1.0,)},
}

def split(rows, feat, lo_q=0.33, hi_q=0.67):
    if feat in CATEGORICAL:
        g = {k: [] for k in ('low', 'mid', 'high')}
        for r in rows:
            v = r.get(feat)
            if v is None:
                continue
            for k, vals in CATEGORICAL[feat].items():
                if any(abs(v - x) < 1e-9 for x in vals):
                    g[k].append(r)
        if min(len(v) for v in g.values()) < 10:
            return None
        return {'cut_low': None, 'cut_high': None,
                **{k: summarise(v) for k, v in g.items()}}
    vals = sorted(r[feat] for r in rows if r.get(feat) is not None)
    if len(vals) < 30:
        return None
    lo = vals[int(len(vals) * lo_q)]
    hi = vals[int(len(vals) * hi_q)]
    if lo == hi:
        return None
    g = {'low': [], 'mid': [], 'high': []}
    for r in rows:
        v = r.get(feat)
        if v is None:
            continue
        g['low' if v <= lo else 'high' if v > hi else 'mid'].append(r)
    return {'cut_low': round(lo, 3), 'cut_high': round(hi, 3),
            **{k: summarise(v) for k, v in g.items()}}

days = sorted({r['day'] for r in rows})
half = days[len(days) // 2]
screen = {}
for feat in FEATURES:
    entry = {'all': split(rows, feat)}
    for eng in ENGINES:
        entry[eng] = split([r for r in rows if r['engine'] == eng], feat)
    entry['first_half'] = split([r for r in rows if r['day'] < half], feat)
    entry['second_half'] = split([r for r in rows if r['day'] >= half], feat)
    screen[feat] = entry

def spread(d):
    """high-minus-low in mean forward move, the effect size for one split."""
    if not d or not d.get('high') or not d.get('low'):
        return None
    return round(d['high']['fwd10'] - d['low']['fwd10'], 3)

def tstat(rows, feat):
    """Welch t for the high bucket's mean forward move against the low bucket's."""
    d = split(rows, feat)
    if not d:
        return None
    vals = {}
    for name in ('low', 'high'):
        if feat in CATEGORICAL:
            keep = CATEGORICAL[feat][name]
            xs = [r['fwd10'] for r in rows if r.get(feat) is not None
                  and any(abs(r[feat] - x) < 1e-9 for x in keep)]
        else:
            lo, hi = d['cut_low'], d['cut_high']
            xs = [r['fwd10'] for r in rows if r.get(feat) is not None
                  and ((r[feat] <= lo) if name == 'low' else (r[feat] > hi))]
        if len(xs) < 5:
            return None
        vals[name] = xs
    a, b = vals['high'], vals['low']
    va, vb = st.pvariance(a) / len(a), st.pvariance(b) / len(b)
    return round((st.mean(a) - st.mean(b)) / ((va + vb) ** 0.5), 2) if (va + vb) > 0 else None

ranked = []
for feat, e in screen.items():
    s_all, s_reg, s_new = spread(e['all']), spread(e['regular']), spread(e['newcode'])
    s_h1, s_h2 = spread(e['first_half']), spread(e['second_half'])
    parts = [s_reg, s_new, s_h1, s_h2]
    # same direction in both engines AND both halves, and at least a quarter of the
    # overall effect in each - sign agreement alone passes on noise
    consistent = (s_all is not None and all(p is not None for p in parts)
                  and all((p > 0) == (s_all > 0) for p in parts)
                  and all(abs(p) >= 0.25 * abs(s_all) for p in parts))
    ranked.append(dict(feature=feat, spread_all=s_all, t=tstat(rows, feat), regular=s_reg,
                       newcode=s_new, first_half=s_h1, second_half=s_h2, consistent=consistent))
ranked.sort(key=lambda r: -abs(r['spread_all'] or 0))

out = dict(trades=len(rows), days=len(days), split_day=half,
           baseline=summarise(rows),
           baseline_by_engine={e: summarise([r for r in rows if r['engine'] == e]) for e in ENGINES},
           ranked=ranked, screen=screen)
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)

with open(os.path.join(HERE, 'features.csv'), 'w', newline='') as fh:
    cols = ['engine', 'day', 'bot', 'ticker', 'side', 'entry', 'pnl', 'fwd10', 'fwd15', 'fwd30'] + FEATURES
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
    w.writeheader()
    for r in rows:
        w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

with open(os.path.join(HERE, 'screen.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['feature', 'spread_all', 't', 'regular', 'newcode', 'first_half',
                'second_half', 'consistent'])
    for r in ranked:
        w.writerow([r['feature'], r['spread_all'], r['t'], r['regular'], r['newcode'],
                    r['first_half'], r['second_half'], r['consistent']])

print('trades', len(rows), 'days', len(days), 'split at', half)
print('baseline', out['baseline'])
for r in ranked:
    print('%-20s all %+.3f t=%-6s reg %-7s new %-7s h1 %-7s h2 %-7s %s' % (
        r['feature'], r['spread_all'] or 0, r['t'], r['regular'], r['newcode'],
        r['first_half'], r['second_half'], 'CONSISTENT' if r['consistent'] else ''))
