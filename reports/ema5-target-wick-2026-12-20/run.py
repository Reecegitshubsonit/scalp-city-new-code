import json,glob,os,collections,statistics,datetime

BASE="/home/ronaldsecret/scalp-city-ema5"
ET=datetime.timezone(datetime.timedelta(hours=-5))

def bars(day,tk):
    p=f"{BASE}/data/webull-ema5/{day}/stock-{tk}.json"
    if not os.path.exists(p): return None
    out={}
    for r in json.load(open(p)):
        t=datetime.datetime.fromisoformat(r["time"].replace("+0000","+00:00")).astimezone(ET)
        out[t.strftime("%H:%M")]=(float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]))
    return out

trades=[]
for f in sorted(glob.glob(BASE+"/logs-ema5/*-live.jsonl")):
    day=os.path.basename(f)[:10]
    cur={}
    for l in open(f):
        ev=json.loads(l); b=ev.get("bot")
        if not b: continue
        if ev.get("kind")=="order_sent" and ev.get("reason_code")=="BUY_OPEN":
            cur[b]={"day":day,"bot":b,"tk":ev["ticker"],"stop":ev.get("stop_und"),"tgt":ev.get("target_und")}
        if ev.get("kind")=="fill" and ev.get("reason_code")=="ENTRY_FILL" and b in cur:
            cur[b]["entry_t"]=ev["time"][11:16]; cur[b]["entry_px"]=ev.get("fill_price")
            cur[b]["side"]="CALL" if "C0" in (ev.get("contract") or "") else "PUT"
        if ev.get("kind")=="state_change" and str(ev.get("reason_code","")).startswith("EXIT_") and b in cur:
            cur[b].setdefault("why",ev["reason_code"])
        if ev.get("kind")=="fill" and ev.get("reason_code")=="EXIT_FILL" and b in cur:
            cur[b]["exit_t"]=ev["time"][11:16]; cur[b]["exit_px"]=ev.get("fill_price")
        if ev.get("kind")=="trade_closed" and b in cur:
            r=cur[b]; r["pnl"]=ev.get("pnl")
            if r.get("entry_t") and r.get("exit_t") and r.get("tgt") is not None: trades.append(r)
            cur[b]={}

print(f"trades with levels: {len(trades)}")

# --- per ticker, by exit ---
agg=collections.defaultdict(list)
for t in trades: agg[(t["tk"], t.get("why","?"))].append(t["pnl"])
print(f"\n{'ticker':7} {'exit':13} {'n':>4} {'avg $':>8} {'median $':>9} {'total $':>9}")
for k in sorted(agg):
    v=agg[k]
    print(f"{k[0]:7} {k[1]:13} {len(v):4} {sum(v)/len(v):8.0f} {statistics.median(v):9.0f} {sum(v):9.0f}")

# --- ATR implied by target distance (2 ATR) ---
print(f"\n{'ticker':7} {'n':>4} {'median 2ATR target dist':>24} {'as % of price':>14}")
for tk in ("QQQ","SPY","IWM"):
    ds=[abs(t["tgt"]-(t["tgt"]+t["stop"])/2)*0 or abs(t["tgt"]-t["stop"])/3 for t in trades if t["tk"]==tk]
    # stop is 1 ATR below entry, target 2 ATR above -> |tgt-stop| = 3 ATR
    atr=[abs(t["tgt"]-t["stop"])/3 for t in trades if t["tk"]==tk]
    px=[(t["tgt"]+2*t["stop"])/3 for t in trades if t["tk"]==tk]  # entry approx
    if not atr: continue
    m=statistics.median(atr)*2
    print(f"{tk:7} {len(atr):4} {m:24.3f} {m/statistics.median(px)*100:13.3f}%")

# --- wick touches ---
res=collections.Counter(); detail=[]
for t in trades:
    bb=bars(t["day"],t["tk"])
    if bb is None: continue
    ts=sorted(k for k in bb if t["entry_t"]<k<=t["exit_t"])
    if not ts: continue
    sgn=1 if t["side"]=="CALL" else -1
    tgt_wick=tgt_close=stop_wick=False
    first=None
    for k in ts:
        o,h,lo,c=bb[k]
        hit_t = (h>=t["tgt"]) if sgn>0 else (lo<=t["tgt"])
        hit_s = (lo<=t["stop"]) if sgn>0 else (h>=t["stop"])
        if hit_t:
            tgt_wick=True
            if first is None: first="TARGET"
        if hit_s:
            stop_wick=True
            if first is None: first="STOP"
        if (c>=t["tgt"]) if sgn>0 else (c<=t["tgt"]): tgt_close=True
    res[(t.get("why"), "tgt_wick" if tgt_wick else "no_tgt_wick", "stop_wick" if stop_wick else "no_stop_wick", f"first={first}")]+=1
    detail.append((t,tgt_wick,tgt_close,stop_wick,first))

print(f"\n--- of {len(detail)} trades with bar data ---")
stops=[d for d in detail if d[0].get("why")=="EXIT_STOP"]
tw=[d for d in stops if d[1]]
print(f"EXIT_STOP trades: {len(stops)}; of those, target was wicked at some point: {len(tw)} ({len(tw)/max(1,len(stops))*100:.0f}%)")
twf=[d for d in stops if d[4]=="TARGET"]
print(f"  of those, target wick came BEFORE any stop touch: {len(twf)}")
print(f"  their total actual P&L: {sum(d[0]['pnl'] for d in twf):+.0f}")
tg=[d for d in detail if d[0].get("why")=="EXIT_TARGET"]
sw=[d for d in tg if d[3]]
print(f"\nEXIT_TARGET trades: {len(tg)}; of those, stop was wicked at some point: {len(sw)} ({len(sw)/max(1,len(tg))*100:.0f}%)")
swf=[d for d in tg if d[4]=="STOP"]
print(f"  of those, stop wick came BEFORE the target touch: {len(swf)}")
print(f"  their total actual P&L: {sum(d[0]['pnl'] for d in swf):+.0f}")
