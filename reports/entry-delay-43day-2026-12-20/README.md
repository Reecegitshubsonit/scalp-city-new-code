# Entry delay on 43 days, with a 10-day holdout (2026-12-20)

Extends `reports/entry-delay-ema5-2026-12-18` from 33 days to 43 by replaying the 10 older recorded
days that live in `~/scalp-city/data/webull` but not in `data/webull-ema5`.

## Method

Same engine, same harness, same 11 variants as the 33-day study. The only change is the data root:
`backtest/entry_confirm.py` gained a `--root` flag (default unchanged), and the run used a directory of
symlinks pointing at both recordings.

```
./backtest/entry_confirm.py --root <combined> --last-day 2026-12-17 --out reports/entry-delay-43day-2026-12-20
```

The recorded data is engine-independent: Webull `snapshots.jsonl` bid/ask for the underlying and the
option chain, written by the recorder, not by either engine's trading logic. Fills still come from the
real recorded bid/ask, never from candle closes.

### Days added and days rejected

Added, 10: 2026-10-14, 10-15, 10-16, 10-20, 10-21, 10-22, 10-23, 10-26, 10-27, 10-28.

Rejected, 4:

| day | reason |
|---|---|
| 2026-10-09 | no `snapshots.jsonl` (pre-dates the snapshot recorder) |
| 2026-10-12 | no `snapshots.jsonl` |
| 2026-10-13 | no `snapshots.jsonl` |
| 2026-10-19 | 7 snapshots only, about 2 minutes of coverage |

So the study is 43 days, 2026-10-14 to 2026-12-17, not the 47 estimated before the data was checked.

## Headline

Baseline on 43 days: 472 trades, +7,533, +16.0 per trade, 41.3% winners.

| variant | trades | net | per trade | t |
|---|---|---|---|---|
| delay_1bar | 457 | +15,140 | +33.1 | +1.13 |
| delay_2bar | 434 | +14,572 | +33.6 | +1.07 |
| delay_3bar | 425 | +16,486 | +38.8 | +1.26 |
| confirm_within3 | 352 | +14,379 | +40.8 | +1.25 |
| against_1bar | 243 | +10,386 | +42.7 | +1.09 |
| confirm_1bar | 278 | +9,137 | +32.9 | +0.87 |
| confirm_1bar_body | 284 | +7,392 | +26.0 | +0.71 |
| confirm_high | 198 | +4,237 | +21.4 | +0.47 |
| confirm_atr0.25 | 185 | +392 | +2.1 | +0.05 |
| confirm_5m | 284 | -3,880 | -13.7 | -0.36 |

## Whole-rule day-level bootstrap, 43 days

| variant | total vs baseline | per day | 95% CI | days better | total less best 2 days |
|---|---|---|---|---|---|
| delay_1bar | +7,607 | +176.9 | -312.5 .. +657.0 | 23 / 43 | +307 |
| delay_2bar | +7,039 | +163.7 | -292.6 .. +619.8 | 24 / 43 | -117 |
| delay_3bar | +8,953 | +208.2 | -421.2 .. +793.7 | 25 / 43 | +2,114 |
| confirm_within3 | +6,846 | +159.2 | -347.7 .. +657.7 | 25 / 43 | -797 |
| against_1bar | +2,853 | +66.3 | -742.7 .. +807.1 | 24 / 43 | -6,927 |

Intervals still span zero. They are narrower than on 33 days (delay_1bar went from -478..+823 to -313..+657).

## The 10 added days are a holdout, and the delay passed it

The variants were defined and explored on the 33-day set. The 10 October days had never been replayed
by this harness, and no parameter was tuned on them.

| | 10 added days |
|---|---|
| baseline | -4,120 |
| delay_1bar | -91 |
| delay_3bar | +552 |
| confirm_within3 | -919 |

`delay_1bar` beat baseline by +4,029 over those 10 days, about +403 a day, and the advantage is spread
across them rather than sitting in one session: +962, +820, +813, +1,529, +557, +34 on six days against
-200, -124, -142, -220 on four. Best single day +1,529 of +4,029.

