# EMA50 brain on 1-minute bars, and the trend filter, replayed on the Webull paper days (run 2026-12-13)

Script: `reports/ema50-1m-2026-12-13/run.py`. Outputs: `cap/` and `nocap/`, each with `params.json`, `summary.json`,
`trades.csv` and `daily.csv`. The per-day replay event logs (about 260 MB per world) are not committed; the script
regenerates them in about 30 seconds per world.

Data: 41 recorded Webull paper days, 2026-10-14 to 2026-12-11. Every day runs through the real `Engine` with V2's
rules. Fills use the recorded Webull bid/ask: buy at the ask, sell at the bid. Nothing in `scalpcity/` was changed.
Each variant patches `engine_mod._TRIGGERS["ema50"]`, `engine_mod.BOT_SPECS` and `Bot._qty` inside the script only,
and restores them afterwards.

Reece asked for this as "paper trade it". It is read here as a replay over the recorded paper days, which is this
repo's established meaning and gives an answer the same day. Running the 1-minute brain forward on the live Webull
paper account is a different job and nothing the live engine on :8010 uses was touched.

## Answer

**The 1-minute brain is clearly worse, and the trend filter does nothing.** Neither change passes, and the two
failures have different shapes:

- Moving the EMA50 cross from 5-minute blocks to 1-minute bars triples the trade count and loses money at a rate
  the sample can actually detect: **−$90.0 per trade on 107 trades, t = −2.14** with the live loss cap, against
  baseline's −$4.5 per trade on 35 trades (t = −0.08). It is worse in both halves of the days and under both cap
  settings. About 40% of the damage is leverage (see the size-matched variant below); the rest is the signal.
- Adding the trend filter to the live 5-minute brain changes almost nothing: **−$1.5 per trade against baseline's
  −$4.5** with the cap, and **−$38.0 against −$32.9** without it. It fails the promotion rule because it is worse
  in the second half with the cap and worse on both halves without it. It is a coin-flip-sized difference on 35 to
  55 trades.
- Adding the trend filter to the 1-minute brain makes it worse still: **−$103.3 per trade with the cap, −$79.0
  without**, worse than the unfiltered 1-minute brain in both worlds.

Baseline itself is flat: −$4.5 per trade with the cap, t = −0.08, and −$32.9 without it, t = −0.81. That matches
`reports/entry-quality-2026-11-17/report.md`, which found the EMA50 cross carries no measurable information about
the next 1 to 30 minutes over 250 days and about 4,500 signals.

## Variants

| Variant | Rule |
|---|---|
| baseline | Live: `Ema50Cross5m`, `side="own"`, entries 10:00-10:59 ET, 1 ATR stop on the 5-minute ATR, 1.5 ATR trail armed at 0.5, quantity shrunk by `atr_1m / atr_5m` |
| ema50_1m | `_TRIGGERS["ema50"] = Ema50Cross`, the 1-minute class at `scalpcity/triggers.py:148` that the live engine does not use. Everything else unchanged |
| ema50_1m_sizematched | ema50_1m with quantity forced back to baseline's rule, so the P&L gap is not just leverage. Stop stays on the 1-minute ATR |
| ema50_1m_trend | ema50_1m with `BOT_SPECS["ema50"].side` flipped `"own"` -> `"trend"`: the cross must agree with EMA9/EMA21 or `Bot._side` skips it |
| ema50_5m_trend | The live 5-minute brain with `side="trend"`. Control that separates "1-minute helped" from "the trend filter helped" |

## EMA50 bots, with the live loss cap (`--daily-loss 800`)

| Variant | n | net | per trade | t | 1st half | 2nd half | win % | median stop ($ und.) | median qty |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 35 | −157 | −4.5 | −0.08 | +14.8 (18) | −24.9 (17) | 37.1 | 1.071 | 5 |
| ema50_1m | 107 | −9,630 | −90.0 | −2.14 | −128.7 (52) | −53.5 (55) | 29.9 | 0.653 | 10 |
| ema50_1m_sizematched | 121 | −6,406 | −52.9 | −2.67 | −72.7 (59) | −34.1 (62) | 28.1 | 0.603 | 5 |
| ema50_1m_trend | 85 | −8,780 | −103.3 | −2.10 | −166.0 (42) | −42.1 (43) | 30.6 | 0.689 | 10 |
| ema50_5m_trend | 35 | −52 | −1.5 | −0.03 | +20.8 (18) | −25.1 (17) | 40.0 | 1.071 | 5 |

## EMA50 bots, loss cap out of reach (`--nocap`)

