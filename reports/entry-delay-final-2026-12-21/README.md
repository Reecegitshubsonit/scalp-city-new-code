# Entry delay: the backtest is finished, and it cannot answer the question (2026-12-21)

> **Superseded in part by `entry-delay-window-sweep-2026-12-22`.** This report compared two quote windows,
> 60s and 150s, and concluded from the ranking change that all the variants sit inside the harness's
> modeling noise. Two corrections: the window can be calibrated against the live engine and 60s is close to
> the best value, so the two readings are not equals; and across five windows only `delay_3bar` is unstable
> -- `delay_1bar` and `delay_2bar` stay positive at every one. The conclusion that nothing here is
> statistically significant still stands.

Engine: the Scalp City new code, `~/scalp-city-ema5`, the localhost 5175 code. 44 recorded days,
2026-10-14 to 2026-12-18. Earlier passes: `entry-delay-ema5-2026-12-18` (33 days),
`entry-delay-43day-2026-12-20` (43 days + accuracy audit), `entry-delay-snapped-2026-12-21`.

## What this pass set out to fix

The 43-day study left one hole. A delayed entry happens a minute or three after the trigger, by which time
the underlying has moved, and the replay more often has no recorded quote for the contract it then wants.
It drops those trades. Dropping is not neutral: it deletes exactly the signals that ran furthest.

Measured, on 44 days: 99 of baseline's 480 signals are missing from at least one delay variant, and
**baseline made +20,205 on those 99** — 48 of 97 reached target against 145 of 375 on the rest. The hole is
correlated with the outcome, not random.

So the two obvious readings disagree, and both are biased:

| | baseline net | delay_1bar | delay_2bar | delay_3bar |
|---|---|---|---|---|
| full sample, 480 signals | +7,663 | +134.5/day | +128.8/day | +159.4/day |
| matched sample, 381 signals every variant priced | -12,542 | +159.8/day | +175.1/day | +419.0/day |

The full sample charges each delay variant the whole +20,205 it never traded. The matched sample deletes
those signals from baseline too. Neither is the truth; the truth needs quotes that were never recorded.

## Two attempts to close it

**Snap to a recorded strike.** `--snap-strikes` makes the engine buy the nearest strike the recording
actually holds instead of dropping the signal. It rescued 9 trades out of 23 and nothing else: in both runs
every trade sits within $0.50 of the money, so the missing contracts were never a strike problem. The gap
is missing *snapshots at that minute*, not missing strikes.

**Widen the quote window.** `--quote-window` sets how many seconds either side of a decision a recorded
snapshot still counts. The default is 60. At 150:

| variant | edge at 60s | edge at 150s |
|---|---|---|
| baseline net | +7,663 | **+3,967** |
| delay_1bar | +5,917 (+134.5/day) | +5,105 (+116.0/day) |
| delay_2bar | +5,669 (+128.8/day) | **+7,657 (+174.0/day)** |
| delay_3bar | +7,013 (+159.4/day) | **+3,208 (+72.9/day)** |

Day-level 95% intervals at 150s: delay_1bar -417.6..+631.9, delay_2bar -295.5..+619.1,
delay_3bar -537.5..+660.6.

## The result

**A bookkeeping parameter reorders the variants.** How stale a recorded quote may be is not a trading
decision, a market fact or a rule — it is an arbitrary choice inside the replay. Moving it from 60 to 150
seconds halves baseline's profit, halves `delay_3bar`'s edge, raises `delay_2bar`'s, and changes which
variant ranks first. The differences between these variants are smaller than the harness's own modeling
noise.

That is consistent with everything the accuracy audit found: the harness is internally exact — bar offsets
correct on every row, zero condition violations, byte-identical on re-run, settings identical to
`run_newcode.sh` — and still disagrees with the live 5175 engine by about 1,121 a day, against an effect of
roughly 150 a day.

**Conclusion: on the recorded data, no entry delay is distinguishable from the baseline or from the other
delays.** Every interval in every pass spans zero. The sign is positive in all of them, which is worth
knowing and is not nothing; the magnitude is not measurable here, and the ranking between one, two and three
bars is an artifact of modeling choices.

## A correction to the 2026-12-20 report

That report said `delay_3bar`'s edge "rests on skipping winners" and recommended `delay_1bar` on that
basis. The arithmetic was right — `delay_3bar` forfeits 78 signals baseline won +12,520 on — but the
framing was wrong. The full sample already charges `delay_3bar` for those trades and it still comes out
ahead. The handicap is evidence for the rule, not against it. What actually rules `delay_3bar` out as a
recommendation is the window test above, which was not run then: its edge is the least stable of the three.

## What would settle it

Not more backtesting on these recordings. The limit is the recording itself: a quote is missing for the
contract a delayed entry wants, and no choice of strike, window or statistic invents it. Either record the
chain more densely going forward, or test the rule live.
