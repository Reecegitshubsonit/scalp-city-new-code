# A resting premium limit as the take-profit: a wash. The wick edge was mostly a fill assumption.

Run 2026-12-20. Pre-registered in `PREREGISTRATION.md` in this folder. Script `backtest/resting_premium_sweep.py`.
Raw output: `trades.csv`, `daily.csv`, `summary.json`, `params.json`, per-variant event logs under `logs/`.

Engine: `~/scalp-city-ema5`, port 8011, view 5175. 35 recorded days, the recorder's own bid/ask. Nothing in
`scalpcity/` changed; both live engines untouched.

## Why this run exists

`reports/wick-target-2026-12-20` found that reacting to the bar's extreme on both sides beat the live rule by a
wide margin (+61.3 vs +31.4 per trade). It also found that rule cannot be run: the engine only sees finished
1-minute bars, and a broker cannot hold a resting order on an UNDERLYING level. Reece accepted that the stop must
react to wicks too, so the remaining question was purely execution.

This tests the only form a broker can hold. At the entry fill, both distances are converted to option prices
using the delta the recorder quoted for that contract, and left resting:

```
target_premium = entry_price + delta_entry x (2 ATR distance)      resting LIMIT SELL
stop_premium   = entry_price - delta_entry x (1 ATR distance)      resting STOP
```

## Result

| variant | trades | net | per trade | t | paired diff | t paired | better / worse |
|---|---:|---:|---:|---:|---:|---:|---:|
| **baseline** (as live) | 337 | +10,593 | **+31.4** | +0.79 | — | — | — |
| rest_tgt (target only) | 343 | +9,231 | +26.9 | +0.79 | **-8.6** | -0.43 | 52 / 97 |
| rest_both | 364 | +14,632 | +40.2 | +1.44 | +3.1 | 0.11 | 182 / 142 |
| **rest_both_slip** (primary cell) | 364 | +12,328 | **+33.9** | +1.20 | **-3.3** | **-0.12** | 180 / 147 |
| rest_both_slip_optbid | 363 | +13,958 | +38.5 | +1.35 | +3.7 | 0.13 | 180 / 146 |
| rest_both_optbid (most generous) | 363 | +16,262 | +44.8 | +1.58 | +10.1 | 0.35 | 182 / 141 |

**The primary cell is a wash: -3.3 per trade against live, paired t -0.12.** Even the most generous cell, which
charges no slippage on the stop at all, is +10.1 per trade with paired t 0.35. Nothing here is distinguishable
from the rule you already run.

The pre-registered prediction said +40 to +55 per trade and no t = 2. The "no t = 2" half was right; the
magnitude came in below the range.

By thirds of the sample, every resting variant is WORSE than baseline in the first third and better only in the
last — the same instability the wick run had:

| third | baseline | rest_both_slip | rest_both_optbid |
|---|---:|---:|---:|
| first | +46.8 | -6.6 | +2.4 |
| middle | -54.5 | -21.5 | -2.8 |
| last | +89.6 | +117.6 | +124.4 |

## What this says about the previous run

`wick_both`'s +61.3 per trade was **mostly a fill assumption, not an edge.** That run detected on the bar extreme
but still filled at the bar-end quote, which is neither what a resting order does nor what the live engine does.
Price the same economics the way a broker would actually fill them — a limit at your own price, a stop slipping
half a spread — and the edge falls from about +30 per trade to about +2.5.

So the honest reading across both runs: reacting to wicks is not a source of money on this engine. It changes
which trades win and lose without changing the total.

## Why it nets out, mechanically

Comparing `rest_both` with baseline by exit:

| exit | baseline trades | baseline net | rest_both trades | rest_both net |
|---|---:|---:|---:|---:|
| STOP | 197 | -96,040 | 219 | **-73,305** |
| TARGET | 140 | +106,633 | 145 | **+87,937** |

The resting stop works: 22 more stops but **$22,735 less stop damage**, because it fires at the level instead of
after the close has overshot it. That part of the idea is sound.

It is paid for on the target side, which loses $18,696. The reason is the conversion itself. `target_premium` is
linear in delta frozen at entry, but a call's delta RISES as it wins, so by the time the underlying actually
reaches 2 ATR the option is worth more than `entry + delta_entry x distance`. The resting limit therefore
**systematically undersells the winners** — it caps every existing winning trade at a delta-linear price in order
to catch a few wick touches that the close rule missed. The two effects are close to equal.

`rest_tgt`, which adds the resting limit and leaves the stop alone, is the clearest demonstration: it is **worse
than live** (-8.6 per trade, 52 trades better against 97 worse). Taking only the favourable half of this idea
loses money, which is the opposite of how it looked from the chart.

## Limits

1. Detection is still only as fine as a 1-minute bar. A touch inside one minute that the bar extreme did not
   record is missed, which understates fills and biases against the rule.
2. The option-bid watch (`*_optbid`) catches a limit that would have filled before the underlying reached 2 ATR.
   It fired on only 42 of 363 trades and moved the result by about 5 per trade.
3. A resting limit is assumed to fill at its level with no queue risk. For size 10 in a 0DTE book that is
   optimistic, so the real result is somewhat worse than even the primary cell.
4. 35 days.

## Verdict

Do not change the exits. Across three runs today — intrabar detection, give-back of peak, and now resting
premium orders — nothing beat the close-based 2 ATR target once the fills were priced honestly.

The one piece worth keeping from all of this is the **resting stop**, which cut stop damage by $22,735 on its own
by removing the overshoot. It is worth testing separately, with the target left exactly as it is, because that is
the only component that paid for itself here. It is also the only one the engine could adopt without changing the
take-profit at all.
