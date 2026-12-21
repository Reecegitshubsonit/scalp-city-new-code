# Wick vs close detection over two years: the edge is all in the STOP, not the take-profit

Run 2026-12-20. Script `backtest/wick_long_sweep.py`. Console output in `output.txt`.
**524 trading days, 2024-11-15 to 2026-12-18**, SPY/QQQ/IWM, roughly 10,000 trades per variant.

Everything is in ATR units on the underlying (1 ATR = the old R). No option price, spread or theta is modelled,
so this run says nothing about dollars. It isolates one question: does reacting to the bar's extreme pick better
exits than reacting to the close? Live rules as far as the underlying can express them — entries to 10:59 ET,
1 ATR stop, 2 ATR target, 2-minute cooldown, EMA50 bot held to its 10:00 start, stop checked before target.

## Result

| variant | trades | win% | avg ATR | t | after 0.2 cost | 60-day blocks > 0 | vs close |
|---|---:|---:|---:|---:|---:|---:|---:|
| **close** (as live) | 9,783 | 37.3 | +0.008 | +0.42 | -0.192 | 4/8 | — |
| **wick** (both sides) | 11,124 | 34.3 | +0.028 | **+2.08** | -0.172 | 5/8 | **+0.020** |
| wick_tgt_only | 10,086 | 41.2 | +0.010 | +0.61 | -0.190 | 4/8 | **+0.002** |
| **wick_stop_only** | 10,859 | 30.7 | **+0.030** | **+2.01** | -0.170 | **7/8** | **+0.022** |

## The take-profit side contributes nothing

`wick_tgt_only` — exactly the change that started this whole line of work — adds **+0.002 ATR per trade** over
two years and 10,086 trades. That is zero. Its win rate climbs from 37.3% to 41.2%, which is why it looks good
on a chart and in a trade list, and the extra wins are worth nothing because each one is smaller.

`wick_stop_only` adds **+0.022** and is positive in **7 of 8** sixty-day blocks, the most consistent cell in the
table. `wick` (both sides) adds +0.020, i.e. the stop's entire contribution minus a little. The target side is
not helping the combined variant; it is slightly diluting it.

**Two independent methods now say the same thing.** The option-priced run
(`reports/resting-premium-2026-12-20`) found the resting stop cut stop damage by $22,735 while the resting
target gave back $18,696. This 2-year ATR run finds the stop worth +0.022 and the target worth +0.002. Different
data, different metric, same split.

## Why the take-profit cannot help much

A 2 ATR target reached on a wick and not on the close is a trade that was going to be decided later anyway. The
close rule eventually exits it at its stop or at the flatten, and the wick rule banks exactly 2 ATR. Averaged
over 10,000 trades those outcomes nearly match, because the cases where the wick was the top of the move are
offset by the cases where the close rule went on to make more. The stop is different: a close-detected stop is
not -1 ATR, it is however far past -1 ATR the bar happened to close, which this run measures as a real loss.
Removing that overshoot is a systematic gain on every single stopped trade, not a coin flip.

## The caveat that matters, stated plainly

In the wick variants a touch is booked at exactly -1.0 or +2.0 ATR: a perfect fill at the level, no slippage.
That is the same assumption `backtest/stops_targets.py` warns about in its own header, and it is the assumption
that collapsed when it met recorded option prices in `reports/resting-premium-2026-12-20`, where charging the
stop half a spread turned +40.2 per trade into +33.9 and the whole edge into a wash. So **this table's +0.022 is
an upper bound on the stop's value, not an estimate of it.**

Also: after the project's measured 0.2 ATR option drag, every cell in the table is negative (-0.17 to -0.19).
Nothing here is a profitable system on its own. The comparison between cells is the content; the level is not.

## The five variants that were asked for

Those exact cells already ran, on the 35 days that have recorded option quotes, in
`reports/wick-target-2026-12-20`. Ranked:

| variant | per trade | paired vs live | t paired | real? |
|---|---:|---:|---:|---|
| wick_both_levelfill | +113.5 | +81.6 | 3.03 | **no** — 135 of 355 fills land above the recorded ask |
| wick_both_levelfill_cap | +69.6 | +30.9 | 1.24 | partly — clipped at the ask |
| wick_both | +61.3 | +22.5 | 0.92 | fills at the bar-end quote, not at the level |
| wick_tgt (target only) | +57.7 | +24.8 | 1.29 | one side only; 26 trades better, 49 worse |
| baseline | +31.4 | — | — | live |

The level-fill cells are the two the eye is drawn to and the two that are not executable: they pay the seller
above the offer on a majority of trades. `reports/resting-premium-2026-12-20` re-ran that economics with fills
a broker would actually give and got -3.3 per trade against live.

## Verdict

Stop pursuing the wick take-profit. Over two years it is worth +0.002 ATR per trade, and the dollar version of it
undersells winners.

**Pursue the resting stop.** It is the one component that both methods score positively, it is positive in 7 of 8
blocks over two years, it is executable as an ordinary stop order left with the broker, and it needs no change to
how take-profit works. Its value is still an upper bound until it is tested with real fills and slippage on the
recorded option days, with the target held exactly as live.