| Variant | n | net | per trade | t | 1st half | 2nd half | win % | median stop ($ und.) | median qty |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 58 | −1,907 | −32.9 | −0.81 | −28.4 (30) | −37.6 (28) | 37.9 | 1.035 | 5 |
| ema50_1m | 172 | −8,260 | −48.0 | −1.36 | −68.9 (88) | −26.2 (84) | 30.8 | 0.514 | 10 |
| ema50_1m_sizematched | 175 | −4,460 | −25.5 | −1.45 | −34.6 (90) | −15.8 (85) | 31.4 | 0.539 | 5 |
| ema50_1m_trend | 143 | −11,290 | −79.0 | −2.03 | −116.9 (70) | −42.6 (73) | 30.1 | 0.574 | 10 |
| ema50_5m_trend | 55 | −2,091 | −38.0 | −0.90 | −39.9 (29) | −35.9 (26) | 38.2 | 1.067 | 5 |

The `--nocap` world is the cleaner read on the trigger itself: with the cap in force, an EMA50 bot that takes more
trades eats loss room the VWAP and Range bots would have used, so part of the cap-world difference is cross-bot
interference rather than the EMA50 rule. The direction of the verdict is the same in both worlds.

## Promotion rule

From the game plan and `reports/nick-parity-2026-12-04/report.md`: a variant counts as better only if net per trade
beats baseline in the first half AND the second half of the days, under both loss-cap settings.

| Variant | cap 1st half | cap 2nd half | nocap 1st half | nocap 2nd half | Passes |
|---|---|---|---|---|---|
| ema50_1m | worse | worse | worse | better | no |
| ema50_1m_sizematched | worse | worse | worse | better | no |
| ema50_1m_trend | worse | worse | worse | worse | no |
| ema50_5m_trend | better | worse | worse | better | no |

**Nothing passes.** Every variant loses at least one half in each world. `ema50_1m_sizematched` comes closest: it
is better than baseline on the whole `--nocap` sample (−$25.5 against −$32.9 per trade) but still loses the first
half there, and with the cap it loses both halves by a wide margin. `ema50_5m_trend` splits in both worlds, which is
what a null result looks like.

## Per ticker

With the cap, EMA50 bots only:

| Variant | QQQ n / per / t | SPY n / per / t | IWM n / per / t |
|---|---|---|---|
| baseline | 16 / −58 / −0.54 | 5 / +225 / +1.93 | 14 / −26 / −0.72 |
| ema50_1m | 60 / −184 / −3.03 | 18 / −33 / −0.35 | 29 / +70 / +1.26 |
| ema50_1m_sizematched | 62 / −99 / −3.18 | 21 / −61 / −1.87 | 38 / +27 / +0.95 |
| ema50_1m_trend | 51 / −185 / −2.68 | 15 / −30 / −0.25 | 19 / +57 / +1.07 |
| ema50_5m_trend | 16 / −58 / −0.54 | 5 / +225 / +1.93 | 14 / −18 / −0.51 |

Without the cap:

| Variant | QQQ n / per / t | SPY n / per / t | IWM n / per / t |
|---|---|---|---|
| baseline | 16 / −58 / −0.54 | 20 / −33 / −0.46 | 22 / −14 / −0.42 |
| ema50_1m | 60 / −184 / −3.03 | 55 / +18 / +0.26 | 57 / +31 / +0.73 |
| ema50_1m_sizematched | 62 / −99 / −3.18 | 56 / +10 / +0.28 | 57 / +20 / +0.90 |
| ema50_1m_trend | 51 / −185 / −2.68 | 47 / −92 / −1.26 | 45 / +54 / +1.02 |
| ema50_5m_trend | 16 / −58 / −0.54 | 18 / −50 / −0.65 | 21 / −13 / −0.35 |

**QQQ carries the whole 1-minute loss**: −$184 per trade on 60 trades, t = −3.03, in both worlds. QQQ is the ticker
exempt from the loss cap (`Settings.loss_cap_exempt = ("QQQ",)`), so it is never stopped out of a bad day by the
engine, and it has the largest 1-minute ATR of the three, so the tighter 1-minute stop is crossed most often there.

SPY and IWM look mildly positive on the 1-minute brain (+$18 and +$31 per trade, `--nocap`) but neither t-statistic
clears 0.8, and IWM's measured round-trip spread cost is 0.313 against SPY's 0.079
(`reports/premium-fit-2026-11-17/report.md`), which is already inside these fills. Baseline SPY's +$225 per trade is
on **5 trades** with the cap: noise, not a finding, and it is the only positive cell in the baseline rows.

## The three confounds, measured

The 1-minute swap changes three things at once. All three are measured rather than assumed.

