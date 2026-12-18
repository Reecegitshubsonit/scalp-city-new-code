# What predicts direction at entry (run 2026-12-18, after the close)

Question: the losses sit in trades that are wrong from the first tick, so what is visible at
entry time that says which way the underlying is about to go?

Source: both engines' live logs, 2026-10-29 to 2026-12-18, joined to the recorded Webull minute
bars in `data/webull/<day>/stock-<TKR>.live.jsonl`. Scripts: `run.py` (feature screen),
`stage2.py` (overlap and out-of-sample test). Tables: `features.csv`, `screen.csv`,
`results.json`, `stage2.json`.

**Outcome measured is the underlying's forward move in the trade's own direction, in ATRs, ten
minutes after the entry bar** - not the option, not the P&L. That removes the stop, the target
and the premium from the question, so what is left is the entry alone. Realised P&L is reported
alongside for context but nothing is selected on it.

589 of 660 trades carry a full feature set. The 71 dropped are entries with no recorded bar at
that minute, fewer than six prior bars that session, or no bar ten minutes later. Baseline across
the 589: forward move +0.16 ATR, 53.0% of trades move the right way, +$11.8 a trade.

## The screen

Seventeen entry-time features, each split into terciles, scored by the gap in mean forward move
between the top and bottom third. A feature only counts as consistent if it points the same way
in **both engines and both halves of the period**, with at least a quarter of the overall effect
in each - sign agreement on its own passes on noise.

| Feature | high - low (ATR) | t | regular | new code | 1st half | 2nd half | consistent |
|---|---|---|---|---|---|---|---|
| `vwap_slope_10` | **-0.750** | -3.92 | -1.12 | -0.22 | -0.22 | -1.36 | yes |
| `run_5` | **+0.675** | 3.15 | +0.75 | +0.49 | +0.80 | +0.34 | yes |
| `breadth_agree` | **+0.624** | 2.34 | +0.80 | +0.40 | +0.81 | +0.37 | yes |
| `vol_ratio_3_10` | **+0.424** | 2.09 | +0.50 | +0.34 | +0.54 | +0.22 | yes |
| `streak_with_dir` | +0.341 | 1.51 | +0.43 | +0.03 | +0.61 | +0.02 | no |
| `run_15` | -0.260 | -1.25 | -0.16 | -0.43 | +0.09 | -0.70 | no |
| `mins_since_open` | +0.238 | 1.10 | +0.59 | +0.04 | +0.57 | -0.17 | no |
| `rvol` | +0.220 | 1.25 | +0.49 | -0.01 | +0.25 | +0.04 | no |
| `dist_vwap` | +0.015 | 0.09 | +0.10 | -0.18 | +0.62 | -0.91 | no |
| `dist_ema50` | +0.036 | 0.21 | +0.12 | +0.00 | +0.51 | -0.54 | no |

Seventeen tests were run, so a correction matters: only `vwap_slope_10` and `run_5` clear a
Bonferroni-style bar (|t| about 2.9). `breadth_agree` and `vol_ratio_3_10` do not, and are carried
forward on consistency rather than on significance.

Two results worth noting in the negative. **`dist_vwap` and `dist_ema50` - the only two things the
engine currently looks at - predict nothing** (t = 0.09 and 0.21, and they flip sign between
halves). And `ema_stack_with_dir` could not be tested: 437 of 589 entries had the EMA stack
agreeing and only 6 had it opposing, because the trend side rule already removes those. That part
of the book is working; there is nothing left in it.

## The three things not being watched

**1. Whether the other two indices agree.** Nothing in the engine looks outside the ticker it is
trading. Scored as how many of the other two moved the trade's way over the last 5 bars:

| Other indices agreeing | n | fwd 10m | right way | P&L/trade |
|---|---|---|---|---|
| both | 386 | **+0.392** | 58.3% | +$54 |
| one of two | 99 | -0.332 | 43.4% | **-$141** |
| neither | 104 | -0.232 | 42.3% | +$1 |

203 of 589 entries - 34% - were taken while the rest of the market was not confirming.

**2. Whether VWAP has already run.** `vwap_slope_10` is the session VWAP now against the session
VWAP ten bars ago, in the trade's direction. It is the strongest single feature in the screen and
it points the opposite way to intuition:

