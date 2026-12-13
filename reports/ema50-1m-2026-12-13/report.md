# EMA50 brain on 1-minute bars, and the trend filter, replayed on the Webull paper days (run 2026-12-13)

Script: `reports/ema50-1m-2026-12-13/run.py`. Outputs: `cap/`, `nocap/`, and the null-filter runs `nulls-cap/` and
`nulls-nocap/`, each with `params.json`, `summary.json`, `trades.csv` and `daily.csv`. The per-day replay event logs (about 260 MB per world) are not committed; the script
regenerates them in about 30 seconds per world.

Data: 41 recorded Webull paper days, 2026-10-14 to 2026-12-11. Every day runs through the real `Engine` with V2's
rules. Fills use the recorded Webull bid/ask: buy at the ask, sell at the bid. Nothing in `scalpcity/` was changed.
Each variant patches `engine_mod._TRIGGERS["ema50"]`, `engine_mod.BOT_SPECS` and `Bot._qty` inside the script only,
and restores them afterwards.

Reece asked for this as "paper trade it". It is read here as a replay over the recorded paper days, which is this
repo's established meaning and gives an answer the same day. Running the 1-minute brain forward on the live Webull
paper account is a different job and nothing the live engine on :8010 uses was touched.

## Answer

**Six variants tried, none passes. The 1-minute brain is clearly worse, the trend filter does nothing, and the stop
width was not the cause.** On top of that, 20 coin-flip filters were run against the same promotion rule and four of
them passed it, so a variant search on these 41 days returns a false winner in about five tries (see the second-pass
section). The individual failures:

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

- Giving the 1-minute signal baseline's full-width 5-minute stop does not rescue it: **−$59.6 per trade**, slightly
  worse than the tight-stop version. The 1-minute signal loses at both stop widths, so the fast signal is the
  problem and not the stop.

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
| sig1m_stop5m | 1-minute cross, stop/target/sizing all on the 5-minute ATR as baseline does. Only the signal speed differs from baseline |
| sig5m_stop1m | The live 5-minute cross with the stop/target on the 1-minute ATR, sizing still baseline's. Mirror of the above |
| null_filter_s01..s20 | `--nulls`: the live 5-minute brain with a coin-flip filter on its signals, keyed on `md5(seed \| ticker \| bar end)`. Carries no information by construction |

## EMA50 bots, with the live loss cap (`--daily-loss 800`)

| Variant | n | net | per trade | t | 1st half | 2nd half | win % | median stop ($ und.) | median qty |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 35 | −157 | −4.5 | −0.08 | +14.8 (18) | −24.9 (17) | 37.1 | 1.071 | 5 |
| ema50_1m | 107 | −9,630 | −90.0 | −2.14 | −128.7 (52) | −53.5 (55) | 29.9 | 0.653 | 10 |
| ema50_1m_sizematched | 121 | −6,406 | −52.9 | −2.67 | −72.7 (59) | −34.1 (62) | 28.1 | 0.603 | 5 |
| ema50_1m_trend | 85 | −8,780 | −103.3 | −2.10 | −166.0 (42) | −42.1 (43) | 30.6 | 0.689 | 10 |
| ema50_5m_trend | 35 | −52 | −1.5 | −0.03 | +20.8 (18) | −25.1 (17) | 40.0 | 1.071 | 5 |
| sig1m_stop5m | 87 | −5,187 | −59.6 | −2.25 | −81.7 (40) | −40.8 (47) | 32.2 | 1.203 | 5 |
| sig5m_stop1m | 44 | −1,330 | −30.2 | −0.74 | −12.8 (22) | −47.6 (22) | 29.5 | 0.464 | 5 |

## EMA50 bots, loss cap out of reach (`--nocap`)

| Variant | n | net | per trade | t | 1st half | 2nd half | win % | median stop ($ und.) | median qty |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 58 | −1,907 | −32.9 | −0.81 | −28.4 (30) | −37.6 (28) | 37.9 | 1.035 | 5 |
| ema50_1m | 172 | −8,260 | −48.0 | −1.36 | −68.9 (88) | −26.2 (84) | 30.8 | 0.514 | 10 |
| ema50_1m_sizematched | 175 | −4,460 | −25.5 | −1.45 | −34.6 (90) | −15.8 (85) | 31.4 | 0.539 | 5 |
| ema50_1m_trend | 143 | −11,290 | −79.0 | −2.03 | −116.9 (70) | −42.6 (73) | 30.1 | 0.574 | 10 |
| ema50_5m_trend | 55 | −2,091 | −38.0 | −0.90 | −39.9 (29) | −35.9 (26) | 38.2 | 1.067 | 5 |
| sig1m_stop5m | 139 | −3,705 | −26.7 | −1.20 | −46.1 (71) | −6.4 (68) | 38.1 | 1.052 | 5 |
| sig5m_stop1m | 72 | −1,307 | −18.2 | −0.59 | +3.7 (39) | −43.9 (33) | 33.3 | 0.442 | 5 |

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
| sig1m_stop5m | worse | worse | worse | better | no |
| sig5m_stop1m | worse | worse | better | worse | no |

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

## Second pass (same day): completing the 2x2, and what the promotion rule is worth