**1. Leverage.** `Bot._qty` (`scalpcity/bot.py:189`) only shrinks quantity when `TriggerView.atr` is set.
`Ema50Cross5m` sets it; `Ema50Cross` returns `None`. So the plain 1-minute variants trade the full
`Settings.contracts = 10` where baseline trades a median of 5. `ema50_1m_sizematched` forces quantity back to
baseline's rule by keeping a 5-minute Wilder ATR on the trigger purely for sizing. It cuts the loss from −$90.0 to
−$52.9 per trade with the cap, and from −$48.0 to −$25.5 without. Measured against baseline with the cap, the
1-minute brain's excess loss is $85.5 per trade unfiltered and $48.4 size-matched: **about 43% of the damage is
leverage and the other 57% is the signal and the stop.** Size-matched is still 12 times worse per trade than
baseline with the cap and still loses both halves there. Without the cap it is the one cell that beats baseline
on the full sample, by $7.4 per trade on 175 trades against 58 — a t of −1.45 against −0.81, both inside noise.

**2. Stop width.** With `atr=None`, `Bot._fire` falls back to the 1-minute ATR, so the 1 ATR stop gets much tighter
at the same time as the signal gets faster. Measured independently over the same days, 10:00-11:00 ET, the median
5-minute Wilder ATR(14) is 2.6x to 2.8x the 1-minute one (QQQ 1.76 vs 0.666; SPY 1.035 vs 0.399; IWM 0.601 vs
0.212). In the trades actually taken, the median stop distance falls from **1.07 underlying dollars to 0.51-0.69**,
about half. The stop-exit share moves with it: baseline exits 15 of 58 trades on a plain STOP without the cap,
`ema50_1m` exits 77 of 172. **This run cannot separate "the 1-minute signal is worse" from "the 1-minute stop is too
tight"**; it only shows the package loses. A 1-minute signal with the 5-minute stop width is not tested here.

**3. Trade count.** The 1-minute brain fires three times as often (58 -> 172 trades without the cap). The trend
filter cuts signals but barely cuts trades: on the 5-minute brain it removes about 100 EMA50 crosses per world
(`trend_filter_skips` rises from 197 to 294 across the three extra filtered bots) yet the trade count only falls
from 58 to 55, because a cross the filter skips is usually followed by a later cross in the agreeing direction that
the filter allows. With the cap the count is identical at 35 and only IWM's trades differ at all.

Per the standing rule that fewer trades is a workaround and not a fix: no variant here wins by taking fewer trades,
because the one that takes fewest (`ema50_5m_trend`, 35 and 55) is statistically identical to baseline, and the one
that takes most is the worst. Trade count is not the lever in either direction.

## Caveats

- 41 days, and the EMA50 bots take 35 to 58 baseline trades across all three tickers in that span. Baseline's own
  per-trade number is not distinguishable from zero in either world, so "worse than baseline" here means "worse
  than a flat line", not "worse than a working strategy".
- The whole engine runs (VWAP, EMA50 and Range on QQQ/SPY/IWM) because that is what live does. The EMA50 tables
  above are the EMA50 bots alone, but with the cap in force their trade count still changes what loss room the
  other bots have. Engine totals for reference: cap baseline −10,437 vs ema50_1m −17,430; nocap baseline −13,117 vs
  ema50_1m −19,470. Same direction.
- Fills are the recorder's bid/ask at the bar end, one snapshot per 1-minute bar close, with no fees. A 1-minute
  brain trades more often, so it pays the spread more often; that cost is inside these numbers and is part of why
  it loses, not an artifact to be removed.
- `Ema50Cross` (1-minute) has no `warm_up`, so it warms from `IndicatorSet.ema50`, which `Engine.start_session`
  fills from two prior sessions of 1-minute bars. It also has no `_BreakoutMemory`, same as the live 5-minute class.
- The 1-minute class has no direct test of its own cross logic in `tests/` beyond `tests/test_triggers.py:35`; the
  live 5-minute class is covered by the 13 tests in `tests/test_ema50_5m.py`.

## What this does not answer

The brief for this run was the 1-minute swap and the trend filter. Two things it leaves open, both one-variant runs:

1. **1-minute signal, 5-minute stop.** Keep `Ema50Cross` but price the stop and the trail off the 5-minute ATR, so
   only the signal speed changes. That is the only way to attribute confound 2.
2. **The 10:00 start.** `BOT_SPECS["ema50"].arm` was set to 10:00 by hand in commit `1c722d8` with no sweep behind
   it; the 11:00 end is backed by `reports/nick-parity-2026-12-04/report.md`. A start-time sweep on the 5-minute
   brain has never been run.

Neither is expected to turn positive, on the entry-quality evidence. Both are cheap.
