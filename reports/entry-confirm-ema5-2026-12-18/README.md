# Waiting one candle for confirmation — new-code engine (5175 / port 8011)

Question: when a bot gets a signal and would buy a call or a put, does it help to wait one more candle and enter
only if that candle closes in the trade's direction?

On this engine the answer is yes per trade — but the control variant shows the gain is mostly from entering one
minute later, not from knowing the direction, and the whole effect is inside the noise over 34 days.

## What was run

`backtest/entry_confirm.py` in `~/scalp-city-ema5`: the engine behind view 5175, port 8011, launched by
`run_newcode.sh` with `--daily-loss 1000000` — 1 ATR stop plus a 2 ATR fixed target, no trailing stop, the loss
cap effectively off. Every recorded paper day of that engine's own account, 2026-10-29 to 2026-12-17 (34 days),
replayed through its own engine code and priced from the bid/ask its recorder saved in `data/webull-ema5/`.
Nothing in `scalpcity/` was changed: the variants patch `Bot._evaluate_flat` in the research process only.

* `baseline` — enter at the close of the signal bar, exactly as live.
* `delay_1bar` — **the control.** Wait one 1-minute bar, enter at that close with no condition at all.
* `confirm_1bar` — enter only if that close is beyond the signal bar's close in the trade's direction.
* `confirm_1bar_body` — enter only if that bar itself closes green for a call, red for a put.

Entry price, stop, target and size all come from the confirmation bar. An unconfirmed signal is dropped, not
retried.

## Result

| variant | trades | net | per trade | win % | t | avg win | avg loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 329 | +10,463 | +31.8 | 42.2 | +0.79 | +744 | -489 |
| delay_1bar (control) | 320 | **+16,551** | +51.7 | 43.8 | +1.34 | +708 | -458 |
| confirm_1bar | 194 | +12,030 | **+62.0** | 44.3 | +1.25 | +697 | -444 |
| confirm_1bar_body | 200 | +10,755 | +53.8 | 44.0 | +1.12 | +685 | -443 |

Read it in this order, because the headline is misleading on its own.

1. **The control gets two thirds of the gain.** Waiting one bar with no condition is worth +19.9 per trade.
   Adding the direction condition is worth a further +10.3. The story "we wait so we know the market is moving
   our way" is not what produces most of this; being one minute later is.
2. **The best dollar total is the control, not the filter.** `delay_1bar` makes +16,551 while keeping 320 of
   329 trades. `confirm_1bar` has the better per-trade number but makes 4,521 dollars less, because it throws
   away 135 trades. 210 of 420 signals failed confirmation — about half.
3. **None of this is statistically established.** The best t is +1.34. 34 days, 329 baseline trades. The gap
   between baseline and `confirm_1bar` is well inside the noise.

## Why it helps here, when it hurt on V2

The same three variants on `~/scalp-city` (V2: 1 ATR stop, 1.5 ATR trail armed at 0.5 ATR) lost money —
baseline -26.6 per trade, confirm_1bar -65.6. See `reports/entry-confirm-2026-12-18/` in that repo.

The exit structure is the reason. On V2 the money comes from runs that the trail rides out, so entering a bar
late clips the run: average win fell from +591 to +510 there. This engine takes a fixed 2 ATR target, so a late
entry does not shorten the run — the target is a fixed distance from wherever the entry happens. What the delay
does instead is skip some entries that were about to reverse: stops fall from 192 trades at -483 each to 110 at
-429 each, while the average win barely moves (+744 to +697).

So this is not a general finding about confirmation. It is a finding about a fixed-target exit, and it would
have to be re-checked against any exit change.

## Checks and caveats

* **Replay fidelity.** Over the same 34 days the live engine's realized P&L was +9,292 against the replay
  baseline's +10,463, about 13% apart. Individual days differ much more (2026-11-06: live -8,570, replay -488;
  2026-10-29: live -1,360, replay -4,900), because live had real sandbox fills, retries and partial fills while
  the replay buys at the recorded ask and sells at the recorded bid. Day-level agreement is poor; use the
  totals, not any single day.
* **The edge is all in puts.** Baseline calls -15.6 per trade against puts +76.6; with confirmation, calls +2.2
  and puts +102.2. Every variant is near zero or negative on calls. That is a statement about this sample's
  drift, not about confirmation.
* **Trade count.** `confirm_1bar` cuts trades by 41%. Per the standing rule that fewer trades is a workaround
  rather than a fix, note that the per-trade number here does improve — but the dollar total does not beat the
  control that keeps the trades.
* The modeled broker charges no fees. "One candle" is one 1-minute bar, because the engine decides on 1-minute
  closes; the 5-minute EMA50 bots were not given a 5-minute confirmation bar.

Files: `summary.json`, `trades.csv`, `daily.csv`, `params.json`, `logs/<variant>/`.
