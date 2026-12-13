"""Split live paper trades into failed-breakout retry entries and ordinary (fresh) entries.

Read-only. Reconstructs each bot's per-side failure memory from the event log the same way
scalpcity/triggers.py _BreakoutMemory does: a side fails on a STOP exit, on a trail stop that
closed against the entry, and on a logged wick rejection; a TARGET exit (or a trail stop that
closed at/past entry) clears it. Any entry taken while the side is failed could only have come
from the two-consecutive-closes retry path.

Usage: .venv/bin/python reports/retry-vs-fresh-2026-12-13/analyze.py
Writes trades.csv, summary.md, summary.json next to this file.
"""
import csv
import glob
import statistics as st
import json
import os
import re
from collections import defaultdict

OUT = os.path.dirname(os.path.abspath(__file__))
FIRST_DAY = "2026-11-10"
SIDE_OF = re.compile(r"^(CALL|PUT) signal")
WICK = re.compile(r"^(CALL|PUT) wick rejection")
HOLD1 = re.compile(r"^(CALL|PUT) failed-breakout retry blocked: 1/2")


def main():
    trades = []
    for path in sorted(glob.glob("logs/*-live.jsonl")):
        day = os.path.basename(path)[:10]
        if day < FIRST_DAY:      # failed-breakout memory landed 2026-11-06 (d45eba2), range retry 2026-11-10 (4d52634)
            continue
        failed = defaultdict(lambda: defaultdict(bool))   # bot -> side -> failed
        cur = {}                                          # bot -> open trade dict
        last_hold1 = {}                                   # bot -> (side, seq)
        prev_tick = {}                                    # bot -> last tick inputs
        for line in open(path):
            d = json.loads(line)
            bot, kind, rc = d["bot"], d["kind"], d["reason_code"]
            txt = d.get("reason_text") or ""
            inp = d.get("inputs") or {}
            if kind == "tick":
                m = WICK.match(txt)
                if m:
                    failed[bot][m.group(1)] = True
            if kind == "state_change" and rc == "SIGNAL":
                m = SIDE_OF.match(txt)
                if not m:
                    continue
                side = m.group(1)
                prev = prev_tick.get(bot) or {}
                prev_txt = prev.get("_txt") or ""
                m2 = HOLD1.match(prev_txt)
                hold1_prev = bool(m2 and m2.group(1) == side)
                fresh_cross = None
                if "VWAP" in bot and prev.get("vwap") is not None and inp.get("vwap") is not None:
                    pc, pv, c, v = prev["price"], prev["vwap"], inp["price"], inp["vwap"]
                    fresh_cross = (pc < pv and c > v) if side == "CALL" else (pc > pv and c < v)
                cur[bot] = dict(day=day, bot=bot, ticker=d["ticker"], side=side,
                                sig_t=d["time"][11:16], sig_px=inp.get("price"),
                                mem_failed=failed[bot][side],
                                hold1_prev=hold1_prev,
                                fresh_cross=fresh_cross,
                                retry=(not fresh_cross) if fresh_cross is not None
                                      else (hold1_prev or failed[bot][side]))
            elif kind == "state_change" and rc.startswith("EXIT_") and rc != "EXIT_RETRY" and bot in cur:
                cur[bot]["exit_code"] = rc
                cur[bot]["exit_px"] = inp.get("price")
            elif kind == "trade_closed" and bot in cur:
                t = cur.pop(bot)
                t["pnl"] = d.get("pnl")
                side, code = t["side"], t.get("exit_code", "")
                sgn = 1 if side == "CALL" else -1
                win_close = (t.get("exit_px") is not None and t.get("sig_px") is not None
                             and sgn * (t["exit_px"] - t["sig_px"]) >= 0)
                if code == "EXIT_STOP" or (code == "EXIT_TRAIL_STOP" and not win_close):
                    failed[bot][side] = True
                elif code == "EXIT_TARGET" or (code == "EXIT_TRAIL_STOP" and win_close):
                    failed[bot][side] = False
                trades.append(t)
            if kind == "tick" and inp.get("price") is not None:
                prev_tick[bot] = dict(inp, _txt=txt)

    trades = [t for t in trades if t.get("pnl") is not None and not t["bot"].endswith("EMA50")]
    with open(f"{OUT}/trades.csv", "w", newline="") as f:
        cols = ["day", "bot", "ticker", "side", "sig_t", "sig_px", "exit_code", "exit_px",
                "pnl", "retry", "hold1_prev", "fresh_cross", "mem_failed"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for t in sorted(trades, key=lambda x: (x["day"], x["sig_t"])):
            w.writerow(t)

    def stats(rows):
        n = len(rows)
        pnl = sum(r["pnl"] for r in rows)
        wins = [r for r in rows if r["pnl"] > 0]
        return dict(trades=n, pnl=round(pnl, 2), wins=len(wins),
                    win_rate=round(100 * len(wins) / n, 1) if n else None,
                    avg=round(pnl / n, 2) if n else None)

    summary = {"all": stats(trades),
               "retry": stats([t for t in trades if t["retry"]]),
               "fresh": stats([t for t in trades if not t["retry"]]),
               "by_trigger": {}, "by_trigger_side": {}, "disagreements": 0}
    for trig in ("VWAP", "RANGE"):
        rows = [t for t in trades if t["bot"].endswith(trig)]
        if not rows:
            continue
        summary["by_trigger"][trig] = {
            "retry": stats([t for t in rows if t["retry"]]),
            "fresh": stats([t for t in rows if not t["retry"]])}
    for trig in ("VWAP", "RANGE"):
        for side in ("CALL", "PUT"):
            rows = [t for t in trades if t["bot"].endswith(trig) and t["side"] == side]
            if rows:
                summary["by_trigger_side"][f"{trig}-{side}"] = {
                    "retry": stats([t for t in rows if t["retry"]]),
                    "fresh": stats([t for t in rows if not t["retry"]])}
    # independent check: on VWAP bots a retry entry must not be a fresh close-cross
    vw = [t for t in trades if t["fresh_cross"] is not None]
    summary["first_day"] = FIRST_DAY
    summary["vwap_mem_disagree"] = sum(1 for t in vw if t["retry"] != t["mem_failed"])
    summary["vwap_tests_disagree"] = sum(1 for t in vw if t["retry"] != t["hold1_prev"])
    summary["vwap_checked"] = len(vw)
    summary["retry_confirmed_by_hold_text"] = sum(1 for t in trades if t["retry"] and t["hold1_prev"])

    with open(f"{OUT}/summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    def row(name, s):
        return f"| {name} | {s['trades']} | {s['wins']} | {s['win_rate']} | {s['pnl']:+.0f} | {s['avg']:+.0f} |"

    lines = ["# Failed-breakout retry entries vs ordinary entries", "",
             f"Live paper logs from {FIRST_DAY} (the first full day with the failed-breakout memory in the "
             f"engine), {len(set(t['day'] for t in trades))} days, {len(trades)} closed trades.", "",
             "| group | trades | wins | win % | P&L | avg |", "|---|---|---|---|---|---|",
             row("all", summary["all"]), row("retry", summary["retry"]), row("fresh", summary["fresh"]), ""]
    for trig, s in summary["by_trigger"].items():
        lines += [f"## {trig}", "", "| group | trades | wins | win % | P&L | avg |", "|---|---|---|---|---|---|",
                  row("retry", s["retry"]), row("fresh", s["fresh"]), ""]
    lines += ["## By side", "", "| group | trades | wins | win % | P&L | avg |", "|---|---|---|---|---|---|"]
    for k, s in summary["by_trigger_side"].items():
        lines += [row(f"{k} retry", s["retry"]), row(f"{k} fresh", s["fresh"])]
    lines += ["", "## Dispersion and per-day effect", "",
              "| group | n | sum | mean | median | sd | best | sum without best |", "|---|---|---|---|---|---|---|---|"]
    for trig in ("VWAP", "RANGE"):
        for flag in (True, False):
            v = sorted(t["pnl"] for t in trades if t["bot"].endswith(trig) and t["retry"] == flag)
            if not v:
                continue
            lines.append(f"| {trig} {'retry' if flag else 'fresh'} | {len(v)} | {sum(v):+.0f} | {st.mean(v):+.0f} "
                         f"| {st.median(v):+.0f} | {st.pstdev(v):.0f} | {v[-1]:+.0f} | {sum(v[:-1]):+.0f} |")
    per_day = defaultdict(float)
    for t in trades:
        if t["retry"]:
            per_day[t["day"]] += t["pnl"]
    neg = sum(1 for v in per_day.values() if v < 0)
    lines += ["", f"Retry trades lost money on {neg} of {len(per_day)} days and made money on "
                  f"{len(per_day) - neg}.", ""]
    lines += ["", f"Cross-check on VWAP entries ({summary['vwap_checked']}): the close-cross test and the "
                  f"engine's own \"1/2 consecutive closes\" log line disagree on "
                  f"{summary['vwap_tests_disagree']} (the log line is hidden whenever the bot is in cooldown). "
                  f"The reconstructed failure state disagrees with the close-cross test on "
                  f"{summary['vwap_mem_disagree']}; RANGE entries are classified with that reconstruction, "
                  f"so RANGE counts are the weaker of the two.", "",
              "EMA50 bots are excluded: Ema50Cross5m has no failed-breakout memory, so none of its entries "
              "can be retries.", ""]
    open(f"{OUT}/summary.md", "w").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
