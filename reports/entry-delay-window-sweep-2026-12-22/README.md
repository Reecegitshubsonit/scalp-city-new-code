# Entry delay: robustness across the quote window, and a correction (2026-12-22)

Engine: the Scalp City new code, `~/scalp-city-ema5`, the localhost 5175 code. 45 days replayed,
2026-10-14 to 2026-12-18; 44 of them produced baseline trades (2026-12-02 produced none), and the day-level
statistics use those 44.

This pass re-ran the four unconditional variants at five values of `--quote-window`, the number of seconds
either side of a decision in which a recorded snapshot still counts as the quote.

## Correction to `entry-delay-final-2026-12-21`

That report compared two windows, 60s and 150s, saw the ranking change, and concluded that "a bookkeeping
parameter reorders the variants" and that no delay is distinguishable from baseline. Two things were wrong
with it.

**First, the window is not an arbitrary parameter.** It can be calibrated against the live 5175 engine, and
when it is, 60s is close to the best choice. Baseline replay versus `logs-ema5/*-live.jsonl`, 34 overlapping
days, live +9,432 on 302 trades:

| window | replay net | mean error | mean absolute error | sd | replay trades |
|---|---|---|---|---|---|
| 30s | +4,797 | -136 | 1,202 | 1,836 | 334 |
| **60s** | +11,783 | +69 | **1,088** | 1,771 | 339 |
| 90s | +10,017 | +17 | 1,102 | 1,782 | 339 |
| 150s | +8,307 | -33 | 1,169 | 1,827 | 340 |
| 240s | +6,817 | -77 | 1,213 | 1,882 | 341 |

60s and 90s reproduce the live engine best; both narrower and wider are worse. So 150s is not an equally
valid reading of the data — it is a worse-calibrated one. The earlier report treated the two as equals.

**Second, the ranking change was driven by one variant, not all of them.** Edge over baseline at each
window, 44 days:

| window | delay_1bar | delay_2bar | delay_3bar |
|---|---|---|---|
| 30s | +7,466 (+169.7/day) | +9,269 (+210.7) | **-3,751 (-85.2)** |
| 60s | +5,917 (+134.5) | +5,669 (+128.8) | +7,013 (+159.4) |
| 90s | +6,885 (+156.5) | +6,617 (+150.4) | +3,703 (+84.2) |
| 150s | +5,105 (+116.0) | +7,657 (+174.0) | +3,208 (+72.9) |
| 240s | +5,521 (+125.5) | +9,772 (+222.1) | +4,719 (+107.2) |

`delay_1bar` is positive at every window, in a band from +5,105 to +7,466 — a 1.5x spread, no sign change.
`delay_2bar` likewise, +5,669 to +9,772. `delay_3bar` ranges from **-3,751 to +7,013 and changes sign.**

Baseline's own net swings far more than any of them: +17 at 30s, +7,663 at 60s, +2,697 at 240s. Absolute
P&L from this replay is not trustworthy. The *difference* between a delay variant and baseline, measured in
the same run, is much steadier — which is the point of measuring it that way.

## What is true after this pass

1. **`delay_1bar` survives every robustness check run on it.** Positive at all five windows, positive on the
   full sample, positive on the matched sample, positive on the 10-day holdout, positive on the same-signal
   paired test. It is not an artifact of the quote window.
2. **`delay_2bar` is equally robust** and at the wider windows looks better than `delay_1bar`. At the
   calibrated 60s window the two are level (+5,917 against +5,669).
3. **`delay_3bar` is ruled out.** Its edge depends on the window and reverses at 30s. The
   2026-12-20 report's preference for it on the matched sample does not survive.
4. **None of them is statistically significant.** Every day-level 95% interval spans zero at every window,
   and the best day-count is 29 of 44. That has not changed and more of these days will not change it.

## Day-level intervals, all windows

| window | variant | per day | 95% CI | days better |
|---|---|---|---|---|
| 30 | delay_1bar | +169.7 | -296.3 .. +617.0 | 23/44 |
| 30 | delay_2bar | +210.7 | -284.2 .. +681.0 | 25/44 |
| 30 | delay_3bar | -85.2 | -719.7 .. +505.1 | 22/44 |
| 60 | delay_1bar | +134.5 | -354.8 .. +601.5 | 23/44 |
| 60 | delay_2bar | +128.8 | -326.3 .. +572.0 | 24/44 |
| 60 | delay_3bar | +159.4 | -473.7 .. +754.2 | 25/44 |
| 90 | delay_1bar | +156.5 | -356.4 .. +645.7 | 26/44 |
| 90 | delay_2bar | +150.4 | -325.1 .. +604.3 | 26/44 |
| 90 | delay_3bar | +84.2 | -509.0 .. +654.5 | 24/44 |
| 150 | delay_1bar | +116.0 | -417.6 .. +631.9 | 25/44 |
| 150 | delay_2bar | +174.0 | -295.5 .. +619.1 | 28/44 |
| 150 | delay_3bar | +72.9 | -537.5 .. +660.6 | 25/44 |
| 240 | delay_1bar | +125.5 | -410.6 .. +641.0 | 26/44 |
| 240 | delay_2bar | +222.1 | -257.6 .. +682.6 | 29/44 |
| 240 | delay_3bar | +107.2 | -509.3 .. +716.4 | 25/44 |

## A harness fault found and fixed in this pass

The first run of this sweep silently used 10 days instead of 45. The combined data root is a directory of
symlinks, one per trading day, and it had been rebuilt with *relative* link targets
(`data/webull-ema5/2026-11-16`). A relative symlink resolves against the link's own directory, not the
working directory, so every `~/scalp-city-ema5` day pointed at nothing and the harness silently skipped it —
`run_variant` selects only days that have a readable `snapshots.jsonl`, and a broken link fails that test
without an error. The results looked plausible: about 140 trades and a 2-second runtime per variant instead
of 480 and 6 seconds.

Rebuilt with absolute targets and re-run. Anything built from that farm must be checked with
`readlink` before the numbers are read. The earlier reports are unaffected: their `params.json` records
44 and 45 days respectively.
