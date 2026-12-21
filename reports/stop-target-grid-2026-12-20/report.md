# Stop/target grid around 0.75/1.75, new-code engine (5175)

Run 2026-12-20. Two tests: a 64-cell stop x target grid on the 35 recorded paper days, and a 25-cell
out-of-sample check of the same surface on the 12-month option-priced replay. Only exits were changed;
entries, sizing and contract selection are untouched in every cell.

## Method

- Paper-day grid: `backtest/stop_target_sweep.py` with the variant list replaced by stops
  0.5, 0.6, 0.7, 0.75, 0.8, 0.9, 1.0, 1.25 crossed with targets 1.25, 1.5, 1.75, 1.8, 1.85, 2.0, 2.25, 2.5,
  plus the live 1.0/2.0 as the baseline cell. 35 days, 2026-10-29 .. 2026-12-18, fills from the recorded
  Webull bid/ask in `data/webull-ema5/`, `daily_loss=1000000` as live.
- Out-of-sample: `backtest/replay_harness.py` in this repo, 2025-11-17 .. 2026-11-13, 248 days, SPY+QQQ+IWM,
  real Alpaca 1-minute option bars, buy at modeled ask + $0.01, sell at modeled bid − $0.01, caps disabled.
  Stops 0.5-0.9 crossed with targets 1.25-2.5, 3,000-3,500 closed trades per cell.
- Reminder from the last report: the baseline cell is a replay, not the live P&L. Live over these 35 days was
  +9,432 on 302 trades; the baseline replay is +10,593 on 337.

## Paper days: the grid

Net $ over the 35 days. The live cell is stop 1.0 / target 2.0 (+10,593).

| stop \ target | 1.25 | 1.5 | 1.75 | 1.8 | 1.85 | 2 | 2.25 | 2.5 |
|---|---|---|---|---|---|---|---|---|
| **0.5** | +13,382 | +17,697 | +19,682 | +19,035 | +18,519 | +17,870 | +11,121 | +6,155 |
| **0.6** | +21,615 | +25,162 | +25,454 | +23,914 | +23,738 | +24,948 | +18,484 | +12,598 |
| **0.7** | +22,764 | +25,349 | **+26,464** | +24,422 | +23,676 | +24,806 | +19,467 | +12,021 |
| **0.75** | +23,487 | +23,502 | +24,575 | +22,533 | +21,917 | +22,897 | +17,878 | +10,772 |
| **0.8** | +21,275 | +21,050 | +21,943 | +19,681 | +18,995 | +18,039 | +14,610 | +8,294 |
| **0.9** | +16,326 | +16,165 | +17,536 | +15,274 | +14,848 | +13,942 | +12,208 | +4,384 |
| **1** | +17,433 | +16,266 | +16,579 | +14,257 | +13,021 | +10,593 | +8,023 | +4,897 |
| **1.25** | +16,733 | +16,342 | +16,038 | +14,700 | +13,264 | +11,566 | +8,392 | +7,176 |

Top of the ranking, with the paired comparison against the live 1.0/2.0 cell on the same signals:

| Cell | Trades | Net $ | $/trade | t | Win rate | 1st half $/trade | 2nd half $/trade | Paired $/trade | Paired t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.7 / 1.75 | 364 | +26,464 | +73 | +2.29 | 44.2% | +10 | +143 | +39 | +1.48 |
| 0.6 / 1.75 | 372 | +25,454 | +68 | +2.23 | 42.2% | +12 | +133 | +39 | +1.42 |
| 0.7 / 1.5 | 368 | +25,349 | +69 | +2.34 | 47.8% | −11 | +158 | +35 | +1.24 |
| 0.6 / 1.5 | 376 | +25,162 | +67 | +2.36 | 45.7% | −9 | +154 | +36 | +1.24 |
| 0.7 / 2.0 | 359 | +24,806 | +69 | +2.02 | 41.5% | +30 | +112 | +22 | +1.31 |
| 0.75 / 1.75 | 361 | +24,575 | +68 | +2.09 | 44.6% | +8 | +136 | +32 | +1.26 |
| **0.7 / 1.8** | 363 | +24,422 | +67 | +2.06 | 43.3% | +24 | +116 | +28 | +1.25 |
| **0.7 / 1.85** | 361 | +23,676 | +66 | +2.00 | 42.9% | +26 | +111 | +24 | +1.06 |

Your guess lands inside the best region. 0.7/1.8 is 7th of 64 and 0.7/1.85 is 11th; the top cell is 0.7/1.75.
But the whole top band is flat: cells 1 through 14 span +23,487 to +26,464, which is $8 per trade across 14
different settings on ~360 trades. The surface says the stop matters and the target barely does: every cell
with a stop of 0.6-0.75 beats every cell with a stop of 0.9+, while targets from 1.25 to 2.0 are within noise
of each other and only 2.25 and 2.5 are clearly worse. Picking 1.8 over 1.75 or 1.5 is not supported by this
data; picking a stop under 0.8 is, at least on these days.

