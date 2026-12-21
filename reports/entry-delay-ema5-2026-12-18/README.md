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

## Fourth pass: code proof, the reversal question, and a fairer verdict

### The code, traced against the raw bars

2026-10-29, QQQ-VWAP, PUT signal on the bar ending 09:55 (close 713.04, high 713.64, low 713.01):

| bar end | open | high | low | close |
|---|---:|---:|---:|---:|
| 09:55 (signal) | 713.19 | 713.64 | 713.01 | 713.04 |
| 09:56 | 713.01 | 713.49 | 712.65 | 712.77 |
| 09:57 | 712.75 | 713.62 | 712.69 | 713.19 |
| 09:58 | 713.11 | 713.73 | 712.58 | 713.71 |

| variant | entry bar | entry underlying | premium | exit | P&L |
|---|---|---:|---:|---|---:|
| baseline | 09:55 | 713.04 | 4.57 | 09:59 STOP | -910 |
| delay_1bar | 09:56 | 712.77 | 4.52 | 09:59 STOP | -860 |
| delay_2bar | 09:57 | 713.194 | 4.79 | 09:59 STOP | -1,130 |
| delay_3bar | 09:58 | 713.71 | 4.39 | 09:59 STOP | -310 |
| confirm_1bar | 09:56 | 712.77 | 4.52 | 09:59 STOP | -860 |
| confirm_high | 09:56 | 712.77 | 4.52 | 09:59 STOP | -860 |
| against_1bar | no trade (the next close went in favour, so there was no pullback to buy) | | | | |
| confirm_5m | no trade (the 10:00 close was not below the signal close) | | | | |

Each entry lands on the stated bar at that bar's close. `confirm_high` fired because 712.77 is below the signal
bar's low of 713.01. `against_1bar` correctly refused. The mechanics are right.

### `confirm_within3`: the best-formed version of the idea

Enter at the FIRST of the next three bars that closes beyond the signal close in the trade's direction; drop the
signal only if none of the three does. This does not throw a signal away because one flat bar, and does not make
every trade wait three bars.

| variant | trades | net | per trade | win % |
|---|---:|---:|---:|---:|
| baseline | 329 | +10,463 | +31.8 | 42.2 |
| confirm_within3 | 249 | **+16,318** | **+65.5** | 45.0 |
| delay_1bar | 320 | +16,551 | +51.7 | 43.8 |
| delay_3bar | 296 | +18,434 | +62.3 | 46.3 |

This is the best headline in the study: it keeps three quarters of the trades and has the highest per-trade
figure. Note though that it earns no more than `delay_1bar`, which applies no filter at all.

### The reversal question, measured

Splitting the paired signals by what the baseline trade actually did (this conditions on the outcome, so it
explains a mechanism; it is not a tradable rule):

| baseline outcome | n | baseline | delay_1bar | diff | delay_3bar | diff |
|---|---:|---:|---:|---:|---:|---:|
| stopped within 5 bars | 90 / 86 | -450 | -303 | **+147** | **-56** | **+391** |
| stopped later | 82 / 83 | -543 | -388 | +155 | -384 | +146 |
| target within 5 bars | 28 / 24 | +753 | +539 | -214 | +351 | -368 |
| target later | 98 / 85 | +750 | +603 | -147 | +539 | -210 |

**The fast-reversal intuition is correct.** On trades that reverse and stop within five bars, waiting three bars
cuts the average loss from -446 to -56 — it nearly removes them. That is a real effect, not noise, and it is
exactly the mechanism described.

**It costs almost the same on the fast winners.** The trades that reach target within five bars drop from +719
to +351, and the slower winners from +749 to +539. Waiting does not know which kind of trade it is in front of:
it takes a bite out of the start of every move, which rescues the ones that go wrong and clips the ones that go
right.

The net leans positive only because stops outnumber targets here (172 stops against 126 targets in the
delay_1bar pairing). That is a thin reason to lean on.

### Whole-rule test: is any of this better for the account?

The paired tables answer "is waiting better on a given signal?" They do NOT answer "is the whole rule better?",
because the rule also drops signals, and a dropped signal is usually one that lost money. The right test for the
account is the rule's daily net against the baseline's daily net, bootstrapped over days.

