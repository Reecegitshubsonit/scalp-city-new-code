"""Aggregate audit of every live paper trade from both engines' event logs.

Read-only. Makes no broker calls and does not touch scalpcity/.

Engines:
  main  -> /home/ronaldsecret/scalp-city/logs/*-live.jsonl          (port 8010)
  ema5  -> /home/ronaldsecret/scalp-city-ema5/logs-ema5/*-live.jsonl (port 8011)

Outputs (reports/paper-audit-<stamp>/):
  trades.csv   one row per closed trade, with excursion, spread and timing fields
  daily.csv    one row per engine/day
  summary.md   slices: engine, bot, ticker, direction, exit reason, entry hour,
               day of week, DTE, ATR regime, trade ordinal, opening-range width
  summary.json the same numbers as data
"""
import csv
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime

ENGINES = [
    ("main", "/home/ronaldsecret/scalp-city/logs"),
    ("ema5", "/home/ronaldsecret/scalp-city-ema5/logs-ema5"),
]
OUT_ROOT = "/home/ronaldsecret/scalp-city/reports"
BA = re.compile(r"bid/ask ([\d.]+)/([\d.]+)")
CONTRACT = re.compile(r"^([A-Z]+)(\d{6})([CP])(\d{8})$")


def parse_contract(sym):
    m = CONTRACT.match(sym or "")
    if not m:
        return None, None, None
    tk, yymmdd, cp, strike8 = m.groups()
    exp = datetime.strptime(yymmdd, "%y%m%d").date()
    return exp, cp, int(strike8) / 1000.0


def extract_day(engine, path, day):
    """Return (trades, skips) for one day's log."""
    cur, trades = {}, []
    skips = defaultdict(int)
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        b = d.get("bot")
        k = d.get("kind")
        r = d.get("reason_code") or ""
        if b is None:
            continue
        c = cur.get(b)
        inp = d.get("inputs") or {}
        if k == "state_change" and r == "SIGNAL":
            cur[b] = c = dict(
                engine=engine, day=day, bot=b, ticker=d.get("ticker"),
                sig_t=d.get("time"), sig_px=inp.get("price"),
                exit_retries=0, mfe=0.0, mae=0.0, on=False, bars_held=0,
            )
        elif k == "state_change" and r and r not in ("SIGNAL", "EXIT_RETRY") and not r.startswith("EXIT_") and c is None:
            skips[r] += 1
        elif k == "order_sent" and r == "BUY_OPEN" and c is not None:
            m = BA.search(d.get("reason_text") or "")
            sym = d.get("contract")
            exp, cp, strike = parse_contract(sym)
            if cp is None:
                cur.pop(b, None)
                continue
            sgn = 1 if cp == "C" else -1
            c.update(
                contract=sym, dir="CALL" if sgn == 1 else "PUT", sgn=sgn,
                strike=strike, exp=exp.isoformat() if exp else None,
                dte=(exp - datetime.fromisoformat(d["time"]).date()).days if exp else None,
                p0=inp.get("price"), atr=inp.get("atr"),
                vwap=inp.get("vwap"), ema9=inp.get("ema9"), ema21=inp.get("ema21"), ema50=inp.get("ema50"),
                in_bid=float(m.group(1)) if m else None,
                in_ask=float(m.group(2)) if m else None,
                qty=d.get("qty"), ord_t=d.get("time"),
            )
        elif k == "state_change" and r == "ORDER_FAILED" and c is not None:
            skips["ORDER_FAILED"] += 1
            cur.pop(b, None)
        elif k == "fill" and r == "ENTRY_FILL" and c is not None:
            c.update(in_t=d.get("time"), in_px=d.get("fill_price"), in_src=d.get("fill_source"), on=True)
        elif k == "tick" and c is not None and c.get("on"):
            px, atr = inp.get("price"), c.get("atr")
            if px is not None and atr:
                mv = (px - c["p0"]) * c["sgn"] / atr
                c["mfe"] = max(c["mfe"], mv)
                c["mae"] = min(c["mae"], mv)
            c["bars_held"] += 1
        elif k == "state_change" and r.startswith("EXIT_") and c is not None and c.get("on"):
            if r == "EXIT_RETRY":
                c["exit_retries"] += 1
            else:
                c["why"] = r[len("EXIT_"):]
        elif k == "order_sent" and r == "SELL_CLOSE" and c is not None and c.get("on"):
            m = BA.search(d.get("reason_text") or "")
            if m:
                c.update(out_bid=float(m.group(1)), out_ask=float(m.group(2)))
            c["p1"] = inp.get("price")
        elif k == "fill" and r == "EXIT_FILL" and c is not None and c.get("on"):
            c.update(out_t=d.get("time"), out_px=d.get("fill_price"), out_src=d.get("fill_source"))
        elif k == "trade_closed" and c is not None and c.get("on"):
            c.update(pnl=d.get("pnl"), pnl_day=d.get("pnl_day"))
            trades.append(c)
            cur.pop(b, None)
    return trades, skips


