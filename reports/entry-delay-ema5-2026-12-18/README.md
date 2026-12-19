# Waiting for confirmation before entry — audited rerun, new-code engine (5175 / port 8011)

Third pass. The first run compared different sets of trades and made confirmation look good. This one audits the
harness, adds three stronger versions of the idea, matches every trade to the SAME signal under the baseline,
and uses a day-level bootstrap because trades inside one day move together.

**Result: every confirmation rule tested loses money against entering immediately on the same signal, and the
5-minute version loses significantly.** The plain delay (no condition) is positive but inside the noise.

## Harness audit

Three checks on whether the test itself is right.

1. **The delay fires on the right bar.** Of 1,845 trade rows, every entry is exactly N bars after its signal
   bar, except 4 rows where the recorded data is missing a minute (so "one bar later" is two minutes of clock on
   2026-11-20 SPY-RANGE and 2026-12-14 SPY-EMA50). Every row of `confirm_1bar`, `confirm_1bar_body` and
   `against_1bar` satisfies that variant's stated condition: 0 violations out of 573.
2. **The replay matches live where the same trade exists.** 197 of 329 replay baseline trades match a live trade
   on day, bot and entry minute; 195 of those bought the same contract, the entry premium agrees to -0.003 on
   average (median 0.000), and P&L differs by +7.1 per trade on average. Where the replay takes the same trade,
   it prices it as live did.
3. **But the replay and live do not take the same trades.** 132 replay trades have no live counterpart and 97
   live trades have no replay counterpart — live restarts, stale-data gates, rejected orders and data gaps.
   Spread across every bot. This is the real limit on all of these numbers, and it is unchanged from the earlier
   runs.

## Variants

Beside `baseline`, `delay_1bar/2bar/3bar`, `confirm_1bar`, `confirm_1bar_body` and `against_1bar` (the pullback
complement), three stronger statements of "make sure it is moving our way":

* `confirm_high` — the next close must clear the signal bar's HIGH for a call, its LOW for a put. A real
  breakout confirmation, not merely a higher close.
* `confirm_atr0.25` — the next close must be beyond the signal close by 0.25 x the 1-minute ATR at the signal,
  so one tick does not count.
* `confirm_5m` — wait for the next 5-minute candle to close, and enter only if that close is beyond the signal
  close in the trade's direction. The 5-minute reading of "wait one more candle".

## Unpaired table (what the first run showed)

| variant | trades | net | per trade | win % | t |
|---|---:|---:|---:|---:|---:|
| baseline | 329 | +10,463 | +31.8 | 42.2 | +0.79 |
| delay_1bar | 320 | +16,551 | +51.7 | 43.8 | +1.34 |
| delay_2bar | 305 | +13,187 | +43.2 | 44.9 | +1.05 |
| delay_3bar | 296 | +18,434 | +62.3 | 46.3 | +1.53 |
| confirm_1bar | 194 | +12,030 | +62.0 | 44.3 | +1.25 |
| confirm_1bar_body | 200 | +10,755 | +53.8 | 44.0 | +1.12 |
| against_1bar | 169 | +10,908 | +64.5 | 46.2 | +1.24 |
| confirm_high | 137 | +8,628 | +63.0 | 44.5 | +1.04 |
| confirm_atr0.25 | 126 | +4,239 | +33.6 | 42.9 | +0.56 |
| confirm_5m | 199 | +3,224 | +16.2 | 45.7 | +0.33 |

Note what happens to the dollars as the confirmation gets stricter: `confirm_high` +8,628 and
`confirm_atr0.25` +4,239 both make LESS than the baseline's +10,463, and `confirm_5m` makes +3,224. The
per-trade number stays high only because the trade count falls. A filter that improves the average while
cutting the total is removing good trades along with bad ones.

## Same-signal comparison, day-level bootstrap

Each variant's trade matched to the baseline trade from the same (day, bot, signal bar). The bootstrap resamples
whole days, not individual trades, because trades inside one day share the same market.

| variant | paired signals | per trade vs baseline | 95% CI | net vs baseline |
|---|---:|---:|---|---:|
| delay_1bar | 298 | +18.6 | -44.9 to +83.6 | +6,088 |
| delay_2bar | 287 | +21.0 | -55.3 to +96.2 | +2,724 |
| delay_3bar | 278 | +68.5 | -21.3 to +154.9 | +7,971 |
| confirm_1bar | 161 | **-45.6** | -124.5 to +31.5 | +1,567 |
| confirm_1bar_body | 166 | **-45.8** | -121.6 to +28.4 | +292 |
| confirm_high | 111 | **-40.8** | -145.8 to +51.2 | -1,835 |
| confirm_atr0.25 | 102 | **-67.4** | -189.6 to +43.3 | -6,224 |
| confirm_5m | 165 | **-267.5** | **-361.6 to -166.2** | -7,239 |
| against_1bar | 148 | +84.3 | +3.6 to +174.8 | +445 |

Every version of "wait for the candle to confirm" is negative on the signals it accepts. The strongest one,
`confirm_5m`, is the clearest: -267 per trade with a confidence interval that does not reach zero. Waiting for a
5-minute candle to confirm costs about a quarter of the move, because by then the option has already repriced.

`confirm_high` and `confirm_atr0.25` are the two best-formed versions of the idea — demand a real move, not a
tick — and both are negative. Making the confirmation stricter makes it worse, not better. That is the pattern a
genuine cost looks like.

The only interval that excludes zero on the good side is `against_1bar`, which does the opposite of confirming:
it buys when the next candle goes the WRONG way. One positive out of nine tests on the same 33 days, and it
collapsed from +84 to +32 per trade when the strike was held fixed in the previous pass.

## Why the per-trade number rises while the dollars fall

Confirmation is a selection device. The signals that pass it are better than average signals — that is why the
unpaired per-trade number looks good. But for each of those signals, entering one candle later is worse than
entering immediately, by 40 to 270 dollars depending on how long you wait. The filter picks a good subset and
then charges you for the delay. Because it also throws away half the trades, the account ends with less.

## What would change my mind

A paired per-trade difference that is positive, across both halves of the sample and across more than a few
bots, on a condition that gets BETTER as it gets stricter. The data shows the opposite on all three counts. The
honest residual uncertainty is the 132 replay trades that live never took and the 97 live trades the replay
never took — a live forward test on the paper account is the only way to settle that part, and the engine's own
recorded days cannot.

## Caveats

* 33-34 days, one engine, one sample period. Everything here is about a fixed 2 ATR target with no trail; the
  same test on V2's trailing exit gave different numbers (`~/scalp-city/reports/entry-confirm-2026-12-18/`).
* Nine variants were tested against one baseline on one dataset. An isolated positive among nine is expected by
  chance; the negative results repeating across every confirmation flavour is the more reliable signal.
* While a bot waits out a delay it ignores new signals on those bars. Modeled broker charges no fees.

Files: `summary.json`, `trades.csv` (with `signal_time`, `signal_close`, `entry_und`, `entry_atr`),
`daily.csv`, `params.json`, `logs/<variant>/`.
