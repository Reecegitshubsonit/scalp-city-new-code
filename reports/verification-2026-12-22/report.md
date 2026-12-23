# Verification pass over this week's five exit studies

Run 2026-12-22, after Reece asked for the most accurate data and for every result to be double-checked rather
than assumed. Ten checks. **One error found and corrected. Every conclusion stands.** No code was changed.

Refreshed summaries for all five runs on the current 36-day window are in this folder as
`refresh-*-summary.json`.

## In plain words

Everything reproduces. One number in one report was wrong — a count of limit orders, 334 where it should have
been 341 — and it changed nothing except a hit rate from 45% to 43.7%. It is fixed, and the correction is noted
in that report.

Two things are worth knowing beyond that. First, a new recorded day has appeared since the runs, so re-running
them today gives slightly different totals; I re-ran all five on the fuller window and every conclusion is the
same. Second, the stale `half_spread` constant I flagged yesterday does **not** touch any of these five studies —
I checked rather than assumed, and all five read the recorder's real bid and ask.

## The checks

| # | check | result |
|---|---|---|
| 1 | Does the stale `half_spread` affect the five sweeps? | **No.** All five use `SnapshotQuoteSource` (real recorded bid/ask); none imports `BarQuoteSource` or references `half_spread`. |
| 2 | Recompute every headline `per_trade` and trade count straight from `trades.csv` | **All 31 variants across 5 runs match**, no mismatches. |
| 3 | Paired comparison keys `(day, bot, entry)` — any collisions that would pair the wrong trades? | **None** in any run. |
| 4 | `summarize()` uses `pstdev`, which slightly inflates t. Recompute with sample `stdev` | Difference ≤ **0.003** on every headline t. Immaterial. |
| 5 | `exit_fills_sweep` peeks one minute forward. Does `SnapshotQuoteSource.get(ts+60s)` actually return a LATER quote? | **Yes.** Over 200 real exits: 193 later, 0 identical, 7 missing. The peek is genuinely forward-looking. |
| 6 | Is `exit_reason` attached to the right trade? (`meta[k]` indexing) A TARGET exit should be profitable | 2 of 337 baseline trades are `STOP` with a profit. **Both explained, not a bug** — see below. |
| 7 | Every count quoted in the five reports, recomputed from `summary.json` | **One error.** See below. All others exact: 210/335 and 135/355 over-ask fills, 197→216 stops, avg loss −493→−382, stop saving 22,735, target loss 18,696, 91 intercepted targets, target +762 vs giveback +59 per trade, 42 of 363 optbid fills. |
| 8 | Live-log net over the same days the replays used | **302 trades, +9,432** — matches what every report quotes beside its replay baseline. |
| 9 | Re-run two sweeps and diff | Differed at first — **+10 trades everywhere**, because a new recorded day appeared. Pinned to the original `--last-day 2026-12-18`, both are **byte-identical**. |
| 10 | `wick_long_sweep` re-run and internals | **Identical output.** Close-detected exits correctly book the actual close rather than the nominal level, overlapping bar files are deduplicated by timestamp, the EMA50 bot is held to its 10:00 start, and the unused `block` variable means no re-entry blocking in any cell — the same in all of them, so the comparison is fair. |

## The one error

`reports/exit-fills-2026-12-21` reported the exit leg as "334 limits posted" and the entry leg as "345". The
correct counts from `summary.json` are **341** and **347** (149 taken + 185 missed + 7 with no next quote; and
156 + 189 + 2). 334 was the exit count of a different variant, `exit_mid_ideal`.

Effect: the hit rate is **43.7% and 44.9%**, not 45%. The taken and missed counts were right and every P&L figure
was right, so the conclusion — that a mid limit is missed precisely when the option keeps falling — is untouched.
The report is corrected and carries a note saying so.

## The two "STOP but profit" trades

| day | bot | side | entry | in | out | P&L |
|---|---|---|---|---:|---:|---:|
| 2026-11-10 | SPY-VWAP | PUT | 09:43 | 3.41 | 3.47 | +60 |
| 2026-11-18 | SPY-VWAP | PUT | 09:56 | 4.79 | 4.84 | +50 |

Both are one-minute holds where the underlying moved against a put far enough to hit the stop while the option's
quoted bid still rose — entry was filled at the ask and the exit at a bid that had lifted above it. On a 1-DTE
contract a one-minute volatility bump does that. Two of 337 trades, 0.6%, and the exit label matches the
underlying's direction in both. Not a pairing fault.

## Conclusions on the fuller window

Re-run on the current 36 days, with the paired difference against the live rule in each case:

| study | variant | 35-day paired | 36-day paired | verdict |
|---|---|---:|---:|---|
| wick target | wick_both | +22.5 | +26.5 | unchanged: positive, t under 2 |
| wick target | wick_tgt_levelfill | +120.9 | +123.7 | unchanged: not executable, pays above the ask |
| give-back | give25_mid | −32.1 | −26.2 | unchanged: worse |
| give-back | give40_mid_notgt | −70.4 | −65.0 | unchanged: significantly worse |
| resting premium | rest_both_slip | −3.3 | **−0.1** | unchanged: a wash, now exactly so |
| resting premium | rest_tgt | −8.6 | −3.6 | unchanged: worse than live |
| resting stop | rstop_slip | −35.6 | **−35.9** | unchanged: clearly worse |
| resting stop | fill_only | +9.5 | **+9.5** | unchanged: the only solid positive |
| exit fills | exit_mid_ideal | +12.7 | **+12.6** | unchanged: the ceiling is one half-spread |
| exit fills | exit_mid_1bar | −69.3 | −67.9 | unchanged: working the order costs 5x the prize |
| exit fills | both_mid_1bar | −151.3 | −148.1 | unchanged: worst idea tested |

Every sign holds and every magnitude is within a few dollars. Nothing in the week's conclusions depends on the
window.

## What is now established

1. **No exit rule tested beat the one already running.** Five studies: wick take-profit, give-back of peak,
   resting premium target, resting stop, worked orders.
2. **The spread costs $12.70 a trade and is not recoverable by resting at the mid.** The ceiling is exact (one
   half-spread) and the obvious way to chase it loses five times as much.
3. **`half_spread` in `scalpcity/config.py` is too narrow for SPY (2x) and QQQ (1.5x).** Measured on 441,627
   recorded quotes; see `reports/spread-fit-5175-2026-12-22`. It affects `replay_harness.py` and
   `run_replay.py`, not this week's studies.
4. **Two structural findings from the live logs remain unaddressed**, and both are larger than anything in the
   exit path: the $600 `daily_goal` lock stops 54 of 315 bot-days (46 of them before 11:00, QQQ-RANGE on 16 of
   35 days), and 10 contracts on every ticker means IWM risks and earns about a third of QQQ per trade.
5. **The wedged-bot bug is real on this engine** — four bot-days stuck in state `fired`, three to 15:59 —
   `engine.py:142` calls `quotes.get` with no try/except while the identical call at line 126 is guarded.

Items 3, 4 and 5 are the implementation candidates. Nothing has been changed.
