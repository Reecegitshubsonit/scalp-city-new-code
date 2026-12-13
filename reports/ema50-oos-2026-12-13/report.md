# EMA50 trigger: out-of-sample search over 250 days (run 2026-12-13)

Script: `reports/ema50-oos-2026-12-13/run.py`. Outputs: `results.json` (every split, the real search and five nulls),
`grid.csv` (all 360 cells scored on the full sample), `run.log`.

Data: `backtest/data/{SPY,QQQ,IWM}_1m_2025-11-17_2026-11-14.json`, 250 trading days, 2025-11-17 to 2026-11-13,
1-minute bars. No option snapshots on this set, so scoring is in **1-minute ATR units per trade, net of the
per-ticker round-trip option cost** measured in `reports/premium-fit-2026-11-17/report.md` and carried in
`backtest/trail_grid.COST_BY_TICKER` (QQQ 0.094, SPY 0.079, IWM 0.313 ATR units). It cannot price real option P&L
the way the 41 paper-day replays do; it trades six times the days for that.

Exit is V2's as live: initial stop `stop` x entry ATR, no fixed target, trail armed at 0.5 entry-ATR then held
1.5 x the current 1-minute ATR behind the best close, ratcheting only in the trade's favour and never looser than the
initial stop. Levels are checked intrabar against the bar high/low, the same conservative convention as
`backtest/trail_grid.run_exit`, which is stricter than live's close-based check.

## Why this run exists

`reports/ema50-1m-2026-12-13/report.md` showed the promotion rule has a **20% false-positive rate** on the 41
recorded paper days: 20 coin-flip filters were run and four of them beat baseline in both halves under both loss-cap
settings. So a variant search on that sample returns a false winner in about five tries. This is the same search done
on a set the winner is not judged on, plus the same search run against shuffled signals so the null is visible beside
the result.

## Grid

360 cells, every axis fixed before any result was read:

| Axis | Values | Live |
|---|---|---|
| signal | 1-minute cross, 5-minute-bucket cross | 5-minute |
| start | 09:30, 09:45, 10:00, 10:15, 10:30 | 10:00 |
| last entry | 10:59, 11:59, 15:30 | 10:59 |
| side | own, trend (EMA9 vs EMA21) | own |
| stop | 0.5, 0.75, 1.0, 1.5, 2.0, 2.6 x 1-minute ATR | 1.0 on the 5-minute ATR, about 2.6 here |

Trail parameters held at live (arm 0.5, trail 1.5). A cell needs at least 100 trades on the training slice to be
eligible, fixed in advance.

Signals found: SPY 7,889 one-minute / 1,242 five-minute; QQQ 7,879 / 1,283; IWM 8,222 / 1,321.

## Answer

**The search finds nothing, and it fails in exactly the way the nulls fail.**

### Time split: train on the first 150 days, test on the last 100

| | best cell on train | train net (n) | test net (n) | test t |
|---|---|---:|---:|---:|
| **real** | `5m \| 10:30-10:59 \| trend \| stop0.5` | **+0.1756 (112)** | **−0.2110 (75)** | **−2.24** |
| null 1 | `5m \| 10:30-10:59 \| own \| stop2.6` | +0.1194 | −0.2485 | −1.12 |
| null 2 | `5m \| 10:15-10:59 \| trend \| stop0.5` | +0.2449 | −0.2617 | −2.86 |
| null 3 | `5m \| 10:15-10:59 \| trend \| stop0.5` | +0.0562 | −0.1231 | −0.87 |
| null 4 | `5m \| 10:30-10:59 \| own \| stop2.0` | +0.1401 | −0.0559 | −0.25 |
| null 5 | `1m \| 10:30-10:59 \| trend \| stop1.0` | +0.0469 | −0.2000 | −2.32 |

The real search's winner looked good on the training half (+0.176 ATR per trade) and **reversed to −0.211 out of
sample, t = −2.24**. Every one of the five nulls did the same thing: positive on train, negative on test. The real
result is not distinguishable from a shuffled-direction search. Note also that the nulls' *training* numbers are
mostly as good as the real one's, and null 2's is better.

