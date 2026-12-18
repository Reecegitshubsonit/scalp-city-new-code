#!/usr/bin/env python3
"""Cross-day patterns over every paper day from 2026-10-29, for both logged engines.

Engines
  regular : ~/scalp-city/logs/*-live.jsonl          (port 8010, the view on :5174)
  newcode : ~/scalp-city-ema5/logs-ema5/*-live.jsonl (port 8011, the view on :5175)

Trades are rebuilt from the live logs: ENTRY_FILL -> trade_closed per bot. While a trade is
managing, each minute tick carries open_pnl, so the per-minute profit path, the maximum
favourable excursion (MFE) and the maximum adverse excursion (MAE) are reconstructed from
bar closes. Intrabar extremes are NOT visible, so MFE/MAE are lower bounds.

Writes results.json, trades.csv and tables/*.csv next to this file.
"""
import csv, glob, json, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
START = '2026-10-29'
ENGINES = {
    'regular': '/home/ronaldsecret/scalp-city/logs',
    'newcode': '/home/ronaldsecret/scalp-city-ema5/logs-ema5',
}

def mins(hhmmss):
    return int(hhmmss[:2]) * 60 + int(hhmmss[3:5])

def load(logdir):
    """Every closed trade in logdir from START, with its per-minute open_pnl path."""
    trades, refusals, days = [], [], {}
    for path in sorted(glob.glob(os.path.join(logdir, '*-live.jsonl'))):
        day = os.path.basename(path)[:10]
        if day < START:
            continue
        days.setdefault(day, 0)
        live = []
        for ln in open(path):
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get('mode') == 'live':
                live.append(e)
        openb = {}
        for e in live:
            bot, kind, t = e.get('bot'), e['kind'], e['time'][11:19]
            code = e.get('reason_code')
            if code == 'ORDER_FAILED':
                why = (e.get('reason_text') or '').split(':')[-1].strip()
                refusals.append(dict(day=day, bot=bot, time=t, why=why))
            if kind == 'fill' and code == 'ENTRY_FILL':
                openb[bot] = dict(
                    day=day, bot=bot, ticker=e['ticker'], entry=t, entry_price=e['fill_price'],
                    qty=e['qty'], contract=e['contract'],
                    side='PUT' if 'P00' in e['contract'] else 'CALL',
                    inp=e.get('inputs') or {}, path=[], mfe=0.0, mae=0.0, peak=t)
            if kind == 'tick' and e['state'] == 'managing' and bot in openb:
                o, p = openb[bot], e.get('open_pnl')
                if p is not None:
                    o['path'].append(p)
                    if p > o['mfe']:
                        o['mfe'], o['peak'] = p, t
                    if p < o['mae']:
                        o['mae'] = p
            if kind == 'state_change' and str(code).startswith('EXIT_') and bot in openb:
                openb[bot]['exit_code'] = code
            if kind == 'trade_closed' and bot in openb:
                o = openb.pop(bot)
                o['exit'] = t
                o['pnl'] = e['pnl']
                o['hold'] = mins(t) - mins(o['entry'])
                o.setdefault('exit_code', code)
                i = o.pop('inp')
                o['und'] = i.get('price')
                o['vwap'] = i.get('vwap')
                o['ema50'] = i.get('ema50')
                o['atr'] = i.get('atr')
                trades.append(o)
    return trades, refusals, sorted(days)

def ext(t, level):
    """ATRs price sat beyond `level` in the trade's own direction at entry (+ = already extended)."""
    a, u, v = t.get('atr'), t.get('und'), t.get(level)
    if not a or u is None or v is None:
        return None
    d = (v - u) if t['side'] == 'PUT' else (u - v)
    return d / a

def bucket(x, edges):
    if x is None:
        return 'unknown'
    for lo, hi, name in edges:
        if lo <= x < hi:
            return name
    return edges[-1][2]

