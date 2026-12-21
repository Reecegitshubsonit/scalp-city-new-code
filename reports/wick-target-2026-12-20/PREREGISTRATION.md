# Pre-registration: intrabar ("wick") take-profit on the new-code engine

Written 2026-12-20, BEFORE the run. Requested by Reece after the 2026-12-09 QQQ-RANGE 10:44 trade, where the
bar high cleared the 2 ATR target twice and no bar close did, and the trade finished -410 from a +605 peak.

Engine under test: `~/scalp-city-ema5`, port 8011, view 5175. 1 ATR stop, 2 ATR FIXED target on the underlying,
no trail, `--daily-loss 1000000`. Data: `data/webull-ema5/`, 35 recorded days, the recorder's own bid/ask.

## The question

Live, `scalpcity/bot.py:185` fires the target only when a 1-minute bar CLOSES at or past the level:

```python
elif sgn * (bar.close - p.target_und) >= 0:
    why = "TARGET"
```

Does checking the bar's extreme instead (high for a CALL, low for a PUT) make money?

## Variants

| name | target detected on | stop detected on | exit fill |
|---|---|---|---|
| `baseline` | close | close | recorded quote at bar end |
| `wick_tgt` | **high/low** | close | recorded quote at bar end |
| `wick_tgt_levelfill` | **high/low** | close | corrected to the target level |
| `wick_both` | **high/low** | **low/high** | recorded quote at bar end |
| `wick_both_levelfill` | **high/low** | **low/high** | corrected to the level |

`wick_tgt` measures earlier DETECTION only: the position is still sold at the bar-end quote, which belongs to a
worse underlying price. `*_levelfill` adds the premium back with the recorder's own quoted greeks, the same model
and the same known bias as `reports/resting-stop-2026-12-13` in the V2 repo:

```
fill = bid + |delta| x dist          dist = max(0, sgn x (level - close of the exit bar))
```

Both capped and uncapped at the recorded ask are reported, because that ask belongs to the later, worse
underlying price and is not a true ceiling on the bid that existed when price was at the level.

`wick_both` is the honesty control and the variant that decides this. A resting order cannot see only the
favourable side: if the target triggers intrabar, so does the stop. Reporting `wick_tgt` alone would be the
standard intrabar backtest bias.

Stop is checked before target, as live does, so a bar that touches both is a stop.

## Stated in advance

**Primary comparison: `wick_both` (or `wick_both_levelfill`) vs `baseline`, net dollars per trade and its t.**
`wick_tgt` on its own is reported but is NOT the answer, and will not be presented as one.

**Prediction, recorded before running:** `wick_both` is worse than baseline. Grounds: (a) the intrabar STOP tested
on the V2 engine over the same 35 days went from -32.0 to -58.3 per trade, t -2.42, while its mechanism worked as
designed (`reports/intrabar-stop-2026-12-13`); (b) counting touches in the 5175 live logs, 12 of 115 stop-exits had
the target wicked first (-5,424 actual) against 14 of 92 target-exits with the stop wicked first (+11,360 actual),
so the unfavourable side is both more frequent and twice the money.

**What would change my mind:** `wick_both` beating baseline by more than its own standard error, with the sign
holding in a majority of 30-day blocks.

## Known limits, stated before the numbers

1. **No true wick fill exists in this data.** Option quotes are sampled at bar closes, so there is no quote at the
   instant a high prints. `*_levelfill` is a delta extrapolation, an upper bound, not a fill.
2. Touch order inside one minute is unknowable here; the stop-first rule is an assumption, not a measurement.
3. 35 days is a small sample. Per-trade t below ~2 will be called noise.
