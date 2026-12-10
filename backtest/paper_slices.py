"""Second pass over reports/paper-audit-<stamp>/trades.csv.

Splits the pooled audit by rule era, compares the two live engines head to head on the
days they both ran, and tests entry-time-only predictors (nothing derived from the
outcome). Read-only.

Usage: .venv/bin/python backtest/paper_slices.py [stamp]
Writes slices.md and slices.json beside trades.csv.
"""
import csv
import json
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime

STAMP = sys.argv[1] if len(sys.argv) > 1 else datetime.now().date().isoformat()
DIR = f"/home/ronaldsecret/scalp-city/reports/paper-audit-{STAMP}"

# Rule eras from git history of ~/scalp-city (first day each rule set was live).
ERAS = [
    ("A 10-09..10-27 pre-5m-EMA50", "2026-10-09", "2026-10-27"),
    ("B 10-28..11-05 5m EMA50", "2026-10-28", "2026-11-05"),
    ("C 11-06..11-10 trend filter, 11:00 cutoff, loss cap", "2026-11-06", "2026-11-10"),
    ("D 11-11..now V2 trail (main only)", "2026-11-11", "2099-01-01"),
]


def era(day):
    for name, lo, hi in ERAS:
        if lo <= day <= hi:
            return name
    return "?"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def stats(rows):
    pnls = [r["pnl"] for r in rows if r["pnl"] is not None]
    n = len(pnls)
    if not n:
        return dict(n=0)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    sd = statistics.stdev(pnls) if n > 1 else 0.0
    aw = sum(wins) / len(wins) if wins else 0.0
    al = sum(losses) / len(losses) if losses else 0.0
    be = round(-al / (aw - al) * 100, 1) if (aw - al) else None
    return dict(n=n, net=round(sum(pnls)), per_trade=round(sum(pnls) / n, 1),
                t=round((sum(pnls) / n) / (sd / n ** 0.5), 2) if sd and n > 1 else None,
                win_pct=round(len(wins) / n * 100, 1), avg_win=round(aw), avg_loss=round(al),
                breakeven_win_pct=be, worst=round(min(pnls)))


COLS = ["key", "n", "net", "per_trade", "t", "win_pct", "breakeven_win_pct", "avg_win", "avg_loss", "worst"]


def table(rows, keyfn, name, min_n=8):
    g = defaultdict(list)
    for r in rows:
        g[keyfn(r)].append(r)
    out = []
    for k, v in sorted(g.items(), key=lambda kv: str(kv[0])):
        s = stats(v)
        if s["n"] >= min_n:
            s["key"] = str(k)
            out.append(s)
    return dict(name=name, rows=out)


def md(tab):
    s = f"\n### {tab['name']}\n\n| " + " | ".join(COLS) + " |\n|" + "|".join(["---"] * len(COLS)) + "|\n"
    for r in tab["rows"]:
        s += "| " + " | ".join("" if r.get(c) is None else str(r.get(c)) for c in COLS) + " |\n"
    return s