FIELDS = [
    "engine", "day", "dow", "bot", "ticker", "dir", "contract", "strike", "exp", "dte",
    "sig_t", "in_t", "out_t", "entry_hm", "entry_hour", "hold_min", "bars_held",
    "qty", "p0", "p1", "atr", "atr_pct", "in_bid", "in_ask", "in_px", "out_bid", "out_ask", "out_px",
    "entry_spread_pct", "mfe", "mae", "why", "exit_retries", "pnl", "pnl_per_contract",
    "moneyness", "ord_in_day", "und_move_atr",
]


def enrich(trades):
    trades.sort(key=lambda c: (c["engine"], c["day"], c.get("in_t") or ""))
    nth = defaultdict(int)
    rows = []
    for c in trades:
        key = (c["engine"], c["day"])
        nth[key] += 1
        in_t = c.get("in_t")
        out_t = c.get("out_t")
        hold = None
        if in_t and out_t:
            hold = (datetime.fromisoformat(out_t) - datetime.fromisoformat(in_t)).total_seconds() / 60.0
        spread = None
        if c.get("in_bid") and c.get("in_ask"):
            mid = (c["in_bid"] + c["in_ask"]) / 2
            if mid:
                spread = (c["in_ask"] - c["in_bid"]) / mid * 100
        p0, p1 = c.get("p0"), c.get("p1")
        atr = c.get("atr")
        und = (p1 - p0) * c["sgn"] / atr if (p0 and p1 and atr) else None
        mny = None
        if c.get("strike") and p0:
            mny = (c["strike"] - p0) * c["sgn"] / p0 * 100  # positive = OTM
        row = dict(
            engine=c["engine"], day=c["day"],
            dow=datetime.fromisoformat(c["day"]).strftime("%a"),
            bot=c["bot"], ticker=c["ticker"], dir=c.get("dir"), contract=c.get("contract"),
            strike=c.get("strike"), exp=c.get("exp"), dte=c.get("dte"),
            sig_t=c.get("sig_t"), in_t=in_t, out_t=out_t,
            entry_hm=(in_t or "")[11:16], entry_hour=(in_t or "")[11:13],
            hold_min=round(hold, 1) if hold is not None else None,
            bars_held=c.get("bars_held"), qty=c.get("qty"),
            p0=p0, p1=p1, atr=atr,
            atr_pct=round(atr / p0 * 100, 4) if (atr and p0) else None,
            in_bid=c.get("in_bid"), in_ask=c.get("in_ask"), in_px=c.get("in_px"),
            out_bid=c.get("out_bid"), out_ask=c.get("out_ask"), out_px=c.get("out_px"),
            entry_spread_pct=round(spread, 2) if spread is not None else None,
            mfe=round(c.get("mfe", 0.0), 3), mae=round(c.get("mae", 0.0), 3),
            why=c.get("why"), exit_retries=c.get("exit_retries"),
            pnl=c.get("pnl"),
            pnl_per_contract=round(c["pnl"] / c["qty"], 2) if (c.get("pnl") is not None and c.get("qty")) else None,
            moneyness=round(mny, 3) if mny is not None else None,
            ord_in_day=nth[key],
            und_move_atr=round(und, 3) if und is not None else None,
        )
        rows.append(row)
    return rows


def stats(rows):
    pnls = [r["pnl"] for r in rows if r.get("pnl") is not None]
    n = len(pnls)
    if not n:
        return dict(n=0)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    sd = statistics.stdev(pnls) if n > 1 else 0.0
    return dict(
        n=n, net=round(sum(pnls), 2), per_trade=round(sum(pnls) / n, 2),
        win_pct=round(len(wins) / n * 100, 1),
        avg_win=round(sum(wins) / len(wins), 2) if wins else 0.0,
        avg_loss=round(sum(losses) / len(losses), 2) if losses else 0.0,
        median=round(statistics.median(pnls), 2),
        sd=round(sd, 2),
        t=round((sum(pnls) / n) / (sd / n ** 0.5), 2) if sd and n > 1 else None,
        best=round(max(pnls), 2), worst=round(min(pnls), 2),
    )


def slice_table(rows, keyfn, name, min_n=1):
    g = defaultdict(list)
    for r in rows:
        g[keyfn(r)].append(r)
    out = []
    for k, v in g.items():
        s = stats(v)
        if s["n"] >= min_n:
            s["key"] = "" if k is None else str(k)
            out.append(s)
    out.sort(key=lambda s: s["key"])
    return dict(name=name, rows=out)


def md_table(tab):
    cols = ["key", "n", "net", "per_trade", "t", "win_pct", "avg_win", "avg_loss", "median", "worst"]
    head = "| " + " | ".join(cols) + " |\n|" + "|".join(["---"] * len(cols)) + "|\n"
    body = ""
    for s in tab["rows"]:
        body += "| " + " | ".join("" if s.get(c) is None else str(s.get(c)) for c in cols) + " |\n"
    return f"\n### {tab['name']}\n\n" + head + body


