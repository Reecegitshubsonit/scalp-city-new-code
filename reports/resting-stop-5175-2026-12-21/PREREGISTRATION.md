# Pre-registration: a resting STOP order, with real fills, take-profit untouched

Written 2026-12-21, BEFORE the run. Engine: `~/scalp-city-ema5`, port 8011, view 5175.
Data: `data/webull-ema5/`, 35 recorded paper days, the recorder's own bid/ask and quoted greeks.

## Why

Two runs now agree that the stop is the only part of the intrabar idea that pays:

- `reports/resting-premium-2026-12-20`: the resting stop cut stop damage by $22,735, while the resting target
  gave back $18,696, so the pair netted to a wash.
- `reports/wick-long-2026-12-20`: over 524 trading days in ATR units, stop-only is +0.022 per trade and positive
  in 7 of 8 sixty-day blocks; target-only is +0.002, i.e. nothing.

Both scored the stop with a perfect fill at the level. This run prices it from the recorded option quotes
instead. **The take-profit is left exactly as live** — 2 ATR on the underlying, checked on the bar close, filled
at the bar-end quote. Only the stop changes.

## The rule

Detection: the stop fires when the bar's extreme touches `stop_und` (low for a CALL, high for a PUT), which is
when a resting stop order would have been hit.

Fill: a stop order becomes a market order when touched, so it is priced from the option's bid at that bar's end,
corrected back to what the option was worth when the underlying was at the stop level, using the delta the
recorder quoted for that contract:

```
add  = delta x sgn x (stop_und - close of the exit bar)        sgn = +1 CALL, -1 PUT
fill = bid + add                     never above the quoted ask
```

The correction is **not clamped at zero**. When the bar merely wicked through the stop and closed back the right
side of it, `add` is negative and the fill is worse than the bar-end bid. That is the real cost of being stopped
on a wick, and clamping it would hide exactly the case this run exists to measure.

## Variants

| name | stop detection | stop fill | target |
|---|---|---|---|
| `baseline` | close | bar-end quote | live |
| `rstop` | bar extreme | delta-corrected, capped at ask | live |
| `rstop_slip` | bar extreme | the same, minus half the quoted spread | live |
| `rstop_nocap` | bar extreme | delta-corrected, not capped | live |
| `fill_only` | close (as live) | delta-corrected | live |

`rstop_slip` is the **primary cell**: a market order crosses the spread. `fill_only` is the control that
separates "better fill" from "earlier detection"; it is not physically consistent and is reported only as a
decomposition.

## Stated in advance

**Primary comparison: `rstop_slip` vs `baseline`, paired dollars per trade and its t.**

**Prediction:** `rstop_slip` beats baseline by +10 to +30 per trade and does NOT reach paired t = 2 on 35 days.
Grounds: the ATR run puts the stop's gross value at +0.022 ATR per trade, and half a spread on a 0DTE option is a
large fraction of that; the sample is the same 35 days that produced paired t 0.92 and -0.12 in the two previous
dollar runs.

**What would change my mind:** paired t above 2 with the sign holding in all three thirds of the sample.

## Known limits, stated before the numbers

1. Detection is only as fine as a 1-minute bar; a touch that the bar extreme did not record is missed, which
   biases against the rule.
2. `delta` is the recorder's quoted value near the exit, not at the instant of the touch.
3. A stop order's real fill in a thin 0DTE book for size 10 can be worse than one half-spread. `rstop_slip` is
   therefore still optimistic.
4. 35 days. Per `replay-vs-live-baseline`, the replay baseline is not the live P&L; both are reported.
