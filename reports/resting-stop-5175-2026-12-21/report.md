# The resting stop, priced from real fills: significantly WORSE than live

Run 2026-12-21. Pre-registered in `PREREGISTRATION.md` in this folder. Script `backtest/resting_stop_sweep.py`.
Raw output: `trades.csv`, `daily.csv`, `summary.json`, `params.json`, event logs under `logs/`.

Engine `~/scalp-city-ema5`, port 8011, view 5175. 35 recorded paper days, the recorder's own bid/ask and quoted
greeks. The take-profit is untouched in every variant; only the stop changes.

## In plain words

The last two runs said the resting stop was the one good idea in all of this. Priced against real option quotes,
it is the worst result of the lot — and it is the first result in the whole investigation big enough to not be
noise.

The reason is simple and I should have seen it coming. Moving the stop to the candle's low means the stop now
fires every time price dips a toe below it. **More than half of those — 117 of 229 — were candles that dipped
through the stop and closed back above it.** Under the live rule those trades stayed open and many went on to
win. Under the resting stop they are all dead, and worse, they are dead at a bad price: when the candle only
wicked through, the option was worth LESS at the stop level than at the candle's close, so you are selling into
the dip, not out of an overshoot.

The earlier runs missed this because they only ever credited the resting stop for cutting an overshoot. They
never charged it for being triggered by a dip that recovered.

## Result

| variant | trades | net | per trade | paired vs live | t paired | better / worse |
|---|---:|---:|---:|---:|---:|---:|
| **baseline** (as live) | 337 | +10,593 | **+31.4** | — | — | — |
| rstop (capped at ask) | 358 | +5,649 | +15.8 | -31.1 | -1.77 | 170 / 40 |
| **rstop_slip** (primary cell) | 358 | +4,049 | **+11.3** | **-35.6** | **-2.01** | 155 / 48 |
| rstop_nocap | 358 | +16,281 | +45.5 | -0.3 | -0.02 | 171 / 39 |
| fill_only (decomposition) | 337 | +13,796 | +40.9 | **+9.5** | **+3.57** | 187 / 1 |

Live log for the same 35 days: **+9,432**. The baseline replay is +10,593; per `replay-vs-live-baseline` these
are not the same number and both are quoted.

**`rstop_slip` is -35.6 per trade against live with paired t -2.01.** After three days of results that all sat
inside the noise, this is the first cell that clears a t of 2 in either direction, and it goes the wrong way.

The pre-registered prediction was +10 to +30 per trade better. It is 35.6 worse. Wrong, and wrong in direction.

Ignore `rstop_nocap`: the gap between it (+45.5) and `rstop` (+15.8) is entirely the ask cap, which means the
delta extrapolation routinely prices the fill above the offer. That is the same defect as the `levelfill` cells
in `reports/wick-target-2026-12-20`, and it is not a fill a seller can get.

## Where the damage comes from

| exit | baseline | rstop_slip |
|---|---|---|
| STOP | 197 trades, -96,040 | 229 trades, **-93,199** |
| TARGET | 140 trades, +106,633 | 129 trades, **+97,248** |

Thirty-two more stops for $2,841 less stop damage — the overshoot saving is real but tiny once the wick stops
are charged honestly. And it costs eleven target exits and **$9,385** of the winners, because trades that would
have recovered to their target are now stopped out first.

By thirds of the sample it is worse than live in the first third (+17.9 against +46.8) and the middle
(-92.2 against -54.5), and only matches in the last.

## The one thing that did work, and it is not a stop rule

`fill_only` keeps live's close-based detection and changes nothing except the price the stop exit gets:
**+9.5 per trade, paired t +3.57, 187 trades better and 1 worse.** That is the most statistically solid cell
produced in four runs.

It is not implementable as written — you cannot get a resting order's price without the resting order triggering
early, which is the thing that just failed. But it points at something real and separate: **the live exit is a
market `SELL_CLOSE` that fills at the bid.** The whole +9.5 is the difference between filling at the bid and
filling somewhere between bid and ask, and it is capped at the ask by construction. Working the exit order
instead of hitting the bid is an execution change, not a strategy change, and it has nothing to do with wicks.

## Verdict

The resting stop is dead. So is the wick take-profit (`reports/wick-long-2026-12-20`: +0.002 ATR per trade) and
give-back of peak (`reports/giveback-2026-12-20`: worse at every setting). Four runs, one conclusion: **the exit
rules on 5175 are not where the money is, and every version of "react to the wick" that has been priced honestly
has come out at or below the rule already running.**

The only surviving thread is exit execution — recovering part of the spread on the way out — which is worth about
$9.50 per trade on this sample and needs a different kind of test than any of these.
