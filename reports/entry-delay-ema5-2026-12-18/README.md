# Digging into the one-bar delay — new-code engine (5175 / port 8011)

Follow-up to `reports/entry-confirm-ema5-2026-12-18/`, where waiting one bar with no condition at all
(`delay_1bar`) earned more per trade than entering on the signal bar, and earned most of what the
direction-confirmation variant earned. This asks whether that delay effect is real and where it comes from.

**It does not survive the checks.** On the same signals, with the same strike, the delay is worth about +9 per
trade, it beats the baseline on 17 of 33 days, and what is left of it comes from a handful of days and from the
engine picking a different strike after the price has moved. Nothing here justifies changing the live entry.

## What was run

`backtest/entry_confirm.py` in `~/scalp-city-ema5`, 33-34 recorded paper days of that engine's own account
(2026-10-29 to 2026-12-17), replayed through its own code and priced from its recorded bid/ask. Each entry now
also records the signal bar, the signal close, the entry underlying and the entry ATR, so a trade under one
variant can be matched to the SAME signal under another.

New variants beside the earlier four:

* `against_1bar` — the exact complement of `confirm_1bar`: enter only if the next close went AGAINST the trade's
  direction (buy the pullback). Together the two decompose `delay_1bar`.
* `delay_2bar`, `delay_3bar` — wait two or three bars, no condition, to see if the effect scales with the wait.

## Headline table (unpaired, as before)

| variant | trades | net | per trade | win % | t |
|---|---:|---:|---:|---:|---:|
| baseline | 329 | +10,463 | +31.8 | 42.2 | +0.79 |
| delay_1bar | 320 | +16,551 | +51.7 | 43.8 | +1.34 |
| delay_2bar | 305 | +13,187 | +43.2 | 44.9 | +1.05 |
| delay_3bar | 296 | +18,434 | +62.3 | 46.3 | +1.53 |
| confirm_1bar | 194 | +12,030 | +62.0 | 44.3 | +1.25 |
| against_1bar | 169 | +10,908 | +64.5 | 46.2 | +1.24 |

Two things already look wrong here. The wait does not scale — 1 bar beats 2 bars, 3 bars beats both — which is
what noise looks like, not a mechanism. And `against_1bar`, which buys only when the next candle goes the WRONG
way, scores as well as `confirm_1bar`, which buys only when it goes the right way. Both cannot be a direction
edge.

## Same-signal pairing

Each variant's trades matched to the baseline trade from the same (day, bot, signal bar), so the comparison is
the same signal under two treatments rather than two different sets of trades. 4,000-sample bootstrap on the
per-pair difference.

| variant | paired signals | mean P&L vs baseline | paired t | 95% CI | better on |
|---|---:|---:|---:|---|---:|
| delay_1bar | 298 | +18.6 | +0.69 | -33.0 to +70.4 | 138/298 |
| delay_2bar | 287 | +21.0 | +0.64 | -40.5 to +84.1 | 135/287 |
| delay_3bar | 278 | +68.5 | +1.74 | -7.6 to +147.0 | 146/278 |
| confirm_1bar | 161 | **-45.6** | -1.31 | -113.5 to +22.4 | 66/161 |
| against_1bar | 148 | +84.3 | +2.18 | +12.0 to +168.0 | 74/148 |

This reverses the confirmation story. `confirm_1bar` looked like +62 per trade against the baseline's +31.8 —
but on the very signals it accepted, entering immediately would have made about 46 dollars MORE per trade. Its
headline came from picking a better subset of signals, and the one-bar wait then gave part of that subset's
advantage away. Confirmation is a worse way to trade a signal it accepts.

The only interval that excludes zero is `against_1bar`, the pullback entry. That is one result out of five
tested on the same data; at five comparisons an isolated t of 2.18 is not a finding.

## Where the delay's money actually comes from

**Not from a cheaper option.** Restricting the pairs to those where both variants bought the SAME contract:

| variant | same-contract pairs | premium paid vs baseline | P&L vs baseline |
|---|---:|---:|---:|
| delay_1bar | 203 | +0.003 (median +0.010) | **+8.7** |
| delay_3bar | 134 | -0.015 (median -0.010) | +47.8 |
| confirm_1bar | 111 | +0.043 (median +0.060) | -14.2 |
| against_1bar | 97 | -0.037 (median -0.010) | +32.0 |

Waiting a bar does not buy the option cheaper — a third of a cent on a roughly $4 premium, and the median is
slightly dearer. So the "we are paying up at the moment the signal fires" explanation is wrong on this data.

And `delay_1bar`'s paired edge falls from +18.6 to +8.7 per trade once the strike is held fixed. Only 203 of 298
pairs bought the same contract: by the next bar the underlying has moved, so the engine picks a different strike.
Roughly half of the apparent delay edge is that reselection, not the timing. The same holds for `against_1bar`:
+84.3 unrestricted, +32.0 on the same contract.

**Not consistent across bots.** Per-trade P&L by bot shows `delay_1bar` beating the baseline on 5 of 9 bots,
with the big numbers on tiny samples (SPY-EMA50 +217 on 10 trades, QQQ-EMA50 -115 on 12). `against_1bar`'s
largest cell is QQQ-EMA50 at +410 on 6 trades. No bot family carries the effect.

**Not consistent across days.** `delay_1bar` beat the baseline on 17 of 33 days, `against_1bar` on 19 — coin
flips. The totals are decided by a few days: delay_1bar +4,500 on 2026-11-16 and -3,971 on 2026-12-10;
against_1bar -10,517 on 2026-12-10 alone, against +5,190 on 2026-11-16. The baseline's own total is just as
lopsided (+9,607 on 2026-12-10, -4,900 on 2026-10-29).

## What this means for the live engine

Leave the entry alone. The delay has no mechanism that survives inspection: it does not buy cheaper, it does not
scale with the length of the wait, it is not consistent across bots or days, and half of what is left is the
engine choosing a different strike after the move rather than the timing itself. Confirmation is worse than
entering immediately on the signals it accepts.

If any of this is worth another look, it is the strike reselection, not the delay: entering at a different
strike than the one the signal bar would have picked is doing measurable work in these numbers and can be tested
directly, with no delay at all.

## Caveats

* Pairing matches on (day, bot, signal bar). The bot's trigger state can diverge between variants after a
  dropped trade, so a variant occasionally produces signals the baseline never had; those are unpaired and
  excluded from the paired tables (298 of 320 delay_1bar trades paired).
* While a bot is waiting out the delay it ignores any new signal on those bars.
* Replay baseline over these days is +10,463 against the live engine's +9,292 (13% apart on the total, much
  worse per day). Modeled broker charges no fees.

Files: `summary.json`, `trades.csv` (now with `signal_time`, `signal_close`, `entry_und`, `entry_atr`),
`daily.csv`, `params.json`, `logs/<variant>/`.
