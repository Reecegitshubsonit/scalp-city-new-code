# Intrabar stop and tighter stops, replayed. The intrabar stop is worse.

Run 2026-12-13. Script `backtest/nick_parity.py` (variants `intrabar_stop`, `intrabar_tight0.75`,
`intrabar_tight0.5`, `stop_0.75`, `stop_0.5` added for this run). Raw output: `trades.csv`,
`daily.csv`, `summary.json`, `params.json`, and per-variant event logs under `logs/<variant>/`.

This tests the recommendation in `reports/paper-audit-2026-12-10/report.md` section 3, which said
the stop overshoot was the largest lever in the paper logs. **It does not survive the replay.**

## The change tested

Live, in `scalpcity/bot.py:210`:

```python
elif sgn * (bar.close - stop) <= 0:
    why = "TRAIL_STOP" if stop != p.stop_und else "STOP"
```

The stop fires only when a 1-minute bar *closes* past the level. The variant checks the same level
against the bar's extreme instead, using the trail level as of the previous close, because this
bar's close does not exist while the bar is trading:

```python
touch = bar.low if sgn > 0 else bar.high
if sgn * (touch - stop) <= 0:
    ...
```

Distance stays 1 ATR. Entries, sizing, trend filter, breakout memory, the 11:00 cutoff and the
loss cap are untouched. Nothing in `scalpcity/` was edited; the variant patches `Bot._manage`
inside the script and restores it on exit.

## Result

35 recorded Webull days, real recorded bid/ask, live $800 engine-wide cap with QQQ exempt.

| variant | trades | net | per trade | t | win % | STOP exits | TRAIL exits | avg STOP | avg TRAIL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **baseline** (close-based, 1 ATR) | 326 | **-10,437** | **-32.0** | -0.83 | 34.7 | 114 | 212 | -450 | +193 |
| intrabar_stop (1 ATR) | 368 | -21,455 | -58.3 | -2.42 | 35.9 | 158 | 210 | -324 | +142 |
| stop_0.75 (close-based) | 361 | -18,732 | -51.9 | -1.67 | 32.4 | 158 | 203 | -353 | +183 |
| stop_0.5 (close-based) | 402 | -26,323 | -65.5 | -2.79 | 29.4 | 221 | 181 | -281 | +197 |
| intrabar_tight0.75 | 416 | -20,166 | -48.5 | -2.40 | 35.6 | 234 | 182 | -207 | +155 |
| intrabar_tight0.5 | 458 | -22,380 | -48.9 | -2.98 | 34.1 | 312 | 146 | -151 | +169 |

Baseline is the best cell in the table. Every change is worse, and the two cheapest-per-stop
variants are among the worst overall.

## The mechanism worked. The result still got worse.

Measured from each variant's own event logs, how far the underlying had moved against the trade at
a stop exit:

| variant | stops | mean R at stop | median |
|---|---:|---:|---:|
| baseline | 114 | -1.468 | -1.306 |
| intrabar_stop | 158 | -1.128 | -1.063 |
| stop_0.5 | 221 | -0.939 | -0.834 |

The intrabar check does what it was supposed to do: the realised stop moves from -1.468 ATR to
-1.128 ATR, close to the 1.0 ATR intended, and the average stop loss falls from -450 to -324.

It loses money anyway, because of what else changes in the same table:

- **Stops rise from 114 to 158.** Those 44 extra exits are trades where the bar's low pierced the
  level and the close came back. The close-based rule held them; most were not losers.
- **The average trail exit falls from +193 to +142.** Trades that survive to arm the trail are now
  a worse set, because the ones that dipped and recovered have been removed from it.
- **Trade count rises from 326 to 368.** Exiting earlier frees the bot to signal again the same
  session, so the sample grows with trades the live rules would never have taken.

Saving 126 per stopped trade costs more than 126 in winners that no longer happen. The same holds
for every tighter stop: `stop_0.5` nearly removes the overshoot (-0.939 R) and is the worst
variant in the run at -65.5 per trade.

## What this means

**The overshoot is not a leak. It is the price of not being shaken out.** Checking the stop on the
close is doing work: it ignores wicks, and on these signals the wicks are noise. A stop that
respects wicks converts recoveries into losses at exactly the rate that cancels the cheaper exit.

This is the behaviour of a signal with no edge, and it matches `paper-audit-2026-12-10` section 2,
where the entries beat a random same-day same-side entry by +0.016 ATR. With no edge, the exit
arrangement only moves the loss between columns; it cannot create a gain. Five exit arrangements
tested here, ten rule variants in `nick-parity-2026-12-04`, none beat the live baseline.

**What was not tested, and is the only version of the idea left.** A resting stop order that fills
*at* the stop level would keep the cheaper exit without changing which bars exit, since the live
engine's exit is a market `SELL_CLOSE` sent after the bar closes. That cannot be replayed on this
data: the recorded option snapshots are about one per 50 seconds (463 on 2026-12-01) and the
per-contract 1-minute option bars are trade-based and sparse, with 10-minute gaps, present on only
7 of the recorded days. Modelling a fill inside a bar would be invention, not measurement.

## Caveats

- 47 of the replayed rows have no exit or P&L (position still open when the recorded day ends);
  they are excluded from every number above.
- Baseline here is 326 trades against the 275 reported in `nick-parity-2026-12-04`, because more
  recorded days exist now. The variants are all run on the same days, so the comparison holds.
- No engine change and no config change was made. Both live engines were left running.