### 3-block cross-validation: cell chosen on the other two blocks

| Held-out block | chosen cell | train net | held-out net (n) | held-out t | the five nulls, held out |
|---|---|---:|---:|---:|---|
| 1 (83 days) | `5m \| 10:15-10:59 \| own \| stop2.0` | +0.1058 | −0.0213 (103) | −0.09 | −0.165, −0.004, **+0.042**, −0.045, −0.098 |
| 2 (83 days) | `5m \| 10:30-10:59 \| own \| stop1.5` | +0.1846 | −0.0592 (67) | −0.26 | −0.223, −0.213, −0.163, −0.220, −0.258 |
| 3 (84 days) | `5m \| 10:30-10:59 \| trend \| stop0.5` | +0.1369 | −0.2085 (63) | −1.96 | −0.419, −0.241, −0.057, −0.109, −0.239 |

Three for three negative on held-out days, and in block 1 the real result (−0.021) sits mid-pack among the nulls,
with one null actually positive. Picking on two thirds and testing on the last third never produced a survivor.

### The full sample, for reference only

This is the set the search ran on, so these numbers are the optimistic ceiling, not evidence:

- **26 of 360 cells have a positive net after cost. Zero reach t >= +2. Zero reach t >= +1.**
- Best five, all t below +1:

| Cell | n | net | t |
|---|---:|---:|---:|
| `5m \| 10:30-10:59 \| own \| stop1.5` | 207 | +0.1057 | +0.75 |
| `5m \| 10:15-10:59 \| own \| stop1.5` | 323 | +0.0974 | +0.93 |
| `5m \| 10:30-10:59 \| own \| stop1.0` | 223 | +0.0967 | +0.79 |
| `5m \| 10:15-10:59 \| own \| stop1.0` | 353 | +0.0699 | +0.76 |
| `5m \| 09:30-10:59 \| trend \| stop1.0` | 528 | +0.0641 | +0.85 |

**The live cell scores −0.0050 ATR per trade, t = −0.07, on 491 trades.** Dead flat, which is the same verdict the
paper-day replays give and the same one `reports/entry-quality-2026-11-17/report.md` gives.

## What the "winners" have in common

Every cell that looks good starts at 10:15 or 10:30 and ends at 10:59. Those are the narrowest windows in the grid
and therefore the fewest trades: 207 and 223 against the live cell's 491, and 63 to 75 on a test slice. This is the
same artifact the null-filter run found on the paper days — **a smaller sample has a wider error bar, so the top of
any ranking fills up with the cells that trade least.** It is not a 10:30 edge; it is a sample-size effect, and the
standing rule that fewer trades is a workaround rather than a fix catches it.

## Verdict on the 10:00 start

The open question from the first report is answered as far as this data can answer it. The 10:00 arm time has no
measurable cost and no measurable benefit: `09:30-10:59` scores +0.064 and `10:00-10:59` scores −0.005, both with t
below +1, and the later starts that score higher do so on fewer trades and do not survive a split. **There is no
evidence to move the start, and no evidence the current value is wrong.** It can stay at 10:00 on the grounds that
changing it is unsupported.

## Conclusion

Searching 360 EMA50 variants on 250 days, with the winner judged only on days it was not selected on, produces no
variant that passes. The real search behaves like a search over shuffled signals: positive in training, negative in
test, every time. Combined with the 41-day replays (six directed variants, all failing; 20 coin-flip filters, four
passing the old promotion rule) and `reports/entry-quality-2026-11-17/report.md` (no information in the cross over
250 days and ~4,500 signals), the working conclusion is:

**The EMA50 cross has no edge to tune. Further variants of it measure noise. A different trigger, not a better-tuned
version of this one, is where the next real test is.**

The promotion rule was tightened in `docs/superpowers/specs/2026-12-04-nick-parity-game-plan.md` as part of this
work: a feature now also needs t >= +1.0 on the full sample in both the cap and the `--nocap` world, and a variant
picked by searching a sample is not promoted on that sample.