The first pass left one real confound: the 1-minute variants changed the signal speed and the stop width at the same
time. Two more variants close it. Sizing is held at baseline's rule in all four cells, so leverage is constant and
exactly one thing moves per comparison.

| Signal / stop | cap: per trade (n) | nocap: per trade (n) |
|---|---:|---:|
| 5-minute / 5-minute (**baseline**) | −4.5 (35) | −32.9 (58) |
| 1-minute / 1-minute (`ema50_1m_sizematched`) | −52.9 (121) | −25.5 (175) |
| **1-minute / 5-minute** (`sig1m_stop5m`) | **−59.6 (87)** | **−26.7 (139)** |
| **5-minute / 1-minute** (`sig5m_stop1m`) | **−30.2 (44)** | **−18.2 (72)** |

**The tight stop was not the problem.** Giving the 1-minute signal baseline's full-width 5-minute stop did not help
it: −59.6 per trade against the tight-stop version's −52.9, median stop distance back up to 1.203 underlying
dollars. The 1-minute signal loses at both stop widths. Confound 2 is resolved against the signal.

Neither new cell passes the promotion rule: `sig1m_stop5m` loses both halves with the cap, `sig5m_stop1m` loses both
halves with the cap and the second half without it. That is **six variants tried, zero passes**.

### The promotion rule's false-positive rate on 41 days

Before running a seventh variant, 20 null variants were run (`--nulls`, outputs in `nulls-cap/` and `nulls-nocap/`).
Each is the live 5-minute brain with a coin-flip filter on its signals: keep or drop is `md5(seed | ticker | bar
end)`, a hash of the clock. It cannot carry information. It is the same *shape* as a filter search, because every
filter subsets the trades.

**Four of the 20 beat baseline in both halves under both cap settings. A 20% pass rate for filters that know
nothing.** Across all 80 half-cells, the nulls beat baseline in 45, or 56% — a coin flip, as it should be.

The best null, `null_filter_s08`, posts **+$81.2 per trade with the cap, +$80.1 in the first half and +$82.2 in the
second, positive in both worlds, passing all four cells.** It is a hash of a timestamp.

So:

| Tries | Chance of finding at least one "pass" |
|---:|---:|
| 1 | 20% |
| 3 | 49% |
| 5 | 67% |
| 10 | 89% |
| 20 | 99% |

The mechanism is visible in the trade counts: the nulls take 13 to 23 trades with the cap against baseline's 35.
Halving the sample roughly doubles the standard error, so a null variant's per-trade number swings from −$141 to
+$81 on pure noise. **Both-halves-beats-baseline rewards cutting trades, because fewer trades means a noisier
estimate and a better chance of landing above the line.** That is the quantified version of the standing rule that
fewer trades is a workaround and not a fix.

### A gate the nulls cannot pass

The same 20 nulls, against stricter conditions:

| Condition | Nulls passing (of 20) |
|---|---:|
| Beats baseline in both halves, both worlds (current rule) | **4** |
| Net positive in both worlds | 3 |
| All four half-cells positive in absolute terms, not just better than baseline | **0** |
| t >= +1.0 on the full sample in both worlds | **0** |
| t >= +2.0 on the full sample in either world | **0** |

The best null reaches t = +1.44 with the cap and +0.47 without. **Requiring t >= +1 in both worlds, or all four
halves positive in absolute terms, removes every false positive in this sample at no extra compute.** Recommend
adding one of those two conditions to the promotion rule before any further variant search on these 41 days. None of
the six real variants comes close to either; baseline itself does not (t = −0.08 and −0.81).

### On "keep changing it until it passes"

That procedure terminates with a pass in about five tries whether or not anything works, and the thing it returns is
`null_filter_s08`. The search is not the problem; using the search set as the judge is. The honest version needs a
set the variant was not chosen on, and on these 41 recorded days there is not enough room to split one. What the
repo does have is `backtest/data/{SPY,QQQ,IWM}_1m_2025-11-17_2026-11-14.json`, 250 days of 1-minute bars, and
`backtest/oos.py`, which already does train-on-60 / test-on-30 and 3-block cross-validation for the entry filters.
That dataset has no option snapshots, so it can only score a variant in underlying R multiples and modelled cost,
not in real option P&L — but it is six times the days, and `reports/entry-quality-2026-11-17/report.md` already ran
the EMA50 cross through it and found nothing.

## What this does not answer

1. **The 10:00 start.** `BOT_SPECS["ema50"].arm` was set to 10:00 by hand in commit `1c722d8` with no sweep behind
   it; the 11:00 end is backed by `reports/nick-parity-2026-12-04/report.md`. A start-time sweep on the 5-minute
   brain has never been run. On the null-filter evidence above, a sweep of four or five start times on these 41 days
   would be expected to produce a "winner" by chance, so it is only worth running against the stricter gate or on
   the 250-day bar set.
2. **Whether any EMA50 variant can pass honestly.** Six directed variants scored worse than the median coin-flip
   filter. Combined with the entry-quality finding that the cross carries no information over 250 days and ~4,500
   signals, the working conclusion is that the trigger has no edge to tune, and further variants on this sample
   measure noise.
