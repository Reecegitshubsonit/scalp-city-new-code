# ATR stop/target cells 0.75/1.75 and 1.0/1.5 on the paper days, new-code engine

Run 2026-12-20. Script `backtest/stop_target_sweep.py` with the variant list set to the two requested cells plus
the live baseline, run from `~/scalp-city-ema5` (the engine on port 8011, view 5175). Nothing in `scalpcity/` was
edited; each cell is a frozen `Settings` with a different `stop_atr` / `target_atr`.

## Method

- Days: 35 recorded paper days, 2026-10-29 .. 2026-12-18, every day in `data/webull-ema5/` that has
  `snapshots.jsonl`. Two prior recorded days warm up the indicators before each replayed day.
- Fills: the real Webull bid/ask the recorder saved that minute — buy at the ask, sell at the bid. No candle-close
  fills. Trades with no recorded quote are left open and excluded from the totals (3-4 per cell; 26-33 contracts
  had no quote at some point).
- Engine: the new code's own engine, all nine bots every day, `daily_loss=1000000` as `run_newcode.sh` runs it,
  so the loss cap never binds.
- Baseline is exactly what runs live on 5175: 1.0 ATR stop, 2.0 ATR fixed target, no trail.
- The working copy has one uncommitted change in `scalpcity/config.py` (half-spread values corrected 2026-11-17).
  It only affects the engine's spread gate here, since fills come from recorded quotes, not the modeled spread.

## Result, 35 paper days

| Cell | Trades | Net $ | $/trade | t | Win rate | Avg win | Avg loss | Losing days | Worst day | Best day |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline 1.0 / 2.0 (live) | 337 | +10,593 | +31 | +0.79 | 42.1% | +752 | −493 | 17/35 | −4,900 | +9,607 |
| 0.75 / 1.75 | 361 | +24,575 | +68 | +2.09 | 44.6% | +626 | −381 | 14/35 | −3,685 | +8,452 |
| 1.0 / 1.5 | 348 | +16,266 | +47 | +1.38 | 49.7% | +574 | −475 | 13/35 | −5,084 | +7,141 |

Both requested cells beat the live setting over these days. Exit mix:

| Cell | Stops | Targets |
|---|---|---|
| baseline | 197 (−96,040) | 140 (+106,633) |
| 0.75 / 1.75 | 210 (−75,437) | 151 (+100,012) |
| 1.0 / 1.5 | 177 (−82,984) | 171 (+99,250) |

Paired against the baseline on the same signal (day + bot + entry time, which the stop and target cannot change):

| Cell | Paired trades | Mean diff $/trade | Net diff $ | t (paired) | Better | Worse | Same | Extra trades |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.75 / 1.75 | 333 | +32.4 | +10,805 | +1.26 | 103 | 78 | 152 | 28 |
| 1.0 / 1.5 | 335 | +14.3 | +4,782 | +0.63 | 38 | 87 | 210 | 13 |

## Per bot

| Bot | baseline trades | baseline net | 0.75/1.75 net | 1.0/1.5 net |
|---|---:|---:|---:|---:|
| IWM-EMA50 | 10 | −1,021 | −623 | +152 |
| IWM-RANGE | 47 | +3,360 | +2,870 | +3,130 |
| IWM-VWAP | 49 | +3,540 | +2,460 | +2,500 |
| QQQ-EMA50 | 13 | −276 | −1,089 | +139 |
| QQQ-RANGE | 44 | +2,220 | +4,850 | +5,870 |
| QQQ-VWAP | 52 | +2,390 | +5,920 | +2,450 |
| SPY-EMA50 | 11 | 0 | +1,807 | +385 |
| SPY-RANGE | 57 | −980 | +4,740 | +270 |
| SPY-VWAP | 54 | +1,360 | +3,640 | +1,370 |

## Reading, and what this does not show

The headline is real but thin. Three things keep it from being a decision:

1. Only the whole-cell t-statistic looks strong (+2.09 for 0.75/1.75), and that number compares the cell against
   zero, not against the baseline. The comparison that matters is the paired one, and there the edge is
   +32/trade at t = +1.26 for 0.75/1.75 and +14/trade at t = +0.63 for 1.0/1.5. Neither is significant over 35 days.
2. The gain is concentrated in the second half of the window. Per trade, first half vs second half: baseline
   +4.9 / +60.5, 0.75/1.75 +7.6 / +136.0, 1.0/1.5 −25.5 / +125.0. The 1.0/1.5 cell loses money over the first
   17 days. A result that lives in one half of a 35-day window is a regime, not an edge.
3. The cells are not pure exit changes. 0.75/1.75 takes 24 more trades than the baseline and 1.0/1.5 takes 11
   more, because a trade that exits earlier frees its bot to enter again. The paired table strips that out, and
   it is the paired table that is weak.

Also worth noting on 1.0/1.5: it is better on net while being worse on more individual trades (87 worse against
38 better, 210 identical). The nearer target saves a handful of trades that would have run to 1.5 ATR, turned
around and stopped out, and those saves are large enough to outweigh many small giveups. That is a thin way to
make money and it is the part most likely to be luck.

Against this, the same two cells on the 12-month option-priced replay (2025-11-17..2026-11-13, 248 days, 3,100+
trades, `~/scalp-city/reports/atr-stop-target-2026-12-20/`) both lost heavily, at t near −4.5. That run used the
V2 engine and its trailing exit as the baseline, not this one, so it is not a direct contradiction — but it is
3,100 trades against 350, and the honest summary is that 35 paper days cannot settle a question that size.

The next test that would settle it: run these two cells through `backtest/replay_harness.py` in this repo, over
the 12-month Alpaca-priced window, with the new code's own engine and its 1.0/2.0 fixed target as the baseline.

## Files

- `summary.json` — all three cells, with per-bot, per-side, exit-reason and paired statistics.
- `trades.csv` — every replayed trade in every cell.
- `params.json` — days, variants, base settings, QQQ day returns.
- `logs/<cell>/` — per-day event logs for each cell.
- `per_bot.txt` — the per-bot table as generated.
