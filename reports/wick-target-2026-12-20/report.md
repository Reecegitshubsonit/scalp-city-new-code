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

---

## Added 2026-12-20: per-bot results, and the reversal case Reece described

Paired against live on the same 335 trades (same signals, only the exit differs).

| bot | trades | live $/trade | wick $/trade | diff | better | worse | t |
|---|---:|---:|---:|---:|---:|---:|---:|
| QQQ-RANGE | 44 | +50 | +148 | **+98** | 15 | 8 | 0.96 |
| QQQ-VWAP | 50 | +29 | +87 | +58 | 14 | 8 | 0.59 |
| SPY-EMA50 | 11 | 0 | +51 | +51 | 6 | 1 | 2.35 |
| SPY-VWAP | 54 | +25 | +69 | +44 | 16 | 10 | 0.80 |
| IWM-EMA50 | 10 | -102 | -59 | +43 | 2 | 0 | 1.37 |
| SPY-RANGE | 57 | -17 | +14 | +31 | 18 | 11 | 0.55 |
| QQQ-EMA50 | 13 | -21 | -19 | +2 | 3 | 3 | 0.06 |
| IWM-VWAP | 49 | +72 | +35 | -37 | 10 | 13 | -1.48 |
| **IWM-RANGE** | 47 | +71 | +8 | **-63** | 8 | 13 | **-2.40** |
| ALL | 335 | +29 | +51 | +23 | 92 | 67 | 0.92 |

Seven of nine bots improve. The only cell whose t clears 2 in either direction is **IWM-RANGE, and it is
negative**. With nine bots tested, one |t| of 2.4 is about what chance produces, so this is a flag for a
per-ticker look, not a finding.

### The case Reece described, counted

Trades where the wick rule took profit and live did not:

| | n | total | avg |
|---|---:|---:|---:|
| what live actually made on them | 14 | **-9,784** | -699 |
| what the wick rule makes on them | 14 | +8,080 | +577 |
| gain | | **+17,864** | |

**All 14 of those trades ended as losers under the live rule.** The pattern is exactly as described: price
touched take-profit, the candle closed back under it, the trade reversed and stopped out.

But the mirror case exists and is slightly bigger:

| | n | total | avg |
|---|---:|---:|---:|
| what live actually made on them | 21 | **+16,480** | +785 |
| what the wick rule makes on them | 21 | -2,240 | -107 |
| cost | | **-18,720** | |

Those are trades where the wick dipped through the STOP, no candle closed past it, and the position recovered
into a winner averaging +785. An intrabar stop kills all 21.

+17,864 against -18,720: the two cases very nearly cancel. The net edge of `wick_both` comes from the other
300 trades, where both rules exit the same way at different prices, not from either headline group.

This is why the pattern feels one-sided from the chart. A wick through take-profit that then reverses is
memorable, because the trade ends red and the near-miss is visible. A wick through the stop that then recovers
produces an ordinary green trade and is never noticed.

### Can this be run live? Not as tested.

1. The engine only ever sees finished 1-minute bars. `LiveFeed.poll` skips any bar whose end is less than
   `lag` (2 s) old, so nothing mid-candle reaches `Bot._manage`. As written, the live engine cannot react to a
   wick at all. It would have to poll far faster or move to a streaming feed.
2. Even then it would be reading a forming bar's high from Webull's 1-minute endpoint, which is not the same as
   a trade-by-trade touch.
3. The way this is normally done in the real world is a **resting limit sell left with the broker**, which fills
   without the engine watching. But the target here is a level on the UNDERLYING (`QQQ = 654.5847`) and an
   options broker can only hold a resting order on the OPTION's premium. "Sell when QQQ touches 654.58" is not
   an order that exists.
4. So the implementable cousin is a premium target computed at entry from the 2 ATR distance and the quoted
   delta, rested as a limit order. That is a **different rule** from the one tested here, and it drifts as delta
   and theta move. It has not been tested. The nearest existing run, `reports/premium-exit-2026-12-20`, tests
   +100% / -50% premium levels, which are far wider than 2 ATR, and those are heavily negative
   (-289.8 per trade, t -2.30); it is not a proxy for this.

**Conclusion unchanged: do not take this live.** The honest next step is to test the restable version — a
delta-converted premium target at the 2 ATR distance — because that is the only form of this idea the engine and
the broker can actually execute.
