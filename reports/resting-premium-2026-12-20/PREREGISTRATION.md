# Pre-registration: a resting premium limit as the take-profit (the implementable form of the wick exit)

Written 2026-12-20, BEFORE the run. Engine: `~/scalp-city-ema5`, port 8011, view 5175 — 1 ATR stop, 2 ATR fixed
target on the underlying, no trail. Data: `data/webull-ema5/`, 35 recorded days, the recorder's own bid/ask.

## Why this run exists

`reports/wick-target-2026-12-20` found that reacting to the bar's extreme beats the close-based rule
(+61.3 vs +31.4 per trade) but is not implementable: the engine only sees finished 1-minute bars, and an options
broker cannot hold a resting order on an UNDERLYING level. Reece has accepted that the stop must react to wicks
too, so the asymmetry objection is settled; what remains is execution.

This tests the form a broker can actually hold.

## The rule

At entry, convert both underlying distances into option prices with the delta the recorder quoted for that
contract at the entry fill, and leave the orders resting:

```
target_premium = entry_price + delta_entry x (2 ATR distance)      resting LIMIT SELL
stop_premium   = entry_price - delta_entry x (1 ATR distance)      resting STOP
```

Detection is the underlying's bar extreme, because that is when a resting order would have been hit. The
important difference from the previous run is the FILL: a resting limit fills AT ITS OWN PRICE. The earlier run
had to guess what the option was worth mid-bar; here the price is the one we set.

## Variants

| name | target | stop | stop fill |
|---|---|---|---|
| `baseline` | close, 2 ATR underlying | close, 1 ATR underlying | bar-end quote (as live) |
| `rest_tgt` | resting limit at `target_premium` | close, as live | bar-end quote |
| `rest_both` | resting limit at `target_premium` | resting stop at `stop_premium` | at `stop_premium` |
| `rest_both_slip` | resting limit at `target_premium` | resting stop at `stop_premium` | `stop_premium` minus half the exit snapshot's quoted spread |

`rest_both_slip` is the honest cell: a stop order becomes a market order when touched, so it fills at or worse
than its level, while a limit sell fills at its level or not at all.

## Stated in advance

**Primary comparison: `rest_both_slip` vs `baseline`, paired dollars per trade and its t.**

**Prediction:** `rest_both_slip` lands between baseline and the `wick_both` result of the previous run, i.e.
somewhere around +40 to +55 per trade, and does NOT reach t = 2 on 35 days. Grounds: it is the same economics as
`wick_both` with a known fill instead of a guessed one, and `wick_both` only managed paired t 0.92.

**What would change my mind:** `rest_both_slip` beating baseline with paired t above 2 and the sign holding in
all three thirds of the sample.

## Known limits, stated before the numbers

1. **Detection is still only as fine as a 1-minute bar.** If the underlying touched the level and came back
   inside one minute without the bar extreme recording it, the fill is missed. That understates the fill rate,
   so it biases AGAINST the rule — the safe direction.
2. `delta_entry` is frozen at entry. A real call's delta rises as it wins, so the option would usually be worth
   more than `target_premium` when the underlying reaches the target. The limit therefore sells slightly cheap:
   conservative for the target, and NOT conservative for the stop, where the same effect means the option may be
   worth more than `stop_premium` when the stop level is touched.
3. A resting limit assumes a fill at the level with no queue risk. In a 1-contract-deep 0DTE book that is
   optimistic for size 10.
4. 35 days. Per-trade t below ~2 will be called noise, as in the previous run.