| VWAP already moved my way | n | fwd 10m | right way | P&L/trade |
|---|---|---|---|---|
| low (<= -0.03 ATR) | 178 | +0.474 | 57.3% | +$142 |
| mid | 185 | +0.444 | 59.5% | +$66 |
| high (> 0.38 ATR) | 176 | **-0.276** | 44.9% | **-$113** |

**3. Whether volume is picking up into the entry.** Last 3 bars' average volume against the prior
ten. Low (<= 0.83): -$20 a trade, 46.1% right. High (> 1.18): 58.5% right. Volume is recorded on
every bar and used by nothing.

## `run_5` and `vwap_slope_10` are not contradictory

Recent price thrust is good (`run_5` +0.675) while VWAP having already drifted your way is bad
(-0.750). Crossed, they resolve into one condition:

| | n | fwd 10m | right way | P&L/trade |
|---|---|---|---|---|
| VWAP not run + price thrusting | 123 | +0.606 | 62.6% | **+$181** |
| VWAP not run + no thrust | 240 | +0.383 | 56.2% | +$63 |
| VWAP already run + price thrusting | 60 | +0.351 | 61.7% | +$10 |
| VWAP already run + no thrust | 116 | **-0.600** | 36.2% | **-$177** |

The losing cell is a late entry: VWAP has been dragged to where price is, and price is no longer
pushing. That is the move already over. 116 trades, -$20,521 realised.

## A gate built on the first half, tested on the second

Rule: take the entry only when **both other indices agree** and **VWAP has not already run**
(`vwap_slope_10` at or below the top-tercile cut). The cut, 0.368 ATR, was fitted on the first 17
days and never refitted.

| | kept | skipped |
|---|---|---|
| 1st half (fitted here) | 127 trades, +0.643 ATR, 63.0% right, **+$135/trade** | 206, -0.128, 47.1%, -$91/trade |
| **2nd half (never seen)** | **116 trades, +0.501 ATR, 62.9% right, +$169/trade** | 140, -0.138, 44.3%, -$79/trade |
| 2nd half, regular only | 52, +0.570, 63.5%, +$37/trade | 68, -0.359, 39.7%, -$159/trade |
| 2nd half, new code only | 64, +0.445, 62.5%, +$276/trade | 72, +0.070, 48.6%, -$4/trade |

The hit rate on kept trades is 62.9% out of sample against a 53.0% baseline, and the separation
holds in both engines independently.

It also lands on the right trades. Of the 589, the trades that died inside four minutes cost
-$37,802; the gate's skipped set carries -$31,072 of that, 82%. Skipped entries are 33% fast
deaths against 21% for kept.

## What this says to change

1. **Add cross-ticker confirmation.** The engine already receives QQQ, SPY and IWM bars every
   minute and already computes each one's VWAP. Requiring the other two to be moving the trade's
   way is a few lines and it is the clearest gap in what is currently watched.
2. **Add a VWAP-slope check.** Refuse, or at least flag, entries where VWAP has already travelled
   more than about 0.37 ATR the trade's way in ten bars with no current price thrust. That one
   cell is -$177 a trade over 116 trades.
3. **Put volume in `inputs`.** It is recorded and ignored. It is the weakest of the three here,
   but it costs nothing to start logging alongside the others so the next screen can use it.
4. **Stop tuning distance-from-VWAP and distance-from-EMA50.** Both are in the engine now and
   neither predicts anything over these 34 days.

## Caveats

- The gate removes about 41% of entries. Per-trade results improve sharply, which is why it is
  not simply "trade less", but it is still fewer trades and must be judged on per-trade numbers
  at a matched count, not on the day totals.
- Forward move is the underlying, not the option. A better entry does not survive a bad exit, and
  the giveback problem in `reports/cross-day-patterns-2026-12-18` is untouched by any of this.
- This is a screen over 17 features on 589 trades. Two survive multiple-comparison correction, two
  do not. The out-of-sample half is the real evidence, and it is 256 trades over 17 days.
- Nothing here is an execution simulation. It assumes skipped trades simply do not happen and that
  kept trades are unchanged, which ignores that a refused entry sometimes frees loss-cap room for
  a different bot.
- `breadth_agree` is computed from recorded bars after the fact. Live, the other two tickers' bars
  arrive on the same poll, so the value is available at entry - but that needs confirming in
  `scalpcity/engine.py` before the rule is built.
