# Re-fitting half_spread on this engine's own quotes: SPY is 2x too narrow, QQQ 1.5x, IWM is right

Run 2026-12-22. Script `run.py` in this folder; console output in `output.txt`, numbers in `results.json`.
Source: `data/webull-ema5/<day>/snapshots.jsonl`, 37 recorded days, **441,627 usable quotes** (8,543 dropped as
crossed, zero-sided, delayed, or outside the $0.50-$20 premium band).

## In plain words

`Settings.half_spread` is the number every candle-priced backtest uses to guess what a fill costs. It was fitted
on the **V2** engine's quotes back in November. Measured on this engine's own recorded quotes, SPY's value is half
what it should be and QQQ's is two thirds. IWM's is correct.

That matters for any replay that models a fill. It does **not** affect any of the five exit studies run this
week — those read the recorder's real bid and ask, never the modelled number. Checked, not assumed; see the
verification report.

## Measured

Median full spread per ticker, by scope. `traded` means only the 253 contracts the live engine actually filled;
`window` means 09:30-11:00 ET, when this engine trades.

| ticker | scope | quotes | median full | mean full | p75 | implied half_spread |
|---|---|---:|---:|---:|---:|---:|
| SPY | all | 150,385 | 0.0200 | 0.0223 | 0.0200 | 0.0100 |
| SPY | traded, window | 5,898 | 0.0200 | 0.0204 | 0.0200 | **0.0100** |
| QQQ | all | 149,749 | 0.0300 | 0.0328 | 0.0400 | 0.0150 |
| QQQ | window | 36,065 | 0.0400 | 0.0446 | 0.0500 | 0.0200 |
| QQQ | traded, window | 5,367 | 0.0300 | 0.0391 | 0.0400 | **0.0150** |
| IWM | all | 141,493 | 0.0200 | 0.0212 | 0.0200 | 0.0100 |
| IWM | traded, window | 7,959 | 0.0200 | 0.0213 | 0.0200 | **0.0100** |

| ticker | live value | fitted | ratio |
|---|---:|---:|---:|
| SPY | 0.0050 | **0.0100** | **2.00x** |
| QQQ | 0.0100 | **0.0150** | **1.50x** |
| IWM | 0.0100 | 0.0100 | 1.00x |

Recommended: `half_spread = {"SPY": 0.010, "QQQ": 0.015, "IWM": 0.010}`

The figure is stable across every scope: restricting to the contracts actually traded, or to the trading window,
moves the median by at most one tick. QQQ's mean is pulled above its median in the 09:30-11:00 window
(0.0446 against a 0.0300 median), so QQQ spreads are right-skewed early — a tail of wide quotes, not a wider
typical quote.

## Cross-check against an independent measurement

`reports/exit-fills-2026-12-21` measured the average full spread at the moment of each exit, by a completely
different route (the broker's own view of the quote it filled against), and got **0.0269**. A volume-weighted mix
of SPY 0.020, QQQ 0.030 and IWM 0.020 lands in exactly that range. Two independent paths, same answer.

## What it changes

- `scalpcity/quotes.py` `BarQuoteSource` prices every fill as close ± `half_spread`. It is used by
  `backtest/replay_harness.py` and `scripts/run_replay.py`. Those understate SPY's round-trip cost by 1 cent a
  contract and QQQ's by 0.5 cents — $10 and $5 per 10-lot trade.
- It also feeds the `max_spread_pct` gate, which per `spread-gate-inert-in-replay` cannot fire against modelled
  quotes anyway. A wider modelled spread does not change that: at 0.015 half-spread the gate still only bites
  under about $0.20 of premium.
- Nothing in `reports/wick-target-2026-12-20`, `giveback-2026-12-20`, `resting-premium-2026-12-20`,
  `resting-stop-5175-2026-12-21` or `exit-fills-2026-12-21` uses it. All five use `SnapshotQuoteSource`.

**No code was changed.** This is a measurement and a recommendation; the constant in `scalpcity/config.py` is
untouched, as instructed.