EXT_EDGES = [(-99, -0.5, 'a <-0.5 (against)'), (-0.5, 0.5, 'b -0.5..0.5 (at level)'),
             (0.5, 1.5, 'c 0.5..1.5'), (1.5, 3.0, 'd 1.5..3.0'), (3.0, 99, 'e >3.0 (stretched)')]

def agg(rows):
    n = len(rows)
    pnl = round(sum(r['pnl'] for r in rows), 2)
    w = sum(1 for r in rows if r['pnl'] > 0)
    return dict(n=n, pnl=pnl, wins=w,
                win_pct=round(100 * w / n, 1) if n else 0.0,
                per_trade=round(pnl / n, 2) if n else 0.0)

def by(rows, key):
    g = collections.defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return {k: agg(v) for k, v in sorted(g.items(), key=lambda kv: str(kv[0]))}

def breakeven(trades, arm):
    """Move the stop to break-even once open profit reaches `arm` dollars on a bar close.

    A trade that arms and later closes a bar at or below break-even is scratched to 0; the rest
    keep their real P&L. This charges the rule for the winners it scratches as well as crediting
    the losers it saves. Fills at exactly break-even, no slippage, minute closes only.
    """
    tot = saved = scratched_w = 0.0
    nsave = nscratch = 0
    for t in trades:
        p = t['path']
        hit = next((i for i, v in enumerate(p) if v >= arm), None)
        if hit is None or not any(v <= 0 for v in p[hit + 1:]):
            tot += t['pnl']
            continue
        tot += 0.0
        if t['pnl'] < 0:
            saved += -t['pnl']; nsave += 1
        elif t['pnl'] > 0:
            scratched_w += t['pnl']; nscratch += 1
    return dict(arm=arm, total=round(tot, 2), losers_saved=nsave, dollars_saved=round(saved, 2),
                winners_scratched=nscratch, dollars_given_up=round(scratched_w, 2))

