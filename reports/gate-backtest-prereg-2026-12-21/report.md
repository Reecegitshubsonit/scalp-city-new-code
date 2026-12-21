# Backtest of the entry gates and the break-even stop (run 2026-12-21)

Pre-registration: `prereg.md`, written before the run. Script:
`~/scalp-city-ema5/backtest/gate_screen.py`. Raw: `insample/summary.json`, `holdout/summary.json`,
`*/trades.json`. Nothing under `scalpcity/` was edited; the variants patch `Bot._evaluate_flat`
and `Bot._manage` inside the run and restore them, the same way `backtest/entry_confirm.py` does.

## In plain words

**The exit fix works. The entry fix I was most confident about does not.**

Moving the stop up to the entry price once a trade is half an ATR ahead - so a trade that was
winning cannot turn into a full loser - improved 9 of the 10 October days the research had never
seen, and it did it while taking *more* trades, not fewer. That is the one change here worth
building.

The cross-ticker idea - only trade when the other two indices agree - looked like the headline
finding last week. On days it had not seen it did nothing at all: 4 days better, 5 days worse,
median difference exactly zero. It was fitted to the sample I found it in.

The VWAP-slope rule - don't enter when VWAP has already run your way - is real but modest. It
helped on 6 of 10 unseen days and on 21 of 35 in-sample days, and it throws away about a quarter
of all entries to do it.

## The decisive table: per-day improvement over the baseline

Days where each variant beat the unchanged engine, and by how much.

| Variant | Holdout (10 days, never seen) | In-sample (35 days, where the rules came from) |
|---|---|---|
| | better / worse, median day | better / worse, median day |
| `breadth` | 4 / 5, **+$0** | 17 / 10, +$0 |
| `slope` | 6 / 3, +$504 | 21 / 10, +$234 |
| `breadth_slope` | 6 / 4, +$916 | 22 / 11, +$540 |
| **`be0.50`** | **9 / 1, +$900** | **23 / 11, +$400** |
| `be0.75` | 9 / 1, +$900 | 22 / 11, +$290 |
| `be1.00` | 9 / 1, +$420 | 21 / 9, +$130 |
| `all` | 6 / 4, +$1,120 | 19 / 15, +$540 |

The break-even stop is the only row that is consistent on both sets, and the tighter the arm the
better it does on both - 0.50 beats 0.75 beats 1.00 in-sample and on the holdout. A result that
holds its ordering across an unseen set is worth more than a bigger number that does not.

## Totals

Holdout, 2026-10-14 to 2026-10-28, 11 recorded days the screen never saw:

| Variant | Trades | P&L | Per trade | Win % |
|---|---|---|---|---|
| baseline | 142 | -$3,954 | -$27.85 | 38.0 |
| breadth | 113 | -$2,706 | -$23.95 | 39.8 |
| slope | 121 | -$987 | -$8.16 | 39.7 |
| breadth_slope | 93 | -$1,382 | -$14.86 | 39.8 |
| **be0.50** | **146** | **+$3,704** | **+$25.37** | 38.4 |
| be0.75 | 144 | +$2,344 | +$16.28 | 38.2 |
| be1.00 | 144 | +$274 | +$1.90 | 38.2 |
| all | 93 | +$3,108 | +$33.42 | 37.6 |

In-sample, 2026-10-29 to 2026-12-21, 36 recorded days:

| Variant | Trades | P&L | Per trade | Win % |
|---|---|---|---|---|
| baseline (replay of live settings) | 345 | +$11,518 | +$33.39 | 42.3 |
| breadth | 276 | +$16,712 | +$60.55 | 44.9 |
| slope | 253 | +$19,613 | +$77.52 | 45.8 |
| breadth_slope | 207 | +$23,234 | +$112.24 | 49.3 |
| be0.50 | 369 | +$19,970 | +$54.12 | 39.8 |
| be0.75 | 366 | +$18,791 | +$51.34 | 39.6 |
| be1.00 | 360 | +$18,253 | +$50.70 | 41.1 |
| all | 218 | +$22,634 | +$103.83 | 44.0 |

**The baseline is a replay of the live settings, not the live result.** Over the same days the
live log made **+$10,447 on 310 trades** (2026-10-29..2026-12-21; +$9,432 on 302 for
..2026-12-18). The replay takes entries the live engine missed and prices fills from recorded
snapshots. Cell against cell in these tables is like for like; any cell against the live number
is not.

As an integrity check the baseline over 2026-10-29..2026-12-18 reproduces +$10,593 on 337 trades
exactly, matching the previously recorded baseline replay for that window.

## What shrank, and by how much

The entry gates lose most of their apparent edge once they meet unseen data:

| | in-sample lift per trade | holdout lift per trade |
|---|---|---|
| breadth | +$27.16 | +$3.90 |
| slope | +$44.13 | +$19.69 |
| breadth_slope | +$78.85 | +$12.99 |
| be0.50 | +$20.73 | **+$53.22** |

`breadth_slope` is worse than `slope` alone on the holdout (-$14.86 against -$8.16 per trade).
A combination that cannot beat its own better half is a sign of fitting, not of edge. The
break-even stop goes the other way: it does *better* on the unseen days than on the ones it was
derived from, which is what a real effect looks like.

## What this says to do

1. **Build the break-even stop at 0.50 ATR.** It is the only change that replicates, it improves
   9 of 10 unseen days, and it raises trade count from 142 to 146 on the holdout - so it cannot
   be dismissed as trading less. On the in-sample days it is 369 trades against 345.
2. **Drop the cross-ticker gate.** It was my strongest claim last week and it does not survive.
   Median improvement on unseen days is exactly zero.
3. **Hold the VWAP-slope gate.** Directionally real on both sets but it removes about a quarter
   of entries for a modest per-trade gain, and on the holdout both it and the baseline still lose
   money. Not worth shipping on its own evidence yet; worth keeping in the next screen.
4. **Do not ship `all`.** Its per-trade figure is flattered by the gates and its day-by-day record
   on the holdout (6 better, 4 worse) is no better than `slope` alone.

## Caveats

- The holdout is 11 days and 142 baseline trades. Small. The per-day counts (9 of 10) carry more
  weight than the totals, which one day could still move.
- The holdout days were recorded by the V2 engine's recorder, so quotes exist only for the strikes
  its own bots traded. 14 (day, contract) pairs had no recorded quote and were skipped, against 36
  over the 36 in-sample days - small enough not to distort the comparison, since every variant
  faces the same gaps.
- The holdout baseline (-$3,954) is the new-code rules replayed over October days. It is not what
  any engine made live in October.
- The breadth gate reads the other two tickers from recorded bars. Live they arrive on the same
  poll, which is still unconfirmed in `scalpcity/engine.py` - but since the gate failed anyway,
  this no longer matters.
- Break-even fills are modelled at the entry price with no slippage. Real fills would be worse,
  so the +$53 per trade on the holdout is an upper bound.
- `be0.50` lowers the win rate slightly (38.4% against 38.0% on the holdout, 39.8% against 42.3%
  in-sample) because scratched trades count as losses when they would have recovered. It makes
  money by cutting the size of the losers, not by being right more often.