## Same-signal paired test, 43 days

Pairing on (day, bot, signal_time), so the same trigger is compared against itself and the result is the
effect of waiting, not of picking a different set of trades. Day-clustered bootstrap.

| variant | paired signals | per trade | 95% CI | better / worse | baseline-only | variant-only |
|---|---|---|---|---|---|---|
| delay_1bar | 425 | +20.7 | -21.9 .. +65.3 | 199 / 206 | 47 | 32 |
| delay_3bar | 394 | +48.2 | -16.0 .. +110.7 | 206 / 187 | 78 | 31 |

This is the number that matters most and it is positive. On the 33-day study the comparable figure for
`confirm_1bar` was **-45.6** per trade. `delay_1bar` is **+20.7**.

Note the shape: 199 signals better, 206 worse. The median trade is slightly worse off and the mean is
carried by the right tail — the delay sidesteps some fast reversals that would have stopped out.

## Two earlier objections, re-checked

**"Non-monotonic in delay length, so it is noise."** On 33 days: +184.5, +82.5, +241.5 per day for 1, 2
and 3 bars. On 43 days: +176.9, +163.7, +208.2. The two-bar dip largely disappeared with 30% more data,
which is what a noise artifact does. This objection is weaker than it was.

**"The whole gain is two days."** On 33 days, dropping the best two days turned +6,088 into -1,732. On
43 days, dropping the best two leaves +307, and dropping the best three leaves -2,095. Still top-heavy,
but no longer negative at the two-day mark.

## Where this leaves it

Three independent cuts now point the same way for `delay_1bar`: the whole-rule daily mean (+176.9), a
10-day holdout it was never fitted on (+403 a day), and the same-signal paired estimate (+20.7 a trade).
None of the three is significant on its own; all three are positive.

Against it: every confidence interval still spans zero; more paired signals get worse than get better;
and the edge is largest during the baseline's worst stretch (October ran -412 a day for baseline), so
part of what is being measured may be "the delay loses less in chop" rather than an edge in general.

`delay_1bar` does not cut trade count much — 457 of 472 signals, against 352 for `confirm_within3` — so
it is not a fewer-trades workaround.

Conclusion: enough to justify a forward paper test of `delay_1bar`. Not enough to change the live engine.

## Where each variant's edge actually comes from

Decomposing the total edge over baseline into three parts: the same signals traded later (timing), the
signals baseline traded that the variant never entered (dropout), and signals only the variant took.

| | delay_1bar | delay_3bar |
|---|---|---|
| total edge | +7,607 | +8,953 |
| same signals, timing only | +8,804 (425 signals) | +19,008 (394 signals) |
| baseline-only, not taken | -1,207 (47 signals) | **-12,520 (78 signals)** |
| variant-only extra | +10 (32 signals) | +2,465 (31 signals) |

`delay_3bar` never enters 78 signals that baseline traded, and baseline made **+12,520** on those — they
were winners. Its headline edge is only positive because a large timing effect covers the loss of them.

Why those signals are missing matters: `delay_3bar` logs 2,124 `NO_QUOTE` blocks against 888 for
`delay_1bar` and 292 for baseline. Three bars later the underlying has moved further, the wanted strike
is more often outside the recorded snapshot window, and the replay refuses to price the trade. Live, the
engine polls quotes continuously and would take most of those trades. So the replay is not measuring
`delay_3bar`'s live behavior — it is measuring `delay_3bar` with 78 of its trades deleted, and the
deleted ones were worth +12,520 to baseline.

`delay_1bar`'s dropout is 47 signals worth +1,207, about a tenth the size. Its +8,804 is almost entirely
timing on signals both rules traded.

Conclusion on which to run: `delay_1bar`. Not because its number is the biggest — `delay_3bar`'s is —
but because its number is the one this data can actually support. `delay_3bar` may well be better; this
replay cannot tell, and will not until the missing-quote hole is closed.

## Accuracy audit (2026-12-20)

