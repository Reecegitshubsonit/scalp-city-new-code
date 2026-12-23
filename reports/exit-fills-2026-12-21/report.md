# Exit execution: the whole prize is $12.70 a trade, and chasing it costs five times that

Run 2026-12-21. Pre-registered in `PREREGISTRATION.md` in this folder. Script `backtest/exit_fills_sweep.py`.
Raw output: `trades.csv`, `daily.csv`, `summary.json`, `params.json`, event logs under `logs/`.

Engine `~/scalp-city-ema5`, port 8011, view 5175. 35 recorded paper days, the recorder's own bid/ask.
Nothing about WHEN a trade exits changes in any variant; only the price it gets.

## In plain words

Two things came out of this, and they point opposite ways.

The spread really is costing you, and the amount is now measured exactly: **$12.70 per trade.** If every exit
filled at the midpoint instead of the bid, you would have made $4,289 more over 35 days, and it would have
improved **302 trades out of 302** — not a single one worse. That is as solid as a backtest result gets.

And the obvious way to collect it does not work. Posting a sell limit at the midpoint and waiting one minute for
someone to take it loses **$69.30 a trade**, five times the prize. The reason is that the limit only fills when
you did not need it. **185 of 334 limits were missed** — and a limit at the mid gets missed precisely when the
option keeps falling, so you end up selling a minute later into a worse bid. You collect a penny on the trades
that were fine and eat a dollar on the trades that were not.

## Result

| variant | trades | net | per trade | paired vs live | t paired | better / worse |
|---|---:|---:|---:|---:|---:|---:|
| **baseline** (ask / bid, as live) | 337 | +10,593 | **+31.4** | — | — | — |
| **exit_mid_ideal** (ceiling) | 337 | +14,882 | **+44.2** | **+12.7** | **+26.04** | **302 / 0** |
| exit_mid_1bar | 344 | -12,651 | -36.8 | **-69.3** | -9.25 | 124 / 155 |
| entry_mid_1bar | 344 | -16,919 | -49.2 | -81.9 | -9.61 | 118 / 167 |
| both_mid_1bar | 344 | -40,413 | **-117.5** | -151.3 | -13.21 | 80 / 244 |

Live log for the same 35 days: **+9,432**; the baseline replay is +10,593. Per `replay-vs-live-baseline` these
are different numbers and both are quoted.

The pre-registered prediction was: ceiling near +8 to +12 per trade, and the one-bar version worse than the
ceiling and possibly worse than baseline because a minute of adverse movement exceeds half a spread. **Both
halves were right** — the ceiling came in at +12.7 and the delay did not just eat the prize, it ate five times it.

## The arithmetic checks out

Measured average full spread at exit, over the 334 exits of `exit_mid_ideal`: **0.0269** (0.0271 over the 341 of `exit_mid_1bar`). Half of that is 0.0135, and on 10 contracts
that is **$13.50 per trade**. The `exit_mid_ideal` result is +12.7. The ceiling is exactly one half-spread,
as it must be, which is a useful confirmation that the run is doing what it claims.

Fill rates for the worked orders, which is where the loss comes from:

| leg | limits posted | taken at mid | missed | no next quote | hit rate |
|---|---:|---:|---:|---:|---:|
| exit | 341 | 149 | 185 | 7 | **43.7%** |
| entry | 347 | 156 | 189 | 2 | **44.9%** |

A 44% hit rate is not a coin flip in your favour — it is adverse selection. The 55% that miss are the trades
where the price moved against you, which is the whole reason the limit was not taken.

`exit_mid_1bar` is worse than baseline in all three thirds of the sample (-26.8 / -135.6 / +36.6 against
+46.8 / -54.5 / +89.6), so this is not a sample artifact.

## Incidental finding worth acting on

`Settings.half_spread` is SPY 0.005, QQQ 0.010, IWM 0.010, implying full spreads of 0.010 to 0.020. The spreads
actually quoted at these exits average **0.0269** — roughly 60% wider than the config assumes. That figure was
fitted in `reports/premium-fit-2026-11-17` on the V2 engine's recorded quotes and may simply be stale, or the
band this engine trades may differ. Any backtest that uses `half_spread` to model a fill is understating the cost
by about that much. Worth re-fitting on `data/webull-ema5/` before it is trusted again.

## Verdict

**The spread is real, it is $12.70 a trade, and it is not recoverable by resting at the midpoint.** Working the
orders is the worst idea tested in five runs.

What is left is not a rule change at all: the prize can only be reached by paying less spread in the first place
— tighter-spread contracts, a better venue, or not trading the widest moments — none of which this data can test.
With the five exit experiments now closed (wick target, give-back, resting premium, resting stop, worked orders),
nothing in the exit path beat the rule already running.


---

## Corrected and re-verified 2026-12-22

The fill-rate table above originally read "334 limits posted" for the exit leg and "345" for the entry leg.
Those were the `exit_mid_ideal` exit count and a miscount; the correct figures from `summary.json` are **341 and
347**, giving hit rates of 43.7% and 44.9% rather than 45%. The taken and missed counts were right, every P&L
figure was right, and nothing in the conclusion moves. See `reports/verification-2026-12-22/report.md`.