Three warnings on the paper-day grid, same as before and now sharper:

1. **No paired t reaches significance.** The best is +1.48. The t column that looks strong (+2.0 to +2.4) is the
   cell against zero, not against the live setting.
2. **It is a 64-cell search.** With 64 draws from a noisy distribution, the maximum is inflated by construction.
   The top cell's margin over the 14th cell is smaller than one trade's typical P&L.
3. **The money is in the second half of the window** in every top cell, and several of them lose money in the
   first half (0.7/1.5 at −11/trade, 0.6/1.5 at −9/trade).

## Out of sample: the same surface on 12 months

| stop \ target | 1.25 | 1.5 | 1.75 | 2 | 2.5 |
|---|---|---|---|---|---|
| **0.5** | −104,598 | −105,074 | −99,725 | −89,251 | **−87,994** |
| **0.6** | −114,911 | −115,371 | −112,790 | −104,830 | −102,456 |
| **0.7** | −122,874 | −122,639 | −121,538 | −111,270 | −110,443 |
| **0.8** | −126,642 | −128,135 | −131,848 | −123,126 | −118,664 |
| **0.9** | −123,482 | −123,392 | −128,374 | −115,284 | −105,239 |

The live 1.0/2.0 settings over the same 248 days: −109,307 on 3,000 trades, t −3.75, profit factor 0.851.
Per-trade detail for the cells the paper grid liked:

| Cell | Trades | Net $ | $/trade | t | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|
| live 1.0 / 2.0 | 3000 | −109,307 | −36 | −3.75 | 36.9% | 0.851 |
| 0.7 / 1.75 | 3326 | −121,538 | −37 | −4.71 | 34.0% | 0.822 |
| 0.7 / 1.8 | 3325 | −122,313 | −37 | −4.69 | 33.5% | 0.822 |
| 0.6 / 1.5 | 3438 | −115,371 | −34 | −4.89 | 35.1% | 0.818 |
| 0.75 / 1.25 | 3337 | −124,947 | −37 | −5.39 | 41.5% | 0.802 |

Every cell loses, between −88k and −132k, with t from −3.75 to −5.4. Nothing is near break-even.

**The two surfaces disagree, and not only in level.** Spearman rank correlation between paper-day net and
12-month net over the 25 shared cells is **−0.28**: the cells the paper days ranked best rank slightly *worse*
over 12 months. The paper grid says tighten the stop to 0.6-0.75 and the target barely matters; the 12-month
grid says the widest target tested (2.5) is least bad and a 0.5 stop is least bad, with the paper grid's
favourite 0.7-0.8 band the worst row on the board.

## What I take from this

The honest reading is that the 0.7/1.8 sweet spot is a 35-day artifact. Two independent reasons:
the paired comparison inside the paper days never reaches significance, and the ranking does not survive
contact with a 248-day sample that is ten times larger. If the stop and target really had a sweet spot near
0.7/1.8, it would at least point the same direction in both tests. It points the other way.

What the two tests agree on: this engine's entries lose money once real option prices and a full year are used,
and no stop/target pair in the tested range repairs that. The exit grid has been swept twice now (V2's trail
baseline, and this engine's fixed target) and every cell is negative out of sample.

A caveat that cuts the other way, and the reason not to treat the 12-month run as final: it prices from Alpaca
1-minute option trade bars with a modeled half-spread, while the paper days price from the real Webull bid/ask
the recorder saved. If Alpaca's modeled fills are systematically worse than Webull's real ones, every 12-month
number is too low by that amount. Measuring that gap on the days both sources cover is a test in its own right,
and it is the one I would run before trusting either surface further.

## Entries

This run changed exits only. The entries are identical in all 64 cells, which is why trades pair 1:1 by
day/bot/entry time. Entry variants (confirmation candle, breakout buffer, volume gate, trend filter) are a
separate sweep against the same two windows, and the prior entry tests in this repo and in `~/scalp-city`
have the same shape of problem: positive on a short paper window, negative on the long replay.

## Files

- `summary.json` — all 65 paper-day cells with per-bot, per-side, exit-reason and paired statistics.
- `trades.csv` — every replayed trade in every paper-day cell.
- `params.json` — days, cells, base settings.
- `grid_matrix.txt` — paper-day net, per-trade and paired matrices.
- `oos_matrix.txt` — 12-month net and trade-count matrices.
- Event logs for the paper-day cells and the 12-month runs were written to the scratchpad and not committed.
