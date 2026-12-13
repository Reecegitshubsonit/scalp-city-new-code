# Scalp City paper-trade audit, 2026-12-10

> **Retraction, 2026-12-13.** Recommendation 1 below (fix the stop overshoot) was tested in
> `reports/intrabar-stop-2026-12-13/` and **failed**. An intrabar stop does cut the realised stop
> distance from -1.468 ATR to -1.128 and the average stop loss from -450 to -324, but net per
> trade goes from -32.0 to -58.3 (t = -2.42): stop exits rise from 114 to 158 and the average
> trail exit falls from +193 to +142, because the trades the close-based rule held through a wick
> were not losers. Every tighter stop is worse as well. Sections 3 and the "about 76 per trade"
> figure in it should be read as the size of the overshoot, not as recoverable money.

All numbers in this file come from the two live engines' own event logs. Nothing is estimated.

Scripts (read-only, no broker calls, `scalpcity/` untouched):

- `backtest/paper_audit.py` -> `trades.csv`, `daily.csv`, `summary.md`, `summary.json`
- `backtest/paper_slices.py` -> `slices.md`, `slices.json`
- `backtest/signal_edge.py` -> `signal-edge.md`, `signal-edge.json`

Sources: `~/scalp-city/logs/*-live.jsonl` (main engine, port 8010, Scalp City V2: 1 ATR stop,
1.5 ATR trail armed at 0.5 ATR, no fixed target) and `~/scalp-city-ema5/logs-ema5/*-live.jsonl`
(second engine, port 8011, pre-V2 code: 1 ATR stop, 2 ATR fixed target). Main: 43 days,
2026-10-09 to 2026-12-10. Second engine: 29 days, 2026-10-29 to 2026-12-10. 1,023 closed trades.

## Headline

| scope | trades | net | per trade | t | win % | break-even win % needed | avg win | avg loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| everything | 1023 | -26,577 | -25.98 | -1.39 | 37.3 | 40.3 | 522 | -353 |
| era D, main engine (V2, the rules live now) | 148 | -1,127 | -7.6 | -0.11 | 35.1 | 35.8 | 786 | -437 |
| era D, second engine (V1 target) | 170 | -2,636 | -15.5 | -0.24 | 38.2 | 39.4 | 840 | -545 |

Era D is 2026-11-11 onward, the first day V2's trail was live (commit b069ec6).

The pooled -26,577 is not one strategy's result. Trade counts per day fall from about 40-70 in
October to 3-12 in December because the rules changed five times. Split by the dates those rules
went live (`slices.md`):

| era | rules added | trades | net | per trade | t |
|---|---|---:|---:|---:|---:|
| A 10-09..10-27 | base | 392 | -8,530 | -21.8 | -1.33 |
| B 10-28..11-05 | 5-minute EMA50 bots | 239 | -1,780 | -7.4 | -0.22 |
| C 11-06..11-10 | trend filter, failed-breakout memory, 11:00 cutoff, loss cap | 74 | -12,504 | -169.0 | -2.29 |
| D 11-11..now | V2 trail, no fixed target | 318 | -3,763 | -11.8 | -0.25 |

## 1. The current code is not "no edge". It is break-even, measured on 148 trades.

Era D on the main engine is -7.6 per trade with t = -0.11, and the win rate (35.1%) sits almost
exactly on the win rate the payoff needs (35.8%). 148 trades cannot separate -7.6 per trade from
zero; the standard error per trade is around 70. The same holds for every slice inside it: no bot,
hour, side or ticker in era D reaches |t| = 2.2 except SPY-VWAP (14 trades) and QQQ-EMA50 (6
trades), which are too small to act on.

"Some days are garbage, some days are great" is what a zero-edge system with a long right tail
looks like. 33.3% of all trades (341 of 1,023) never saw the underlying move 0.25 ATR in their
favour; those cost -103,316. The 376 trades whose underlying ran 2 ATR or more made +191,664.
Day-to-day result is decided by how many of the day's trades landed in the right tail.

## 2. The entry signals carry no timing edge. (`signal-edge.md`)

Every real entry was replayed on the recorded Webull 1-minute closes under V2's exit rule, scored
in ATR units (R), and compared against the same rule started from every other minute of
09:30-10:59 on the same day, same ticker, same side.

| scope | signal n | signal mean R | signal t | control mean R | edge |
|---|---:|---:|---:|---:|---:|
| all | 873 | +0.230 | 2.59 | +0.215 | +0.016 |
| era D | 317 | +0.146 | 1.20 | +0.405 | -0.259 |
| era D main | 147 | +0.170 | 0.90 | +0.749 | -0.579 |