def main():
    stamp = sys.argv[1] if len(sys.argv) > 1 else datetime.now().date().isoformat()
    outdir = os.path.join(OUT_ROOT, f"paper-audit-{stamp}")
    os.makedirs(outdir, exist_ok=True)

    all_trades, all_skips, days_seen = [], defaultdict(int), []
    for engine, logdir in ENGINES:
        if not os.path.isdir(logdir):
            print(f"missing {logdir}", file=sys.stderr)
            continue
        for fn in sorted(os.listdir(logdir)):
            if not fn.endswith("-live.jsonl"):
                continue
            day = fn[:10]
            t, sk = extract_day(engine, os.path.join(logdir, fn), day)
            all_trades += t
            days_seen.append((engine, day, len(t)))
            for k, v in sk.items():
                all_skips[(engine, k)] += v

    rows = enrich(all_trades)
    with open(os.path.join(outdir, "trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    # daily
    dg = defaultdict(list)
    for r in rows:
        dg[(r["engine"], r["day"])].append(r)
    daily = []
    for (engine, day), v in sorted(dg.items()):
        s = stats(v)
        s.update(engine=engine, day=day, dow=v[0]["dow"])
        daily.append(s)
    with open(os.path.join(outdir, "daily.csv"), "w", newline="") as f:
        cols = ["engine", "day", "dow", "n", "net", "per_trade", "win_pct", "best", "worst"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for s in daily:
            w.writerow(s)

    def atr_bucket(r):
        a = r.get("atr_pct")
        if a is None:
            return "?"
        for hi in (0.04, 0.06, 0.08, 0.10, 0.14):
            if a < hi:
                return f"<{hi}"
        return ">=0.14"

    def mfe_bucket(r):
        m = r.get("mfe")
        if m is None:
            return "?"
        for hi in (0.25, 0.5, 1.0, 1.5, 2.0):
            if m < hi:
                return f"<{hi}"
        return ">=2.0"

    def spread_bucket(r):
        s = r.get("entry_spread_pct")
        if s is None:
            return "?"
        for hi in (2, 4, 6, 10, 15):
            if s < hi:
                return f"<{hi}%"
        return ">=15%"

    tabs = [
        slice_table(rows, lambda r: r["engine"], "By engine"),
        slice_table(rows, lambda r: f"{r['engine']}/{r['bot']}", "By engine and bot"),
        slice_table(rows, lambda r: r["ticker"], "By ticker"),
        slice_table(rows, lambda r: r["dir"], "By direction"),
        slice_table(rows, lambda r: r["why"], "By exit reason"),
        slice_table(rows, lambda r: r["entry_hour"], "By entry hour (ET)"),
        slice_table(rows, lambda r: r["entry_hm"][:4] + "0", "By entry 10-minute bucket (ET)"),
        slice_table(rows, lambda r: r["dow"], "By day of week"),
        slice_table(rows, lambda r: r["dte"], "By DTE"),
        slice_table(rows, lambda r: atr_bucket(r), "By entry ATR % of price"),
        slice_table(rows, lambda r: spread_bucket(r), "By entry option spread % of mid"),
        slice_table(rows, lambda r: min(r["ord_in_day"], 6), "By trade number in day (6 = 6th or later)"),
        slice_table(rows, lambda r: mfe_bucket(r), "By max favourable excursion (ATR)"),
        slice_table(rows, lambda r: f"{r['bot']}/{r['dir']}", "By bot and direction"),
    ]

    summary = dict(
        generated=datetime.now().isoformat(timespec="seconds"),
        engines={e: d for e, d in ENGINES},
        days={e: sorted({d for en, d, _ in days_seen if en == e}) for e, _ in ENGINES},
        overall=stats(rows),
        tables=tabs,
        skips={f"{e}/{k}": v for (e, k), v in sorted(all_skips.items())},
        daily=daily,
    )
    with open(os.path.join(outdir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    with open(os.path.join(outdir, "summary.md"), "w") as f:
        f.write(f"# Live paper trade audit, generated {summary['generated']}\n\n")
        f.write(f"Source: `{ENGINES[0][1]}` (main engine, port 8010) and `{ENGINES[1][1]}` (ema5 engine, port 8011).\n\n")
        for e, _ in ENGINES:
            ds = summary["days"][e]
            if ds:
                f.write(f"- {e}: {len(ds)} days, {ds[0]} to {ds[-1]}\n")
        o = summary["overall"]
        f.write(f"\n## Overall\n\n{o['n']} closed trades, net {o['net']}, {o['per_trade']} per trade, "
                f"t = {o['t']}, win {o['win_pct']}%, avg win {o['avg_win']}, avg loss {o['avg_loss']}, "
                f"worst {o['worst']}.\n")
        f.write("\n## Blocked entries and skips\n\n")
        for k, v in summary["skips"].items():
            f.write(f"- {k}: {v}\n")
        for t in tabs:
            f.write(md_table(t))
    print(outdir)
    print(json.dumps(summary["overall"], indent=1))


if __name__ == "__main__":
    main()
