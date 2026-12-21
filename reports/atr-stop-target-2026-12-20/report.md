# Fixed ATR stop/target cells: 0.75/1.75 and 1.0/1.5

Run 2026-12-20. Script `backtest/replay_harness.py`, unchanged engine code. Two fixed stop/target cells were
requested; the current Scalp City V2 exit (1 ATR stop, no fixed target, trail 1.5 x current ATR armed at 0.5 ATR)
was replayed over the same window as the reference baseline.

## Method

- Range: 2025-11-17 .. 2026-11-13, 248 trading days, all three tickers (SPY, QQQ, IWM), nine bots.
- Underlying: `backtest/data/{SPY,QQQ,IWM}_1m_2025-11-17_2026-11-14.json`, 1-minute regular-hours bars.
- Option prices: Alpaca 1-minute option trade bars (real premiums). Buy at modeled ask + $0.01 slippage,
  sell at modeled bid - $0.01. Half-spreads from config: SPY 0.005, QQQ 0.010, IWM 0.010.
- Commissions: $0 in the headline numbers; a $0.65/contract/side sensitivity is shown separately.
- Cells: `trail_enabled=false` with `stop_atr`/`target_atr` set per cell. The fixed target is only read when
  the trail is off, so the trail had to be disabled for these two cells. Entries, sizing, contract selection
  and all other settings are untouched.
- The engine-wide daily loss cap and the $600 goal lock were disabled (`daily_loss` and `daily_goal` set to 1e8),
  matching `reports/ticker-compare-12mo-2026-12-15/` so the baseline row is directly comparable.
- Stops and targets are checked on bar closes, the same as live, so there is no intrabar fill flattery.

## Result, 248 days

| Exit | Trades | Net $ | Win rate | Profit factor | Avg $/trade | t | Mean return/trade | t (return) | Median hold | Max daily DD $ | Positive days |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V2 trail (baseline) | 3240 | −56,057 | 32.3% | 0.914 | −17 | −1.59 | −0.78% | −2.13 | 9 min | −118,736 | 91/248 |
| stop 0.75 / target 1.75 | 3271 | −126,266 | 34.9% | 0.818 | −39 | −4.82 | −1.33% | −4.61 | 5 min | −139,272 | 99/248 |
| stop 1.0 / target 1.5 | 3063 | −115,881 | 42.6% | 0.828 | −38 | −4.45 | −1.39% | −4.62 | 6 min | −123,019 | 103/248 |

With $0.65/contract/side commissions: baseline −95,700, 0.75/1.75 −166,466, 1.0/1.5 −153,594.

Exit mix:

| Exit | Stops | Target / trail exits | Time exits |
|---|---:|---:|---:|
| V2 trail | 1170 (−435,568) | 2070 trail (+379,511) | 0 |
| 0.75 / 1.75 | 2135 (−690,897) | 1134 target (+564,699) | 2 |
| 1.0 / 1.5 | 1759 (−674,078) | 1303 target (+558,179) | 1 |

## Per ticker

| Exit | Ticker | Trades | Net $ | Win rate | Profit factor | Avg $/trade | t |
|---|---|---:|---:|---:|---:|---:|---:|
| V2 trail | QQQ | 1045 | −9,415 | 34.8% | 0.969 | −9 | −0.35 |
| V2 trail | SPY | 1125 | −25,428 | 31.2% | 0.886 | −23 | −1.29 |
| V2 trail | IWM | 1070 | −21,214 | 31.0% | 0.832 | −20 | −1.96 |
| 0.75 / 1.75 | QQQ | 1066 | −48,107 | 35.5% | 0.851 | −45 | −2.35 |
| 0.75 / 1.75 | SPY | 1135 | −51,804 | 33.6% | 0.781 | −46 | −3.68 |
| 0.75 / 1.75 | IWM | 1070 | −26,355 | 35.8% | 0.801 | −25 | −3.23 |
| 1.0 / 1.5 | QQQ | 996 | −41,530 | 43.2% | 0.869 | −42 | −2.03 |
| 1.0 / 1.5 | SPY | 1060 | −49,816 | 41.0% | 0.785 | −47 | −3.57 |
| 1.0 / 1.5 | IWM | 1007 | −24,535 | 43.7% | 0.807 | −24 | −3.08 |

The only bot that is positive in either cell is IWM-EMA50 (+705 in 0.75/1.75 over 129 trades, +445 in 1.0/1.5
over 121 trades). That is a small sample and not a result to act on.

## Reading

Both requested cells lose roughly twice as much per trade as the current trailing exit, and both lose with a
t-statistic near −4.5, which is far outside noise over 248 days and ~3,100 trades. The 1.0/1.5 cell lifts the
win rate from 32% to 43% and still loses more money, because capping winners at 1.5 ATR removes the few large
trades the trailing exit keeps: average win falls from $566 to $428 while average loss grows from $296 to $384.
The 0.75/1.75 cell pays for its tighter stop with 2,135 stop-outs against the baseline's 1,170.

Neither cell changes the underlying picture: the entry edge is not there over this window. The baseline exit is
also negative (−56,057, t = −1.59) and these two cells make it clearly worse, so the conclusion is that fixed
ATR targets of this size are not the fix. Nothing in the live config was changed by this run.

## Files

- `baseline_trail/`, `s075_t175/`, `s100_t150/` — each holds params.json, trades.csv, daily.csv, summary.json,
  equity charts and per-day event logs.
- `per_ticker.txt` — the per-ticker table as generated.