The signal's +0.23 R looks positive on its own, but a coin-flip entry at a random minute of the
same window on the same day and side scores +0.215 R. The entry rules add +0.016 R, which is
noise. In era D the control scores better than the signal. Per bot, only QQQ-RANGE (+0.34) and
QQQ-VWAP (+0.31) beat their control, on 95 and 96 trades; IWM-RANGE, SPY-RANGE and QQQ-EMA50 are
worse than random by a similar margin. That is scatter, not skill.

The positive R of both signal and control is the exit rule's convexity: a 1 ATR capped loss
against an uncapped trail. The entries are not what makes it positive.

## 3. Where the money actually goes: the stop fills 1.54 ATR away, not 1.0.

The stop is specified as 1 ATR, checked on `bar.close`. Measured from the logs, at a stop exit the
underlying has moved this far against the trade:

| scope | stops | mean R at stop | median |
|---|---:|---:|---:|
| all | 621 | -1.544 | -1.343 |
| era D main | 64 | -1.563 | -1.288 |
| era D second engine | 108 | -1.624 | -1.391 |
| IWM | 237 | -1.635 | |
| QQQ | 183 | -1.503 | |
| SPY | 201 | -1.476 | |

Stops are 61% of all trades (621 of 1,023) and the average stop loses -356 (era D main: -504).
Scaling that loss by 1.0/1.544 gives about -231 instead, roughly 125 less per stopped trade and
about 76 per trade overall. That linear scaling is an approximation, because option P&L in the
underlying is not linear, but the per-trade deficit to fix is only 26, so the overshoot alone is
larger than the entire shortfall. This is the biggest single lever in the data and it is an
execution defect, not a strategy filter: it changes no entry and removes no trade.

## 4. The spread is the rest of it.

Fills priced at the quote mid instead of the actual fills:

| scope | realized per trade | per trade at mid | round-trip half-spreads per trade | median hold |
|---|---:|---:|---:|---:|
| all | -26.0 | -22.3 | 20.3 | 7 min |
| era D main | -7.6 | +0.1 | 29.2 | 8 min |
| era D second engine | -15.5 | -13.5 | 22.6 | 7 min |

Era D on the main engine is break-even at the mid and loses 7.6 crossing the quote. 982 of 1,023
entries were in options whose spread was under 2% of mid, so there is no wide-spread subset to
avoid; the cost is in paying it twice on a 7-minute hold.

## 5. Things that look like signal but are not

- **Side.** Era D main: PUT +67.8 per trade (77), CALL -89.4 (71). Pooled, CALL -34.9 (473),
  PUT -18.3 (550). The `nick-parity-2026-12-04` study already showed that a side preference tracks
  which way QQQ went over the sample, not an edge.
- **Clock.** Pooled, 09:30-09:39 entries are -153.8 per trade over 128 trades (t = -2.48) and
  10:10-10:19 are +257.1 over 73 (t = +2.47). Era D main: hour 09 is -164.2 (59 trades, t = -1.58),
  hour 10 is +96.2 (89, t = +1.02). Neither reaches significance after the era split, and with 39
  ten-minute buckets tested one bucket at |t| = 2.5 is expected by chance.
- **Day of week.** Wed -112.1 and Fri -68.8 pooled. Friday is also the only DTE-3 day (Monday
  expiry), so the two are the same column. 248 Friday trades, t = -1.90. Not actionable yet.
- **Trade number in day.** Trades 1-3 lose, 4+ win. Trades 4+ only exist on high-activity days, so
  this is a day effect, not a sequence effect.

## 6. Blocked entries

The filters already block far more than they pass. Over the two engines: 732 `FAILED_BREAKOUT_HOLD`,
865 `COOLDOWN`, 607 `CHOP_SQUEEZE`, 847 `OUTSIDE_WINDOW`, 132 `TREND_FILTER_SKIP`, against 1,023
filled trades. There are also 462 `ORDER_FAILED` (354 main, 108 second engine).

`ORDER_FAILED` is not an execution problem. Grouping the reason text on the November and December
main-engine logs: **254 are `LOSS_ROOM`** and only **43 are `NO_FILL`**. The engine-wide loss cap
refuses the entry before it is placed, and that refusal is logged as a failed order. So the loss
cap, not the option chain, removes most blocked entries, and `LOSS_ROOM` silently reshapes the
sample: entries are dropped exactly when the day is already down, which is a day-selection filter
nobody chose. The `dte-compare/2026-12-01` run shows the same thing from the other side,
66-68 `LOSS_ROOM` blocks against 9 filled trades with the cap on, 19 with it off.

## 7. The option chain itself has little left to fix

