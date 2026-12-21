# Does a 0.5 ATR stop with a 1.5 ATR target help? (new-code engine, 35 paper days)

**Answer: it looks better, but the improvement is not statistically distinguishable from noise, and the baseline
itself is not distinguishable from noise either. Nothing here justifies changing the live settings.**

## What was run

- Engine: `~/scalp-city-ema5`, port 8011, view 5175 ("new code") — its own `scalpcity/` code, unmodified.
  Live settings: 1 ATR stop, 2 ATR fixed target, no trail, `--daily-loss 1000000` (cap never binds).
- Days: all 35 recorded paper days with snapshots, 2026-10-29 … 2026-12-18 (`data/webull-ema5/`).
- Bots: all nine (vwap / ema50 / range × QQQ / SPY / IWM), every day.
- Data: Webull only. Underlying 1-minute bars from the recorder's end-of-day files; fills priced from the real
  recorded bid/ask (buy at ask, sell at bid). A contract with no recorded quote is never filled from a candle
  close — it is counted as unpriced instead.
- Variants are nothing but a different frozen `Settings`; entries do not read the stop or the target, so the
  same signals fire in all four and only the exits differ.

Script: `backtest/stop_target_sweep.py`. Raw output: `params.json`, `trades.csv`, `daily.csv`, `summary.json`,
per-variant event logs in `logs/`.

### Fidelity check

Replayed baseline over the same 35 days: **+10,593 over 337 trades**. The engine's own live logs
(`logs-ema5/*-live.jsonl`) for those days: **+9,432 over 310 trades**. The replay reproduces live within ~12%.

## Results

| variant | stop / target ATR | trades | net | per trade | t | win % | avg win | avg loss | worst day | losing days |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (live) | 1.0 / 2.0 | 337 | +10,593 | +31.4 | +0.79 | 42.1 | +752 | −493 | −4,900 | 17 |
| **stop0.5_tgt1.5** | **0.5 / 1.5** | 394 | **+17,697** | +44.9 | +1.71 | 43.1 | +516 | −313 | −3,115 | 15 |
| stop0.5_tgt2.0 | 0.5 / 2.0 | 387 | +17,870 | +46.2 | +1.53 | 38.2 | +644 | −324 | −3,115 | 14 |
| stop1.0_tgt1.5 | 1.0 / 1.5 | 348 | +16,266 | +46.7 | +1.38 | 49.7 | +574 | −475 | −5,084 | 13 |

The two halves of the change were run separately on purpose: both help on their own by about as much as the
pair does, so there is no interaction worth reading into the combination.

### Paired comparison (same day, same bot, same entry minute)

| variant vs baseline | paired trades | mean diff / trade | net diff | paired t | better | worse | unchanged | trades only in variant |
|---|---|---|---|---|---|---|---|---|
| stop0.5_tgt1.5 | 333 | +15.8 | +5,277 | **+0.50** | 148 | 107 | 78 | 61 |
| stop0.5_tgt2.0 | 332 | +9.4 | +3,133 | +0.41 | 132 | 40 | 160 | 55 |
| stop1.0_tgt1.5 | 335 | +14.3 | +4,782 | +0.63 | 38 | 87 | 210 | 13 |

Clustering by day instead of by trade (35 days, which is the honest unit — trades inside a day are correlated):

| variant | mean day diff | sd | t | days better |
|---|---|---|---|---|
| stop0.5_tgt1.5 | +203 | 1,886 | +0.64 | 19 / 35 |
| stop0.5_tgt2.0 | +208 | 1,252 | +0.98 | 20 / 35 |
| stop1.0_tgt1.5 | +162 | 1,407 | +0.68 | 14 / 35 |

## Reading it

1. **The headline gain is real in the sample, and statistically empty.** +7,104 net on 35 days looks big, but
   paired t = 0.50 and day-clustered t = 0.64. With 19 of 35 days better than baseline, this is a coin flip with
   a few big days attached. At t ≈ 0.6 the sample would need roughly 10× the days to resolve the sign.
2. **Baseline is not significant either** (t = +0.79 on per-trade P&L). The comparison is between two
   indistinguishable-from-zero configurations, so "which is better" is not yet an answerable question on this data.
3. **Part of the gain is more trades, not better trades.** The tight stop exits sooner, which frees the cooldown
   and lets the bot re-enter: 61 trades exist in 0.5/1.5 that have no baseline counterpart. Of the +7,104 total,
   +5,277 comes from the 333 paired trades and the rest from those extra entries. Whether the engine should take
   more trades is a separate question from whether the exit is better placed.
4. **The mechanism is coherent.** The tight stop cuts the average loser from −493 to −313 and raises stop-outs
   from 197 to 244; the nearer target cuts the average winner from 752 to 516 and raises target hits from 140 to
   150. Net, losers shrink faster than winners do. That is the expected shape if the trades have no strong trend
   persistence past 1.5 ATR — the 1.0/1.5 row (win rate 49.7%, the best of the four) says the same thing.
5. **The risk profile does improve**, and more credibly than the P&L does: worst day −4,900 → −3,115, worst
   single trade and average loss both down by a third, losing days 17 → 15. If the goal is a smaller drawdown
   rather than more money, 0.5/1.5 is defensible on this sample even though its edge is not.
6. **Caveats.** Optional single-leg exits on `NO_QUOTE` differ between variants (146 vs 136 rejected quote
   lookups), and 25–33 contracts per variant had no recorded quote at some point. 35 days is one market regime:
   the first half of the sample is negative for 0.5/1.5 (−18.2 per trade) and the second half strongly positive
   (+117.0), which is where most of the advantage lives.

## Recommendation

Do not change the live stop and target on this evidence. If you want to pursue it, the cheapest decisive test is
to run 0.5/1.5 on a second paper account alongside the current one and compare the same signals live for a few
weeks — the replay cannot separate +203 a day from zero, but a parallel paper run accumulates the same comparison
with no modeling assumptions at all.