def main():
    rows = []
    with open(os.path.join(DIR, "trades.csv")) as fh:
        for r in csv.DictReader(fh):
            r["pnl"] = f(r["pnl"])
            for k in ("atr", "atr_pct", "p0", "vwap_dist", "moneyness", "mfe", "mae",
                      "entry_spread_pct", "hold_min", "qty", "und_move_atr"):
                if k in r:
                    r[k] = f(r.get(k))
            r["dte_i"] = int(r["dte"]) if r["dte"] else None
            r["era"] = era(r["day"])
            rows.append(r)

    tabs = [table(rows, lambda r: r["era"], "By rule era (both engines pooled)", 1)]

    # Era D only: the rules actually live now on the main engine.
    d = [r for r in rows if r["era"].startswith("D")]
    dm = [r for r in d if r["engine"] == "main"]
    de = [r for r in d if r["engine"] == "ema5"]
    tabs += [
        table(d, lambda r: r["engine"], "Era D by engine (main = V2 trail, ema5 = V1 2-ATR target)", 1),
        table(dm, lambda r: r["bot"], "Era D main (V2) by bot", 1),
        table(dm, lambda r: r["dir"], "Era D main (V2) by direction", 1),
        table(dm, lambda r: r["why"], "Era D main (V2) by exit reason", 1),
        table(dm, lambda r: r["entry_hm"][:2], "Era D main (V2) by entry hour", 1),
        table(de, lambda r: r["why"], "Era D ema5 (V1) by exit reason", 1),
    ]

    # Head to head on days both engines traded, whole shared window.
    md_days = {r["day"] for r in rows if r["engine"] == "main"}
    ed_days = {r["day"] for r in rows if r["engine"] == "ema5"}
    shared = sorted(md_days & ed_days)
    sh = [r for r in rows if r["day"] in shared]
    tabs.append(table(sh, lambda r: r["engine"], f"Shared days only ({len(shared)} days both engines traded)", 1))
    sh_d = [r for r in sh if r["era"].startswith("D")]
    tabs.append(table(sh_d, lambda r: r["engine"],
                      f"Shared days in era D ({len({r['day'] for r in sh_d})} days): V2 trail vs V1 target", 1))

    # Entry-time-only predictors, era D main engine (what is live now).
    def trend_ok(r):
        e9, e21 = f(r.get("ema9")), f(r.get("ema21"))
        if e9 is None or e21 is None:
            return "?"
        want = "CALL" if e9 > e21 else "PUT"
        return "aligned" if want == r["dir"] else "against"

    def bucket(v, edges, fmt="{}"):
        if v is None:
            return "?"
        for e in edges:
            if v < e:
                return "<" + fmt.format(e)
        return ">=" + fmt.format(edges[-1])

    live = dm if len(dm) >= 40 else d
    nm = "era D main" if live is dm else "era D both"
    tabs += [
        table(live, lambda r: bucket(r["atr_pct"], [0.05, 0.08, 0.11]), f"{nm}: entry ATR % of price", 1),
        table(live, lambda r: bucket(r["entry_spread_pct"], [1, 1.5, 2.5]), f"{nm}: entry spread % of mid", 1),
        table(live, lambda r: bucket(r["moneyness"], [-0.3, 0.0, 0.3]), f"{nm}: strike distance % (+ = OTM)", 1),
        table(live, lambda r: r["ord_in_day"] if int(r["ord_in_day"]) <= 3 else "4+", f"{nm}: trade number in day", 1),
        table(live, lambda r: r["dow"], f"{nm}: day of week", 1),
        table(live, lambda r: str(r["dte"]), f"{nm}: DTE", 1),
    ]

    # Follow-through: share of trades whose underlying never moved 0.25 ATR in favour.
    ft = {}
    for scope, rs in (("all", rows), ("era D main", dm), ("era D ema5", de)):
        n = len(rs)
        nofollow = [r for r in rs if r["mfe"] is not None and r["mfe"] < 0.25]
        ft[scope] = dict(n=n, no_follow=len(nofollow),
                         no_follow_pct=round(len(nofollow) / n * 100, 1) if n else None,
                         no_follow_net=round(sum(r["pnl"] for r in nofollow if r["pnl"] is not None)))

    out = dict(generated=datetime.now().isoformat(timespec="seconds"),
               eras=[e[0] for e in ERAS], shared_days=shared, follow_through=ft, tables=tabs)
    with open(os.path.join(DIR, "slices.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    with open(os.path.join(DIR, "slices.md"), "w") as fh:
        fh.write(f"# Paper trades by rule era and engine, generated {out['generated']}\n\n")
        fh.write("Eras come from the dates rules went live in `~/scalp-city` git history. "
                 "`main` = port 8010 (V2: 1 ATR stop, 1.5 ATR trail, no target). "
                 "`ema5` = port 8011 (pre-V2: 1 ATR stop, 2 ATR fixed target).\n\n")
        fh.write("## Follow-through (underlying never moved 0.25 ATR in favour)\n\n")
        for k, v in ft.items():
            fh.write(f"- {k}: {v['no_follow']} of {v['n']} trades ({v['no_follow_pct']}%), net {v['no_follow_net']}\n")
        for t in tabs:
            fh.write(md(t))
    print(os.path.join(DIR, "slices.md"))


if __name__ == "__main__":
    main()