out = {'start': START, 'engines': {}}
for name, logdir in ENGINES.items():
    tr, refu, days = load(logdir)
    losers = [t for t in tr if t['pnl'] < 0]
    winners = [t for t in tr if t['pnl'] > 0]

    # --- trades that were in profit on a bar close and still finished red
    green = {}
    for thr in (0, 100, 250, 500, 1000):
        g = [t for t in losers if t['mfe'] > thr]
        green[thr] = dict(n=len(g), pct_of_losers=round(100 * len(g) / len(losers), 1) if losers else 0,
                          peak_surrendered=round(sum(t['mfe'] for t in g), 2),
                          realised=round(sum(t['pnl'] for t in g), 2))

    # --- same signal taken by 2+ bots in the same minute and the same direction
    clus = collections.defaultdict(list)
    for t in tr:
        clus[(t['day'], t['entry'], t['side'])].append(t)
    cl = [v for v in clus.values() if len(v) > 1]
    clustered = [t for v in cl for t in v]
    solo = [t for v in clus.values() if len(v) == 1 for t in v]

    # --- a bot re-entering the same side within 15 min of its own stop-out
    tr_by_bot = collections.defaultdict(list)
    for t in sorted(tr, key=lambda x: (x['day'], x['entry'])):
        tr_by_bot[t['bot']].append(t)
    revenge = []
    for bot, ts in tr_by_bot.items():
        for prev, nxt in zip(ts, ts[1:]):
            if (prev['day'] == nxt['day'] and prev['pnl'] < 0 and prev['side'] == nxt['side']
                    and 0 <= mins(nxt['entry']) - mins(prev['exit']) <= 15):
                revenge.append(nxt)

    out['engines'][name] = dict(
        logdir=logdir, days=len(days), first=days[0], last=days[-1],
        overall=agg(tr),
        avg_win=round(sum(t['pnl'] for t in winners) / len(winners), 2) if winners else 0,
        avg_loss=round(sum(t['pnl'] for t in losers) / len(losers), 2) if losers else 0,
        green_then_red=green,
        total_mfe_on_losers=round(sum(t['mfe'] for t in losers), 2),
        breakeven_sweep=[breakeven(tr, a) for a in (150, 250, 350, 500, 750, 1000)],
        by_family=by(tr, lambda r: r['bot'].split('-', 1)[1]),
        by_ticker=by(tr, lambda r: r['ticker']),
        by_hour=by(tr, lambda r: r['entry'][:2]),
        by_side=by(tr, lambda r: r['side']),
        by_exit=by(tr, lambda r: r.get('exit_code') or '?'),
        by_hold=by(tr, lambda r: ('a 0-4m' if r['hold'] < 5 else 'b 5-9m' if r['hold'] < 10
                                  else 'c 10-19m' if r['hold'] < 20 else 'd 20-39m' if r['hold'] < 40
                                  else 'e 40m+')),
        by_vwap_extension=by(tr, lambda r: bucket(ext(r, 'vwap'), EXT_EDGES)),
        by_ema50_extension=by(tr, lambda r: bucket(ext(r, 'ema50'), EXT_EDGES)),
        clusters=dict(groups=len(cl), trades=len(clustered), **agg(clustered)),
        solo=agg(solo),
        cluster_groups_losing=sum(1 for v in cl if sum(x['pnl'] for x in v) < 0),
        reentry_after_stop=agg(revenge),
        refusals=dict(total=len(refu), by_reason=dict(collections.Counter(r['why'] for r in refu)),
                      by_bot=dict(collections.Counter(r['bot'] for r in refu).most_common(5))),
        by_day={d: agg([t for t in tr if t['day'] == d]) for d in days},
    )
    with open(os.path.join(HERE, 'trades-%s.csv' % name), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['day', 'bot', 'ticker', 'side', 'entry', 'exit', 'hold_min', 'pnl', 'mfe',
                    'mae', 'peak_at', 'exit_code', 'qty', 'entry_price', 'und', 'vwap', 'ema50',
                    'atr', 'vwap_ext_atr', 'ema50_ext_atr'])
        for t in sorted(tr, key=lambda x: (x['day'], x['entry'])):
            e1, e2 = ext(t, 'vwap'), ext(t, 'ema50')
            w.writerow([t['day'], t['bot'], t['ticker'], t['side'], t['entry'], t['exit'],
                        t['hold'], t['pnl'], t['mfe'], t['mae'], t['peak'], t.get('exit_code'),
                        t['qty'], t['entry_price'], t['und'], t['vwap'], t['ema50'], t['atr'],
                        round(e1, 2) if e1 is not None else '', round(e2, 2) if e2 is not None else ''])

# --- the two engines on the same calendar days
a, b = out['engines']['regular']['by_day'], out['engines']['newcode']['by_day']
same = sorted(set(a) & set(b))
out['matched_days'] = dict(
    n=len(same),
    regular=round(sum(a[d]['pnl'] for d in same), 2),
    newcode=round(sum(b[d]['pnl'] for d in same), 2),
    newcode_better=sum(1 for d in same if b[d]['pnl'] > a[d]['pnl']),
    both_red=sum(1 for d in same if a[d]['pnl'] < 0 and b[d]['pnl'] < 0),
    both_green=sum(1 for d in same if a[d]['pnl'] > 0 and b[d]['pnl'] > 0),
    disagree=sum(1 for d in same if (a[d]['pnl'] > 0) != (b[d]['pnl'] > 0)),
    per_day={d: dict(regular=a[d]['pnl'], newcode=b[d]['pnl'],
                     delta=round(b[d]['pnl'] - a[d]['pnl'], 2)) for d in same},
)

with open(os.path.join(HERE, 'results.json'), 'w') as f:
    json.dump(out, f, indent=1)
print('days', len(same))
for name in ENGINES:
    e = out['engines'][name]
    print(name, e['overall'], 'avg_win', e['avg_win'], 'avg_loss', e['avg_loss'])
