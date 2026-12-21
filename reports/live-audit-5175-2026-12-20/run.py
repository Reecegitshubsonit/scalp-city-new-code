"""Re-run, on the NEW-CODE engine's own logs, the live-log questions that were first answered against V2.

Engine: ~/scalp-city-ema5, port 8011, view 5175. Reads logs-ema5/*-live.jsonl only.
Research only; reads nothing from ~/scalp-city.

Usage: ~/scalp-city/.venv/bin/python reports/live-audit-5175-2026-12-20/run.py
"""
import json, glob, os, collections, statistics

LOGS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "logs-ema5")
FILES = sorted(glob.glob(os.path.join(LOGS, "*-live.jsonl")))
TICKERS = ("QQQ", "SPY", "IWM")


def events(path):
    for line in open(path):
        try:
            yield json.loads(line)
        except Exception:
            continue


print(f"engine logs: {LOGS}")
print(f"days: {len(FILES)}  {os.path.basename(FILES[0])[:10]} .. {os.path.basename(FILES[-1])[:10]}\n")

# ---- 1. EMA50 bot: what happens inside its 10:00-10:59 window, per bot-day ----
print("=" * 78)
print("1. EMA50 bot-days, 10:00-10:59 ET window")
print("=" * 78)
tally = collections.Counter()
per_day = []
for f in FILES:
    day = os.path.basename(f)[:10]
    per = collections.defaultdict(collections.Counter)
    for ev in events(f):
        b = ev.get("bot") or ""
        if "EMA50" not in b:
            continue
        t = ev["time"][11:19]
        if "10:00:00" <= t < "11:00:00":
            per[b][ev.get("reason_code")] += 1
    row = {"day": day}
    for tk in TICKERS:
        c = per.get(f"{tk}-EMA50")
        tally["bot_days"] += 1
        if not c:
            tally["no_log_in_window"] += 1
            row[tk] = "no log"
            continue
        if c.get("ENGINE_DAILY_LOSS") or c.get("DAILY_LOSS"):
            tally["locked"] += 1
            row[tk] = "locked"
        elif c.get("SIGNAL"):
            tally["signal"] += 1
            row[tk] = "signal" + (" filled" if c.get("ENTRY_FILL") else " unfilled")
            if c.get("ENTRY_FILL"):
                tally["filled"] += 1
        else:
            tally["no_cross"] += 1
            row[tk] = "no cross"
        for code in ("LOSS_ROOM", "RISK_UNKNOWN", "WIDE_SPREAD", "NO_QUOTE", "BAD_QUOTE", "CASH_LIMIT", "SIZE_LIMIT"):
            if c.get(code):
                tally["refused_" + code] += 1
    per_day.append(row)
print(f"{'day':12} {'QQQ':>16} {'SPY':>16} {'IWM':>16}")
for r in per_day:
    print(f"{r['day']:12} {r['QQQ']:>16} {r['SPY']:>16} {r['IWM']:>16}")
print("\ntotals:", dict(tally))

# ---- 2. every bot: signals that never became a fill, and why ----
print("\n" + "=" * 78)
print("2. Refused entries, all bots, all days")
print("=" * 78)
refused = collections.Counter()
refused_bot = collections.Counter()
for f in FILES:
    for ev in events(f):
        if ev.get("kind") == "order_rejected":
            refused[ev.get("reason_code")] += 1
            refused_bot[(ev.get("bot"), ev.get("reason_code"))] += 1
print("by reason:", dict(refused) or "none")
if refused_bot:
    for k, v in sorted(refused_bot.items(), key=lambda x: -x[1])[:15]:
        print(f"  {k[0]:12} {k[1]:20} {v}")

# ---- 3. the stuck-pending bug: a bot emitting ticks in state 'fired' with no order result ----
print("\n" + "=" * 78)
print("3. Bots wedged in state 'fired' (signal sent, no fill and no rejection)")
print("=" * 78)
stuck = []
for f in FILES:
    day = os.path.basename(f)[:10]
    runs = collections.defaultdict(int)
    last = {}
    for ev in events(f):
        b = ev.get("bot")
        if not b:
            continue
        if ev.get("kind") == "tick" and ev.get("state") == "fired":
            runs[b] += 1
            last[b] = ev["time"][11:19]
        elif ev.get("kind") == "tick":
            runs[b] = 0
    for b, n in runs.items():
        if n >= 3:     # 3+ consecutive 1-minute ticks still in 'fired' = never resolved
            stuck.append((day, b, n, last[b]))
if stuck:
    for day, b, n, t in stuck:
        print(f"  {day} {b:12} {n:4} ticks in 'fired', last {t}")
    print(f"\n  {len(stuck)} wedged bot-days")
else:
    print("  none")

# ---- 4. day P&L and exit mix ----
print("\n" + "=" * 78)
print("4. Realised P&L by exit reason")
print("=" * 78)
by_exit = collections.defaultdict(list)
by_tk = collections.defaultdict(list)
day_tot = {}
for f in FILES:
    day = os.path.basename(f)[:10]
    why = {}
    tot = 0.0
    for ev in events(f):
        b, code = ev.get("bot"), str(ev.get("reason_code", ""))
        if ev.get("kind") == "state_change" and code.startswith("EXIT_") and code != "EXIT_RETRY":
            why[b] = code[5:]
        if ev.get("kind") == "trade_closed":
            p = ev.get("pnl")
            if p is None:
                continue
            by_exit[why.pop(b, "?")].append(p)
            by_tk[ev.get("ticker")].append(p)
            tot += p
    day_tot[day] = tot
print(f"{'exit':14} {'n':>4} {'total $':>10} {'avg $':>8} {'median $':>9}")
for k in sorted(by_exit, key=lambda x: -len(by_exit[x])):
    v = by_exit[k]
    print(f"{k:14} {len(v):4} {sum(v):10.0f} {sum(v)/len(v):8.0f} {statistics.median(v):9.0f}")
print(f"\n{'ticker':14} {'n':>4} {'total $':>10} {'avg $':>8}")
for k in sorted(by_tk):
    v = by_tk[k]
    print(f"{k:14} {len(v):4} {sum(v):10.0f} {sum(v)/len(v):8.0f}")
tot = sum(day_tot.values())
print(f"\nall days net {tot:+.0f} over {len(day_tot)} days, "
      f"{sum(1 for v in day_tot.values() if v > 0)} up / {sum(1 for v in day_tot.values() if v < 0)} down")