`scalpcity/contracts.py` picks `atm_strike() = round(price)` and `next_trading_day()` for expiry:
always the nearest-dollar strike, always 1 DTE (3 on a Friday). Three separate studies say both
choices are already right.

**Strike.** `moneyness-cost-2026-11-17` priced the hurdle `COST_R = quoted spread / realised
premium response per 1 ATR` across roughly +/-10 strikes on every paper day. ATM is the cheapest
or tied-cheapest cell on all three tickers: SPY 0.073 (one strike in the money doubles it to
0.137, because the quote goes 0.010 to 0.020), QQQ 0.107 against 0.104 one or two strikes in
(inside noise), IWM 0.356 and worse at every in-the-money bucket. Far out of the money is much
worse (0.169 / 0.214 / 0.596): realised delta collapses to 0.13-0.24 while the spread stays put.
Nick's "$2 ITM" rule is 0.3% of a $660 QQQ, so delta measures 0.496 there, not the 0.65 assumed.

The live fills in this audit agree. Round-trip quoted spread as a share of the premium paid, and
the same spread expressed in ATR of the underlying:

| ticker | trades | spread per trade | premium paid | spread as % of premium | $ of P&L per 1 ATR | round-trip hurdle in ATR |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 304 | 14.9 | 3,363 | 0.44% | 245 | **0.061** |
| QQQ | 311 | 27.7 | 5,147 | 0.54% | 413 | **0.067** |
| IWM | 408 | 18.7 | 1,573 | 1.19% | 115 | **0.162** |

**IWM is 2.5 times the hurdle of SPY and QQQ, and it is 40% of all trades** (408 of 1,023,
-8,246). At 10 contracts an IWM trade also moves only $115 per ATR against QQQ's $413, so the
three tickers are not carrying comparable risk despite the same contract count. Equalising that
would make things worse, not better, while IWM's signal edge is zero: it would scale an IWM
trade's outcome by about 3.6x in both directions.

**Expiry.** `dte-compare/2026-12-01` ran the same signals on 0 DTE and 1 DTE contracts on one day
with real Webull option bars. Cap off: 1 DTE +4,526 over 19 trades, 0 DTE +4,266 over the same 19.
Measured ATM half-spreads were 0.005 on 0 DTE against 0.01 on QQQ/SPY 1 DTE, so 0 DTE is slightly
cheaper and slightly worse after the move. One day, and not evidence either way.

**So the chain answer is: nothing to fix on strike or expiry.** The two option-side costs that are
real are the ones in sections 3 and 4, and both are about *when* the order is sent, not *which*
contract: the stop fills 0.55 ATR past its level, and the round trip crosses the quote twice on a
7-minute hold.

## What the data supports doing next

1. Fix the stop overshoot, which means *where the stop is checked, not how far away it sits*. The
   overshoot beyond the 1 ATR level is flat across volatility regimes: 0.570 / 0.592 / 0.526 /
   0.523 ATR across the four entry-ATR buckets, 0.639 on IWM, 0.510 QQQ, 0.484 SPY, median 0.345
   overall. Because it does not shrink with the stop distance, moving the stop closer makes it a
   larger share of the loss: a 0.5 ATR stop checked the same way would still fill about 1.05 ATR
   out. Measure the fix with a replay variant on the 35 recorded Webull days
   (`backtest/nick_parity.py` already does this): intrabar stop on the 1-minute low/high instead of
   `bar.close`, with the realized option quote. That is the only change in the data whose size
   (about 76 per trade) exceeds the shortfall (26 per trade).
2. Stop adding entry filters. Section 2 says the entries carry no information; a filter on a
   no-information signal can only cut sample size, and `nick-parity-2026-12-04` already tested ten
   rule variants and promoted none.
3. Decide what `LOSS_ROOM` is for. It blocks 254 entries against 1,023 fills and it blocks them on
   the days already down, so it changes which days the strategy is measured on. Either accept it as
   a risk control and exclude its days from edge measurement, or lift it in replay to see the
   unfiltered sample.
4. Treat 148 era-D trades as too few to tune on. Every candidate rule should be judged on the 35-day
   replay with both halves of the sample, as the game plan requires, not on the live log.

## What is not in this report

- Nothing was changed in `scalpcity/`, and no engine was restarted.
- `ORDER_FAILED` entries are counted but not analysed; what the signal would have done is unknown.
- 2026-12-10 is a partial day (4 trades on the main engine) and is included.
- The replay in `signal_edge.py` applies V2's rule to every era's trades, so its per-trade R is not
  comparable to live P&L across eras A-C; the signal-versus-control comparison inside each scope is
  unaffected, because both sides use the same rule.
