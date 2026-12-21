# Intrabar ("wick") take-profit on the new-code engine: better than live, but not proven

Run 2026-12-20. Pre-registered in `PREREGISTRATION.md` in this folder; read it first. Script
`backtest/wick_target_sweep.py`. Raw output: `trades.csv`, `daily.csv`, `summary.json`, `params.json`,
per-variant event logs under `logs/<variant>/`.

Engine: `~/scalp-city-ema5`, port 8011, view 5175 — 1 ATR stop, 2 ATR FIXED target on the underlying, no trail,
`--daily-loss 1000000`. 33 recorded days with snapshots, real recorded bid/ask. Nothing in `scalpcity/` changed;
both live engines untouched.

## Result

| variant | trades | net | per trade | t | paired diff | t paired | days +/− | day t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **baseline** (close/close, as live) | 337 | +10,593 | **+31.4** | +0.79 | — | — | — | — |
| wick_tgt (target intrabar only) | 340 | +19,630 | +57.7 | +1.56 | +24.8 | 1.29 | 13 / 19 | 1.35 |
| **wick_both** (target AND stop intrabar) | 359 | +22,002 | **+61.3** | +1.87 | +22.5 | **0.92** | 20 / 13 | 1.33 |
| wick_tgt_levelfill | 335 | +48,868 | +145.9 | +4.08 | +120.9 | 5.47 | 28 / 5 | 4.92 |
| wick_tgt_levelfill_cap | 340 | +24,437 | +71.9 | +1.93 | +39.0 | 2.00 | 16 / 17 | 1.99 |
| wick_both_levelfill | 355 | +40,310 | +113.5 | +3.46 | +81.6 | 3.03 | 26 / 7 | 3.44 |
| wick_both_levelfill_cap | 359 | +24,999 | +69.6 | +2.11 | +30.9 | 1.24 | 22 / 11 | 1.64 |

Baseline reproduces live: +31.4 per trade here against +31.2 per trade in the 5175 event logs (302 trades,
+9,432). The replay is tracking the real engine.

## The pre-registered prediction was wrong

The pre-registration predicted `wick_both` would be **worse** than baseline. It is better: +61.3 against +31.4,
nearly double. The prediction's two grounds both failed:

1. The V2 `intrabar_stop` result does not carry over. On V2 the intrabar stop made things worse because that
   engine trails — an earlier stop cuts the trail's run. Here the stop is a fixed 1 ATR, and firing it at the
   level instead of after the close genuinely reduces the overshoot: stops fire more often (216 vs 197) but
   average loss improves from **-493 to -382**, and total stop damage falls from -96,040 to -74,959.
2. **My own earlier count from the live logs was the wrong method.** It said intrabar "rescues $5,424 and
   surrenders $11,360", comparing the realised P&L of affected trades without simulating what the alternative
   exits would have earned. The replay supersedes it. The count was not a backtest and should not have been
   used to forecast one.

## But it does not clear the pre-registered bar

The bar set in advance was: beat baseline by more than its own standard error, with the sign holding across
blocks. `wick_both` fails it.

- Paired t is **0.92**. Day-level t is **1.33**. Neither is significance.
- Per trade by thirds of the sample: first **-8.9 worse** than baseline, middle +47.6 better, last +49.7 better.
  The sign does not hold in the first third.
- Baseline itself is unstable across the sample (+4.9 per trade in the first half, +60.5 in the second), so the
  comparison rests on a sample that is dominated by its own back end.
- 92 trades better, 67 worse, 176 unchanged. A real majority, not a wide one.

Read it as: intrabar detection is **promising and not established**. It is not the free money the single-trade
look on 2026-12-09 suggested, and it is not the loser the pre-registration predicted.

## The level-fill variants are not evidence

`*_levelfill` prices the exit back at the level with the recorder's quoted delta. Those cells post the biggest
numbers in the table and must be discounted:

- In `wick_tgt_levelfill`, **210 of 335 corrected fills (63%) land above the recorded ask**. A seller cannot beat
  the offer. The uncapped variants are an upper bound, not a fill.
- Clipping at the ask (`_cap`) cuts the edge roughly in half (+145.9 to +71.9, +113.5 to +69.6), and the clipped
  cells are within noise of plain `wick_both`.
- The underlying limit has not moved: option quotes in `data/webull-ema5/` are sampled at bar closes, so no quote
  exists at the instant a high prints. Nothing in this run fixes that.

## The 2026-12-09 QQQ-RANGE 10:44 trade

Under `wick_both` that trade exits on the 10:50 bar when the high prints 654.82 through the 654.5847 target,
instead of running to the 11:22 stop. It is one of the 92 improved trades. One trade is not the case for the rule;
the table above is.

## What this does and does not license

- It does **not** license a live change. t below 2, a negative first third, and no honest wick fill in the data.
- It does justify a bigger run: the 12-month option-priced replay rather than 33 days, pre-registered, with
  `wick_both` as the only cell that counts and the level-fill variants dropped entirely.
- If intrabar ever goes live, both sides move together. `wick_tgt` alone is 13 up days against 19 down days — its
  positive mean comes from a handful of trades (26 better, 49 worse), which is the shape of a rule that is fitting
  noise.
