# A third window: 2024-11-15 to 2025-11-14, new-code engine

Run 2026-12-22 on the 5175 code (`~/scalp-city-ema5`, port 8011, view 5175: 1 ATR stop, 2 ATR fixed target,
no trail). This is a year the engine's settings were never fitted to and that no earlier test had touched.
The underlying bars were already on disk; the 1,815 option contracts it needed were fetched and cached.

In plain words: the engine was handed a completely fresh year of market data, under the exact rules it runs
live, and it lost money in every month-group and in every single bot. The recent 35 good paper days now look
like one good stretch out of three years tested.

## Method

- Window: 2024-11-15 .. 2025-11-14, 247 trading days, 2,952 closed trades.
- Underlying: `~/scalp-city/backtest/data/{SPY,QQQ,IWM}_1m_2024-11-15_2025-11-14.json` (already present).
- Option prices: Alpaca 1-minute trade bars, 1,815 contracts fetched fresh into `~/scalp-city/data/cache`,
  buy at modeled ask + $0.01, sell at modeled bid − $0.01. 25 entries refused for `NO_QUOTE`, none missing.
- Settings: the live ones, with the daily loss cap and goal lock disabled, as in every other window.
- The working copy has uncommitted edits in `scalpcity/bot.py`, `server.py` and `scripts/run_live.py`. They are
  confined to `restore()` / `finish_restore()` and manual-order recovery, which the replay never calls — it
  builds a fresh `Engine` per day. The backtests are unaffected by them.

## Result at the live settings

| Window | Days | Trades | Net $ | $/trade | t | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|
| **2024-11 .. 2025-11 (new)** | 247 | 2952 | **−91,726** | −31.1 | −3.55 | 38.0% | 0.845 |
| 2025-11 .. 2026-11 | 248 | 3000 | −109,307 | −36.4 | −3.75 | 36.9% | 0.851 |
| 35 paper days (Alpaca-priced) | 35 | 383 | +24,409 | +63.7 | +1.58 | 43.9% | 1.215 |

Two full years, 5,952 trades, both strongly negative, with nearly identical per-trade loss and profit factor.
The agreement between the two independent years is the point: this is not one bad patch of market.

## The candidate settings, on the fresh year

| Cell | Trades | Net $ | $/trade | t |
|---|---:|---:|---:|---:|
| live 1.0 / 2.0 | 2952 | −91,726 | −31.1 | −3.55 |
| 0.7 / 1.75 | 3276 | −80,908 | −24.7 | −3.51 |
| 0.6 / 1.5 | 3410 | −91,345 | −26.8 | −4.26 |
| cooldown 0 s | 2983 | −93,932 | −31.5 | −3.62 |
| entry confirm 2 bars | 2737 | −92,725 | −33.9 | −3.94 |

How 0.7/1.75 has now scored against the live settings, per trade, across every test run:

| Test | 0.7/1.75 minus live settings |
|---|---:|
| 35 paper days, Webull prices (paired) | **+39** |
| 35 paper days, Alpaca prices (paired) | **−6** |
| 2025-11 .. 2026-11 | −0.1 |
| 2024-11 .. 2025-11 | **+6** |

Four readings, two positive, two negative, none significant. A setting whose advantage changes sign with the
price source and with the year has no demonstrated advantage. The same holds for cooldown 0 (better on the
2025-26 year and on the paper days, slightly worse here) and for entry confirmation (worse at 1 bar, better at
2 bars on the 2025-26 year, worse here — a non-monotonic pattern, which is what noise looks like).

## Per bot, across all three windows

Dollars per trade, trade count in brackets:

| Bot | 2024-11..2025-11 | 2025-11..2026-11 | 35 paper days |
|---|---|---|---|
| IWM-EMA50 | −51.7 (108) | +11.4 (117) | −40.2 (17) |
| IWM-RANGE | −13.7 (388) | −21.4 (401) | +42.4 (55) |
| IWM-VWAP | −39.8 (488) | −36.9 (466) | +80.0 (52) |
| QQQ-EMA50 | −158.2 (110) | +34.8 (97) | +38.5 (14) |
| QQQ-RANGE | −28.0 (390) | −80.2 (422) | +127.3 (48) |
| QQQ-VWAP | −9.3 (466) | −17.6 (461) | +121.0 (59) |
| SPY-EMA50 | −87.5 (111) | +9.7 (118) | +92.1 (16) |
| SPY-RANGE | −27.8 (422) | −42.2 (452) | +46.3 (57) |
| SPY-VWAP | −15.6 (469) | −60.9 (466) | +10.8 (65) |

Every bot loses in both full years. The three EMA50 bots are the only positive ones in 2025-26, and they are the
worst three in 2024-25 (QQQ-EMA50 at −158 a trade), on about 110 trades each — so that is sample noise, not a
bot that works. There is no subset of bots to keep and no subset to drop: the losses are spread across all nine.

## Why `forming_min_charge` did nothing

Settled by reading the code rather than guessing. In `scalpcity/bot.py` the threshold appears once, in the
branch that runs when no signal fired: it chooses between showing the bot as `FORMING` ("watching, N% charged")
and showing it as idle. It never gates an entry and never touches an order. It is a display threshold for the
view, so no setting of it can change P&L. `max_spread_pct` is inert for the separate reason already recorded:
the replay's modeled spread is a fixed 1-2 cents.

## Where this leaves things

Everything asked for has now been run: the 64-cell stop/target grid, the Webull-against-Alpaca fill
measurement, the paper window re-priced from Alpaca, 18 entry variants on two windows, entry confirmation, and
this fresh year. The result is consistent across all of it — two independent years at roughly −$31 to −$36 a
trade with t near −3.6, nine bots all negative in both, and not one setting that survives a change of year or a
change of price source.

The 35 recent paper days remain the only positive stretch, under both price sources. That is either a regime
these entries suit or luck; 35 days cannot tell the difference, and they are already spent on the search that
produced the candidates. Starting paper again at the current live settings is a reasonable thing to do — it
costs nothing but time and it generates the only data that can settle this — but it should be understood as
collecting evidence, not as deploying a tested improvement. Nothing found in this work justifies changing a
setting before that evidence exists.

## Files

- `base/`, `s0.7_t1.75/`, `s0.6_t1.5/`, `cool0/`, `confirm2/` — summary, params, trades, daily P&L and equity
  charts for each run on the fresh year. Event logs were deleted after the numbers were extracted.
- `per_bot_three_windows.txt` — the per-bot table above.
- `cells.sh` — the candidate runs as executed.
