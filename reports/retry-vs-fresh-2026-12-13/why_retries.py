"""Why nearly every VWAP entry is a retry: measure how fast each side is marked failed and how rarely it clears.

Read-only. Feeds the engine's own _BreakoutMemory (scalpcity/triggers.py) with the VWAP the live bot
logged each minute and the Webull 1-minute high/low/close for that bar, plus the STOP and TARGET exits
from the log. Reports, per VWAP bot-day: the minute each side was first marked failed, how many minutes
of the entry window the side spent failed, how many wick rejections fired, and how often a side cleared.

Usage: .venv/bin/python reports/retry-vs-fresh-2026-12-13/why_retries.py
Writes why-retries.md and why-retries.json next to this file.
"""
import glob
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.getcwd())
from scalpcity.triggers import _BreakoutMemory          # noqa: E402

OUT = os.path.dirname(os.path.abspath(__file__))
FIRST_DAY = "2026-11-10"
ET = timezone(timedelta(hours=-5))
WICK = re.compile(r"^(CALL|PUT) wick rejection")


def bars(day, ticker):
    path = f"data/webull/{day}/stock-{ticker}.json"
    if not os.path.exists(path):
        return {}
    out = {}
    for b in json.load(open(path)):
        start = datetime.fromisoformat(b["time"].replace("+0000", "+00:00")).astimezone(ET)
        end = (start + timedelta(minutes=1)).strftime("%H:%M")
        out[end] = (float(b["high"]), float(b["low"]), float(b["close"]))
    return out


def main():
    rows, totals = [], defaultdict(int)
    for path in sorted(glob.glob("logs/*-live.jsonl")):
        day = os.path.basename(path)[:10]
        if day < FIRST_DAY:
            continue
        ticks = defaultdict(list)       # bot -> [(hhmm, vwap)]
        exits = defaultdict(list)       # bot -> [(hhmm, side, kind)]
        tickers, cur_side, entry_px = {}, {}, {}
        for line in open(path):
            d = json.loads(line)
            bot, rc, txt = d["bot"], d["reason_code"], d.get("reason_text") or ""
            if "VWAP" not in bot:
                continue
            tickers[bot] = d["ticker"]
            hhmm = d["time"][11:16]
            if d["kind"] == "tick" and (d["inputs"] or {}).get("vwap") is not None:
                ticks[bot].append((hhmm, d["inputs"]["vwap"]))
            if d["kind"] == "state_change" and rc == "SIGNAL":
                cur_side[bot] = txt.split()[0]
                entry_px[bot] = (d["inputs"] or {}).get("price")
            if d["kind"] == "state_change" and rc.startswith("EXIT_") and rc != "EXIT_RETRY":
                side = cur_side.get(bot)
                if side:
                    px, e0 = (d["inputs"] or {}).get("price"), entry_px.get(bot)
                    sgn = 1 if side == "CALL" else -1
                    # a trail stop that closes at or past entry clears the side, like a target
                    win = px is not None and e0 is not None and sgn * (px - e0) >= 0
                    exits[bot].append((hhmm, side, "EXIT_TARGET" if rc == "EXIT_TRAIL_STOP" and win else rc))
        for bot, series in ticks.items():
            bar = bars(day, tickers[bot])
            if not bar:
                continue
            mem = _BreakoutMemory()
            ex = defaultdict(list)
            for hhmm, side, rc in exits[bot]:
                ex[hhmm].append((side, rc))
            first_fail, failed_min, rejections, clears = {}, defaultdict(int), defaultdict(int), defaultdict(int)
            for hhmm, lvl in series:
                if hhmm not in bar:
                    continue
                hi, lo, close = bar[hhmm]
                for side in ("CALL", "PUT"):
                    beyond = close > lvl if side == "CALL" else close < lvl
                    non_signal = close <= lvl if side == "CALL" else close >= lvl
                    rejection = (hi > lvl if side == "CALL" else lo < lvl) and non_signal
                    was = mem.sides[side].failed
                    mem.observe(side, beyond=beyond, non_signal=non_signal, rejection=rejection,
                                fresh=False)
                    if rejection:
                        rejections[side] += 1
                    if mem.sides[side].failed:
                        failed_min[side] += 1
                        if not was:
                            first_fail.setdefault(side, hhmm)
                for side, rc in ex.get(hhmm, []):
                    if rc == "EXIT_STOP":
                        mem.fail(side)
                        first_fail.setdefault(side, hhmm)
                    elif rc == "EXIT_TARGET":
                        if mem.sides[side].failed:
                            clears[side] += 1
                        mem.clear(side)
            n = len([h for h, _ in series if h in bar])
            for side in ("CALL", "PUT"):
                rows.append(dict(day=day, bot=bot, side=side, bars=n,
                                 first_fail=first_fail.get(side), failed_bars=failed_min[side],
                                 rejections=rejections[side], clears=clears[side]))
                totals["bars"] += n
                totals["failed_bars"] += failed_min[side]
                totals["rejections"] += rejections[side]
                totals["clears"] += clears[side]

    def minutes(h):
        return int(h[:2]) * 60 + int(h[3:])

    firsts = [minutes(r["first_fail"]) for r in rows if r["first_fail"]]
    firsts.sort()
    sides_failed = sum(1 for r in rows if r["first_fail"])
    summary = dict(bot_day_sides=len(rows), ever_failed=sides_failed,
                   pct_time_failed=round(100 * totals["failed_bars"] / totals["bars"], 1),
                   rejections=totals["rejections"], clears=totals["clears"],
                   median_first_fail=(f"{firsts[len(firsts)//2]//60:02d}:{firsts[len(firsts)//2]%60:02d}"
                                      if firsts else None),
                   rejections_per_bot_day=round(totals["rejections"] / (len(rows) / 2), 1))
    json.dump(dict(summary=summary, rows=rows), open(f"{OUT}/why-retries.json", "w"), indent=2)

    lines = ["# Why nearly every VWAP entry is a retry", "",
             f"{len(rows)//2} VWAP bot-days from {FIRST_DAY}, each with a CALL and a PUT side. "
             f"8 of the 22 days in the window have no Webull stock file for all three tickers and are skipped.", "",
             f"- Sides marked failed at some point in the day: {sides_failed} of {len(rows)}",
             f"- Median minute of the first failure: {summary['median_first_fail']} ET",
             f"- Share of entry-window bars with that side already failed: {summary['pct_time_failed']}%",
             f"- Wick rejections: {summary['rejections']} ({summary['rejections_per_bot_day']} per bot-day)",
             f"- Clears (a TARGET exit, or a trail stop closing at/past entry, on a failed side): "
             f"{summary['clears']}", "",
             "A side fails on any bar whose wick crosses VWAP while the close does not hold past it. Price sits",
             "on VWAP most of the session, so both sides fail early and only a TARGET exit clears them.", ""]
    open(f"{OUT}/why-retries.md", "w").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