Five checks on the 43-day run. The engine code is `~/scalp-city-ema5`, the localhost 5175 engine, on all
43 days. Four checks pass. The fifth is the one that matters and it limits what this study can claim.

### 1. Harness settings match the live 5175 engine

`run_newcode.sh` launches the engine as:

```
scripts/run_live.py --port 8011 --logdir logs-ema5 --webull-dir data/webull-ema5 --daily-loss 1000000
```

`run_live.py:48` builds `Settings(daily_loss=args.daily_loss, daily_goal=args.daily_goal)`, so live runs
`Settings(daily_loss=1000000, daily_goal=600.0)` with every other field at its `config.py` default. The
harness's `settings_for()` returns `Settings(daily_loss=1000000)`, which is the same object: same
`stop_atr=1.0`, `target_atr=2.0`, `contracts=10`, `daily_goal=600.0`, `last_entry=10:59`,
`no_entry_from=11:00`, `flat_by=15:55`, `loss_cap_exempt=("QQQ",)`. `config.py` contains no trail field at
all, confirming the 5175 engine has a fixed 2 ATR target and no trail. **Pass.**

### 2. Bar offsets are exactly what each variant claims

Checked `entry - signal_time` on every row of the nine fixed-offset variants:

| variant | rows | wrong offset |
|---|---|---|
| baseline | 472 | 0 |
| delay_1bar | 457 | 0 |
| delay_2bar | 434 | 0 |
| delay_3bar | 425 | 0 |
| confirm_1bar | 278 | 1 |
| confirm_1bar_body | 284 | 1 |
| against_1bar | 243 | 0 |
| confirm_high | 198 | 1 |
| confirm_atr0.25 | 185 | 1 |

The four mismatches are the same event — 2026-11-20 SPY-RANGE, signal 10:23, entry 10:25 — where the
recorded data has no 10:24 minute. Not a harness fault.

`confirm_within3` entered only at offsets 1, 2 or 3 (253 / 59 / 40). Every `confirm_5m` entry landed on a
minute divisible by 5 (284 of 284). **Pass.**

### 3. Entry conditions were honoured

Zero violations across `confirm_1bar`, `confirm_high` and `confirm_atr0.25`: every row has the entry
underlying on the correct side of the signal close. **Pass.**

### 4. The run is deterministic

Re-ran the whole study to a separate output directory. `trades.csv` is byte-identical to the published
run. **Pass.**

### 5. Replay vs the live 5175 engine — the limit

Baseline replay against `logs-ema5/*-live.jsonl` (`kind: trade_closed`) on the 33 days both cover:

| | live | baseline replay |
|---|---|---|
| total | +9,292 | +11,653 |
| trades | 294 | 331 |

| | per day |
|---|---|
| mean error (replay - live) | +72 |
| mean absolute error | **1,121** |
| standard deviation of error | **1,798** |
| worst day | 2026-11-06: live -8,570, replay -488 |

Only 172 of 294 live trades match a replay trade on (day, bot, exit minute).

The bias is small — the replay is not systematically optimistic — but the day-to-day error is about
1,121 a day. The delay effect being measured is 177 a day. **The harness's own disagreement with the live
engine is roughly six times the size of the effect.**

### What survives this

Comparing two variants inside the same replay is far better protected than any absolute figure: both
sides see the same bars, the same recorded bid/ask and the same fill model, so most of that error is
common to both and cancels in the paired same-signal test.

Where that protection breaks is the missing-quote divergence, and it is measurable: `NO_QUOTE` blocks run
292 for baseline, 888 for `delay_1bar`, 2,124 for `delay_3bar`. `delay_1bar` has 47 signals baseline
traded and it did not, worth +1,207 to baseline — about 10% of its signals and 16% of its edge.
`delay_3bar` has 78 worth +12,520.

So: the internal arithmetic is correct and reproducible, the entry rules do exactly what they say, and the
settings are the live engine's. What the study cannot do is predict the live engine's P&L to better than
about a thousand dollars a day. A 177-a-day edge is below that floor. Only a forward paper test on the
real engine can resolve it.
