# Waiting one candle for confirmation before entering

Question: when a bot gets a signal and would buy a call or a put, does it help to wait one more candle and
enter only if that candle closes in the trade's direction?

Answer: no. Waiting one bar loses money on every version tested, and it loses it by shrinking the winners,
not by avoiding the losers.

## How it was run

`backtest/nick_parity.py`, three new variants, every recorded Webull paper day from 2026-10-14 to 2026-12-17
(45 days), replayed through the real Scalp City engine with the recorded bid/ask. Nothing in `scalpcity/` was
changed: the variants patch `Bot._evaluate_flat` inside the research process and restore it afterwards.

* `delay_1bar` — the control. The signal fires, the bot waits one 1-minute bar and enters at that bar's close
  with no condition at all. This separates the cost of being one minute late from any edge in the condition.
* `confirm_1bar` — enters only if the next bar's close is beyond the signal bar's close in the trade's
  direction (higher for a call, lower for a put).
* `confirm_1bar_body` — enters only if the next bar itself closes green for a call, red for a put.

In all three the entry price, the 1 ATR stop, the trail and the position size come from the confirmation bar,
as a live entry there would. A signal that is not confirmed is dropped, not retried. A signal on the last
allowed bar of the entry window never enters, because the confirmation bar is outside the window.

The engine is `~/scalp-city` (Scalp City V2, port 8010, view 5174): 1 ATR stop, 1.5 ATR trail armed at 0.5 ATR,
no fixed target, entries until 10:59 ET, $800 engine-wide daily loss cap.

**This is NOT the new engine.** `~/scalp-city-ema5` (port 8011, view 5175) is the copy that has been doing well:
1 ATR stop plus a 2 ATR fixed target, no trail, daily loss cap effectively off, and its own engine code
(`bot.py`, `engine.py`, `config.py` all differ). Over the 29 shared paper days in
`reports/engine-compare-2026-12-13/` the new engine made +2,948 against V2's -6,034. The run below therefore
answers the confirmation question for the OLD trail exit on V2's own recorded quotes, not for the new code.
The new engine records its own paper account to `data/webull-ema5/` (35 days, 2026-10-29 to 2026-12-18); the
same test has to be re-run there before any of this applies to it. The `nocap/` subdirectory repeats the run with the daily loss cap out of
reach, so the loss-room gate cannot mask the rule.

## Result

With the live $800 daily cap:

| variant | trades | net | per trade | win % | t | avg win | avg loss |
|---|---|---|---|---|---|---|---|
| baseline | 358 | -9,526 | -26.6 | 35.5 | -0.73 | +591 | -366 |
| delay_1bar | 322 | -30,455 | -94.6 | 30.1 | -3.01 | +541 | -368 |
| confirm_1bar | 223 | -14,621 | -65.6 | 32.3 | -1.79 | +510 | -340 |
| confirm_1bar_body | 232 | -15,703 | -67.7 | 32.3 | -1.92 | +492 | -335 |

With the cap out of reach (`nocap/`), the ordering is identical: baseline -20.8 per trade, delay_1bar -53.5,
confirm_1bar -42.3, confirm_1bar_body -46.7.

Two things are worth separating.

1. **The one-minute delay itself is expensive.** The blind control loses 68 more dollars per trade than the
   baseline. By the next close the move the trigger detected has already been paid for in the option premium.
2. **The confirmation condition adds some of that back, but not nearly all of it.** `confirm_1bar` beats the
   blind delay by 29 dollars per trade, so filtering on direction is better than waiting with no filter. It
   still ends 39 dollars per trade worse than entering on the signal bar.

## Why it loses

The win rate falls (35.5% to 32.3%) and the average winner falls (+591 to +510), while the average loser
barely improves (-366 to -340). Broken out by exit reason, baseline trail-stop winners are 233 trades for
+46,674 (+200 each) against 125 stops for -56,200 (-450 each); `confirm_1bar` is 133 trail-stop winners for
+22,899 (+172 each) against 90 stops for -37,520 (-417 each).

So confirmation does remove about a third of the stop-outs — but it removes a larger share of the runs, and it
clips what is left of each run. Entering one bar into the move puts the 1 ATR stop one bar further along, and
leaves less of the move between the entry and wherever the trail ends up taking the trade out.

Note that the trade count drops from 358 to 223. Most of that is dropped signals, not avoided losses: the
per-trade number gets worse at the same time, which is the opposite of what a real filter does.

One side split, on small samples and not to be leaned on: confirmation helps calls (-15.5 to +7.4 per trade,
97 trades) and hurts puts (-39.4 to -121.8, 126 trades). That direction matches the `calls_only` work — it is
a statement about the sample's drift, not evidence that confirmation works on calls.

## Caveats

* "One candle" here is one 1-minute bar, because the engine makes every entry and exit decision on 1-minute
  closes. The bots that stop on their own 5-minute EMA50 ATR were not given a 5-minute confirmation bar; that
  is a separate test.
* The baseline is itself a losing configuration over this window (-26.6 per trade). This answers "does waiting
  help?" relative to that baseline; it does not make anything here profitable.
* Entry and exit fills come from the recorder's snapshots under the same rule as `scripts/replay_webull.py`.
  The modeled broker charges no fees.

Files: `summary.json`, `trades.csv`, `daily.csv`, `params.json`, `logs/<variant>/`, and the same set under
`nocap/`.