| rule | total vs baseline | mean per day | 95% CI per day | days better |
|---|---:|---:|---|---:|
| delay_3bar | +7,971 | +242 | -556 to +974 | 19/33 |
| delay_1bar | +6,088 | +184 | -480 to +818 | 17/33 |
| confirm_within3 | +5,855 | +177 | -470 to +800 | 19/33 |
| delay_2bar | +2,724 | +83 | -475 to +628 | 18/33 |
| confirm_1bar | +1,567 | +47 | -662 to +691 | 19/33 |
| against_1bar | +445 | +13 | -1,008 to +955 | 19/33 |
| confirm_1bar_body | +292 | +9 | -703 to +696 | 20/33 |
| confirm_high | -1,835 | -56 | -906 to +722 | 17/33 |
| confirm_atr0.25 | -6,224 | -189 | -1,004 to +615 | 16/33 |
| confirm_5m | -7,239 | -219 | -1,014 to +507 | 19/33 |

### Corrected verdict

Three claims from the earlier passes need adjusting.

1. **A delay or a within-3 confirmation does raise the backtest total**, by 5,900 to 8,000 dollars over 33 days.
   Saying the idea "loses money" was too strong: that was the paired treatment effect, which is a counterfactual
   ("enter immediately on exactly the signals that would later confirm") and not a rule anyone can trade.
2. **The reversal mechanism the idea rests on is real and measurable** — a 3-bar wait nearly erases the loss on
   trades that reverse fast.
3. **But nothing here is separable from the baseline.** Every CI spans zero by hundreds of dollars a day, every
   rule wins on 16 to 20 days out of 33, and the per-trade cost on quick winners is nearly equal to the saving
   on quick losers. 33 days is too short to tell a 180-dollar-a-day edge from nothing.

What is NOT supported is the stricter confirmations: `confirm_high`, `confirm_atr0.25` and especially
`confirm_5m` (-7,239 total, -267 per paired trade) all lose, and that is the clearest signal in the study. The
longer or stricter the confirmation, the worse it gets.

If this is to go further, the version worth a live forward test on a third paper account is `confirm_within3`
or `delay_3bar`, which is a decision about risk appetite rather than a conclusion the data can make. 33 days of
replay cannot settle it, and the 132 replay trades that live never took sit underneath all of these numbers.

## Fifth pass (2026-12-20): is delay_1bar implementable?

Asked whether to implement `delay_1bar` in the live engine. Two tests say no, not yet.

### Whole-rule day-level bootstrap, all delay variants

Paired by day, 20,000 resamples of the 33 trading days:

| variant | trades | total vs baseline | per day | 95% CI | days better |
|---|---|---|---|---|---|
| delay_1bar | 320 | +6,088 | +184.5 | -477.9 .. +822.8 | 17 / 33 |
| delay_2bar | 305 | +2,724 | +82.5 | -469.7 .. +633.5 | 18 / 33 |
| delay_3bar | 296 | +7,971 | +241.5 | -568.6 .. +973.2 | 19 / 33 |
| confirm_within3 | 249 | +5,855 | +177.4 | -469.0 .. +800.3 | 19 / 33 |

Every interval spans zero by several hundred dollars a day. `delay_1bar` wins on only 17 of 33 days — a coin flip.

### The gain is two days

`delay_1bar`'s edge over baseline, by day:

- best three days: 2026-11-16 +4,500, 2026-10-29 +3,320, 2026-11-20 +2,800
- worst three days: 2026-12-10 -3,971, 2026-11-06 -3,466, 2026-12-16 -3,290
- total +6,088; drop the single best day and it is +1,588; drop the best two and it is **-1,732**; drop the best three and it is -4,532.

A rule whose entire 34-day profit comes from two sessions is not an edge that has been measured. It is two sessions.

### Non-monotonic in the delay length

One bar +184.5/day, two bars +82.5/day, three bars +241.5/day. If waiting for the move to resolve were the mechanism, the curve would be monotonic or single-peaked. It is neither. That shape is what sampling noise looks like across correlated variants.

### More days are available

`~/scalp-city/data/webull` holds 49 recorded days back to 2026-10-09, 14 of which `data/webull-ema5` does not have. The recorded quote data is engine-independent — it is Webull snapshots of the underlying and the option chain, not V2 engine output — so the ema5 harness can replay it. Strike coverage on those days is 9–13 strikes per ticker, enough for a delayed entry to still find its contract, except 2026-10-09 (2 strikes only; exclude it).

Extending the study to about 47 days is the cheapest next step and it uses data already on disk. It will not make the confidence interval exclude zero — 47 days at a ~1,900/day spread is still far short — but it will show whether the two-day concentration survives a 40% larger sample.
