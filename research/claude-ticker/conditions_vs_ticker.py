"""Does the ticker label add anything once measured conditions are in the model?

Target is net per contract, because contract size varies from 4 to 10 after the
November 6 sizing change and raw net would mostly measure size.

Models, all fitted by least squares:
  M0  intercept only
  M1  measured conditions: relative ATR at entry, premium, entry minute, side,
      and the ledger's volatility, volume, regime and session buckets
  M2  M1 plus ticker indicators
  M3  ticker indicators only

Comparison is out-of-sample, with folds split by trading day so trades from one
day never sit on both sides of the split. A permutation test asks whether the
ticker indicators beat shuffled labels.
"""
import json
import random
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TRADES = ROOT / "audit" / "baseline-results" / "trades.jsonl"
HALF_SPREAD = {"SPY": 0.005, "QQQ": 0.010, "IWM": 0.010}
TICKERS = ["IWM", "QQQ", "SPY"]
random.seed(29)
rng = np.random.default_rng(29)


def build(rows):
    y, base, tick, day = [], [], [], []
    for r in rows:
        inp = r["entry"].get("inputs") or {}
        price, atr = inp.get("price"), inp.get("atr")
        if not price or not atr or not r.get("qty") or r.get("premium") is None:
            continue
        feats = [
            1.0,
            100.0 * atr / price,                      # relative volatility at entry
            r["premium"] / r["qty"] / 100.0,          # premium per contract, hundreds
            (r["m"] - 570) / 60.0,                    # hours since 9:30 ET
            1.0 if r["side"] == "C" else 0.0,
            1.0 if r.get("vol") == "high" else 0.0,
            1.0 if r.get("volume") == "high" else 0.0,
            1.0 if r.get("regime") == "bull" else 0.0,
            1.0 if r.get("regime") == "bear" else 0.0,
            1.0 if r.get("session") == "open" else 0.0,
            1.0 if r.get("session") == "afternoon" else 0.0,
            HALF_SPREAD[r["tk"]] * 100.0,             # measured half-spread, cents
        ]
        y.append(r["net"] / r["qty"])
        base.append(feats)
        tick.append([1.0 if r["tk"] == t else 0.0 for t in TICKERS[1:]])
        day.append((r["p"], r["d"]))
    return np.array(y), np.array(base), np.array(tick), day


def fit_predict(xtr, ytr, xte):
    coef, *_ = np.linalg.lstsq(xtr, ytr, rcond=None)
    return xte @ coef


def cv_mse(x, y, day, folds=8):
    keys = sorted(set(day))
    random.shuffle(keys)
    assign = {k: i % folds for i, k in enumerate(keys)}
    fold = np.array([assign[d] for d in day])
    err = []
    for f in range(folds):
        te = fold == f
        tr = ~te
        if te.sum() == 0 or tr.sum() < x.shape[1] + 5:
            continue
        pred = fit_predict(x[tr], y[tr], x[te])
        err.append(((y[te] - pred) ** 2).sum())
    return sum(err) / len(y)


def main():
    rows = [json.loads(l) for l in open(TRADES)]
    y, base, tick, day = build(rows)
    print(f"usable trades {len(y)} of {len(rows)}, net per contract mean {y.mean():.2f}")

    models = {
        "M0 intercept only": base[:, :1],
        "M1 measured conditions": base,
        "M2 conditions plus ticker": np.hstack([base, tick]),
        "M3 ticker only": np.hstack([base[:, :1], tick]),
    }
    print("\nout-of-sample mean squared error, folds split by trading day")
    scores = {}
    for name, x in models.items():
        m = cv_mse(x, y, day)
        scores[name] = m
        print(f"  {name:28} {m:>12.1f}")
    best = min(scores, key=scores.get)
    print(f"  best: {best}")
    m0 = scores["M0 intercept only"]
    for name in models:
        if name != "M0 intercept only":
            print(f"  {name:28} skill against intercept: {100 * (1 - scores[name] / m0):+6.2f}%")

    print("\npermutation test: does the real ticker label beat a shuffled one?")
    real = cv_mse(models["M2 conditions plus ticker"], y, day)
    worse = 0
    trials = 200
    for _ in range(trials):
        perm = tick[rng.permutation(len(tick))]
        s = cv_mse(np.hstack([base, perm]), y, day)
        worse += s <= real
    print(f"  shuffled label did as well or better in {worse} of {trials} trials")

    print("\nin-sample coefficients of M2")
    names = [
        "intercept", "relative ATR", "premium per contract", "hours since open", "call side",
        "high volatility", "high volume", "bull regime", "bear regime", "open session",
        "afternoon session", "half-spread cents", "ticker QQQ", "ticker SPY",
    ]
    coef, *_ = np.linalg.lstsq(models["M2 conditions plus ticker"], y, rcond=None)
    for n, c in zip(names, coef):
        print(f"  {n:24}{c:>10.2f}")

    print("\nnet per contract by measured volatility bucket, all instances")
    for tk in TICKERS:
        for v in ("low", "high"):
            sel = [r["net"] / r["qty"] for r in rows if r["tk"] == tk and r.get("vol") == v and r.get("qty")]
            if sel:
                print(f"  {tk} {v:5} n={len(sel):>4} mean {np.mean(sel):>8.2f}")


if __name__ == "__main__":
    main()
