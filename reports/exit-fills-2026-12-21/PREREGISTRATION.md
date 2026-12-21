# Pre-registration: exit (and entry) execution — working the order instead of hitting the quote

Written 2026-12-21, BEFORE the run. Engine `~/scalp-city-ema5`, port 8011, view 5175.
Data: `data/webull-ema5/`, 35 recorded paper days, the recorder's own bid/ask.

## Why

`reports/resting-stop-5175-2026-12-21` killed the resting stop (-35.6 per trade, paired t -2.01) but left one
cell standing: changing only the PRICE a stop exit gets, with live timing untouched, was +9.5 per trade with
paired t +3.57, 187 trades better and 1 worse. That is the most solid number in four runs and it is an execution
effect, not a strategy effect.

`scalpcity/broker.py` is explicit: "Fills at the quote: buys at the ask, sells at the bid." So the engine pays
the full spread on both legs of every trade. This run asks what part of that is recoverable.

## Variants

| name | entry fill | exit fill |
|---|---|---|
| `baseline` | ask (as live) | bid (as live) |
| `exit_mid_ideal` | ask | mid, always |
| `exit_mid_1bar` | ask | limit at mid; see below |
| `entry_mid_1bar` | limit at mid; see below | bid |
| `both_mid_1bar` | limit at mid | limit at mid |

The `_1bar` rule is the honest one. A limit at the mid only fills if the market comes to it, so:

- **exit**: post a sell limit at this bar's mid. If the NEXT recorded quote's bid is at or above that limit, it
  filled at the limit. Otherwise it did not, and the position is sold at the next quote's bid — one minute later
  and usually worse.
- **entry**: post a buy limit at this bar's mid. If the next quote's ask is at or below the limit, it filled
  there. Otherwise buy at the next quote's ask.

`exit_mid_ideal` is the ceiling: every exit gets the mid with no delay risk at all. It is not achievable and is
reported to bound the size of the prize.

## Stated in advance

**Primary comparison: `exit_mid_1bar` vs `baseline`, paired dollars per trade and its t.**

**Prediction:** the prize is small and roughly equal to one half-spread per trade. `Settings.half_spread` is
SPY 0.005, QQQ 0.010, IWM 0.010, which on 10 contracts is $5 to $10 per trade, and the previous run's +9.5 sits
exactly in that band. So `exit_mid_ideal` should come in near +8 to +12 per trade, and `exit_mid_1bar` should be
**worse than `exit_mid_ideal` and possibly worse than baseline**, because one minute of adverse movement on a
0DTE option is larger than half a spread. I expect the delay to eat the whole prize.

**What would change my mind:** `exit_mid_1bar` beating baseline with paired t above 2 and the sign holding in all
three thirds.

## Known limits, stated before the numbers

1. A limit that fills only when the next bid reaches it ignores queue position. In a thin 0DTE book a size-10
   order at the mid may not fill even when the quote touches it, so fills here are optimistic.
2. When the limit misses, the model sells at the next quote's bid and does not re-run the stop or target logic
   over that extra minute. The position's path is unchanged; only the fill price moves.
3. Entry delay does not move the stop or target, which are set from the signal bar's close. A real missed entry
   limit might also change whether the trade is taken at all.
4. 35 days. Per `replay-vs-live-baseline`, the replay baseline is not the live P&L; both are reported.
