# Game plan: bring Scalp City closer to Nick Fischer's build

Written 2026-12-04. Status: **plan only, nothing built.** Every phase below needs a yes before code changes.

Inputs:
- Five Instagram story screenshots of Nick's dashboard on Mon 2026-11-09 (sent 2026-11-10).
- The earlier evidence in `~/nick-fisher-city/` (19 screenshots, one screen recording, 526 Discord round trips),
  especially `evidence/rules.md`.
- Scalp City research since then: `reports/SESSION-2026-11-17.md`, `reports/trail-giveback-2026-11-17/`,
  `reports/dte-compare/2026-12-01/`.

## 1. Decisions already made

| Question | Answer | Source |
|---|---|---|
| Scope | Strategy, engine and UI | Reece, this session |
| Source of Nick's rules | Pictures only (no code, no asking Nick) | Reece |
| 11:00 ET entry cutoff | Keep it | Reece |
| Calls only (NO BEARS) vs EMA9/21 trend side | Try both | Reece |

## 2. Decisions still open (defaults used in this plan)

The second set of questions was lost when the session dropped. The plan uses the defaults below. Change any of them
and the affected phase changes.

| # | Question | Default used |
|---|---|---|
| D1 | Nick's three workers (QQQ, QQQ OG, QQQ TREND): separate strategies, or one signal with three size/exit presets? | **Presets.** His BOT CONTROLS show Risk Low/Medium/High and Style Scalp/Trend/Both, and OG and TREND enter the same side in the same minute at nearly the same premium (rules.md 3.1). |
| D2 | Tickers | Live stays QQQ, SPY, IWM. Every replay reports QQQ-only and all-tickers side by side. |
| D3 | Which of Nick's exits to build | All four, each behind its own setting, default off. |
| D4 | Sizing | Cash budget per preset: `contracts = floor(budget / (ask x 100))`. |
| D5 | Which copy gets the code | `~/scalp-city` (the engine runs here and recent work landed here), then synced to `~/scalp-city-personal`. |

## 3. Read this before building anything

These are the strongest arguments against the whole project. They do not stop it; they decide how it is judged.

1. **Nick's posted P&L may not be reproducible by anyone.** 125 of his 526 Discord round trips open and close inside
   one minute. 98% of those win, and each needs about half an ATR of favourable movement inside that minute.
   That pattern fits a paper broker filling at prices the market did not offer. Nothing he posts is
   broker-verified. Confidence that a large share of his P&L is a fill artefact: about 70%. Evidence that would change
   this: broker statements or fills with the bid/ask at each fill time.
2. **Our own research says copying exits will not create an edge.** 38 exit shapes over 250 days, none profitable
   after measured cost. Our triggers' 30-minute favourable and adverse excursions are symmetric (+2.10 / -2.13 ATR
   median). His give-back-half trail at his own parameters scored t = +0.10. Confidence that exit changes alone stay
   unprofitable: about 75%.
3. **His high win rate is built by the percent lock.** It closes a trade for a small win once the bid is a few percent
   up. In his ledgers the `pct_lock` wins average about +$233 and the `atr_stop` losses about -$662. Copying it will
   raise our win rate. It will not necessarily raise expectancy. We judge on net per trade, never win rate.
4. **The 11:00 cutoff removes much of the day Nick profits from.** On 11/9 his payroll at 11:01 showed +$5,414.
   His end-of-day total for 11/9 was $10,044 (dashboard) or $10,770 (Discord). His Discord feed runs to 15:35 ET.
   The cutoff stays live as decided. Phase 2.4 measures the 11:00-14:00 window in replay so the decision rests on a
   file, not on his day.
5. **Calls only is a market-direction bet.** QQQ rose 2.41% on 11/9. A calls-only rule looks brilliant on such
   days by construction. Phase 2.1 must report up days and down days separately.
6. **Three workers on one signal is leverage, not diversification.** On his losing day 11/13 the three workers lost
   -$6,364 together. A size preset multiplies both tails.
7. **QQQ is exempt from the $800 loss cap.** A high-size TREND preset on QQQ has no daily stop. Phase 3 must add a
   cap before any QQQ preset larger than 10 contracts goes live.

## 4. What the 2026-11-09 pictures add

Most of this was already in `rules.md`. New or newly confirmed:

| Picture | Fact | Check |
|---|---|---|
| Position panel | Entry 5.55, TP 6.94 | 5.55 x 1.25 = 6.9375. TP is 1.25 x option entry. Confirmed again. |
| Position panel | Rows -$1,357 at option est ~4.96, +$989 at ~5.98, +$5,658 at ~8.01 | All three give the same size: 23 contracts. (4.96 - 5.55) x 2300 = -1,357. |
| Position panel | `TRAIL ARMED · peak 1.88 ATR`, now +1.70 ATR | Arming at 1.5 ATR fits. The ATR value is off-frame, so the stop distance cannot be checked. |
| Position panel | "never sells below what you paid", "Today: clears tomorrow. Indefinitely: until you click Resume." | Percent-lock help text and the two pause modes. |
| Room view | Scanner header `PROFIT LOCK 1.5% ON · NO BEARS` | Percent lock set to 1.5% that day (help text says normal is 5%). NO BEARS is a calls-only switch. |
| Room view | Tape: `QQQ TREND 11:08 bought 23 CALL @ 5.24`; QQQ `IN TRADE CALL x9 @ 5.36` | TREND sizes about 2.5x the QQQ worker. Entries after 11:00 ET. |
| Payroll at 11:01 | TREND 6 trades 6 wins +$3,566; QQQ 6/6 +$1,109; OG 2 wins +$739; vault +$5,414 | 14 of 14 winners before 11:00. |
| Chart at 11:14 | Next three trades: TREND -$403, QQQ -$112, OG -$1,380 | The first losses came right after the trend paused. |
| Full-day chart | 26 trades, QQQ +2.41% | Wins after 11:00 include +$800, +$1,100, +$950, +$2,050. |

Still unknown: ATR period, noise-band formula, TREND and OG entry rules, the sizing ramp formula, the profit-brake
threshold, and the `exit_at_cost` trigger.

## 5. How every change is judged

One replay script, `backtest/nick_parity.py`, runs every recorded Webull paper day through `Engine` with real
recorded bid/ask (39 day folders on disk, 2026-10-09 to 2026-12-04; today's is partial). It takes a settings override and writes
`reports/nick-parity-<date>/<run>/` with `params.json`, `trades.csv`, `daily.csv` and `summary.txt`.

Each summary reports, in this order:
1. Trade count, and the change against baseline with its cause.
2. Net P&L per trade after real bid/ask and fees.
3. Worst trade and worst day.
4. P&L by exit reason.
5. Up-day and down-day split (by QQQ's daily return).
6. First half of days against second half.
7. Win rate, last.

**Promotion rule.** A feature goes to live paper only if all of these hold:

1. Net per trade improves in both halves of the days, under both loss-cap settings.
2. **The full-sample t-statistic is at least +1.0 in both the cap and the `--nocap` world.**
3. The report says what happened to trade count. A gain that comes mainly from fewer trades is labelled a workaround.

Condition 2 was added on 2026-12-13. Condition 1 alone is not a gate: `reports/ema50-1m-2026-12-13/report.md` ran 20
null variants (the live 5-minute EMA50 brain with signals kept or dropped by `md5(seed | ticker | bar end)`, a hash
of the clock that cannot carry information) and **four of the 20 passed condition 1**, a 20% false-positive rate at
this sample size. The best null posted +$81.2 per trade with the cap and beat baseline in all four half-cells. So a
search that keeps trying variants until one passes condition 1 returns a false winner in about five tries: 20% in
one try, 67% in five, 89% in ten.

The mechanism is trade count. Those nulls take 13 to 23 trades against baseline's 35, and halving the sample roughly
doubles the standard error, so a null's per-trade number swings from −$141 to +$81 on noise alone. Condition 1 on its
own therefore *rewards* cutting trades, which is the same failure mode condition 3 exists to catch. Against the same
20 nulls, condition 2 rejects all 20 (the best null reaches t = +1.44 with the cap but +0.47 without), and so does
the alternative "all four half-cells positive in absolute terms rather than merely better than baseline". Either is
acceptable; condition 2 is the one in force because it is already in `summary.json`.

**A variant picked by searching this sample is not promoted on this sample.** Confirm it on days it was not chosen
on. `backtest/data/{SPY,QQQ,IWM}_1m_2025-11-17_2026-11-14.json` holds 250 days of 1-minute bars and `backtest/oos.py`
already does train-60 / test-30 plus 3-block cross-validation; that set has no option snapshots, so it scores in
underlying R multiples and modelled cost rather than real option P&L, but it is six times the days.
`reports/ema50-oos-2026-12-13/report.md` is the worked example: 360 EMA50 cells searched on 250 days, the winner
positive on the training half (+0.176 ATR per trade) and −0.211 out of sample (t = −2.24), with five
shuffled-signal nulls failing the same way, and 0 of 360 cells reaching t >= +1 even in-sample.

Baseline is V2 exactly as live today.

## 6. Phases

### Phase 0: foundations (no strategy change)

- 0.1 **Sync the copies.** `~/scalp-city-personal` was last synced 2026-11-06 and lacks the 11 commits since, including V2's trailing stop.
  `origin` (friend copy) was last synced 2026-10-21. Bring the personal copy and the private repo up to date. Friend
  copy only if Reece asks.
- 0.2 **Build `backtest/nick_parity.py`** on top of `scripts/replay_webull.py`, with the settings override and the
  report layout in section 5.
- 0.3 **Run the baseline** and commit the report.

Done when: the baseline report exists, and a replay of the last three V2 paper days (V2 went live 2026-11-11) matches
the live paper logs for those days within fees. Earlier days ran older rules, so they are not a match check.

### Phase 1: Nick's exits, each behind a setting (default off)

- 1.1 **Give `Bot._manage` the open contract's bid.** `Engine.on_bar` already fetches the quote for the open position
  (`scalpcity/engine.py` near line 146). Premium-based exits need it inside the bot.
- 1.2 **Percent lock** (`EXIT_PCT_LOCK`). Arms when bid >= entry x (1 + `lock_pct`). Exits when bid <= entry +
  `lock_keep` x (best bid - entry). Settings: `pct_lock_enabled=False`, `lock_pct=0.015`, `lock_keep=0.6`. The 0.6 is
  fitted from two panels (S14, S15), so it is the simplest value that fits, not a proven constant.
- 1.3 **Give-back trail** (`EXIT_TRAIL`). New `trail_mode`: `"fixed"` (today) or `"giveback"`. Give-back arms at
  `trail_arm_atr` (his live value 1.5) and sets the exit at entry + 0.5 x (best close - entry). Already tested on
  underlying prices only (weak, t = +0.33 at stop 1, arm 0.5). This retest uses real premiums.
- 1.4 **Option take-profit** (`EXIT_TP`). Exit when bid >= entry x `tp_mult`. Setting `tp_mult=None` (off), Nick's
  value 1.25.
- 1.5 **Exit at cost** (`EXIT_AT_COST`). Trigger unknown. Guess to test last: after `cost_exit_after_s` without the
  trail or lock arming, exit when bid returns to entry. Labelled a guess in every report.

Replay runs: baseline, each exit alone, lock + give-back, lock + give-back + TP, and all four.

Tests: unit tests per exit in `tests/test_bot.py`, including restart recovery of lock state (the same way
`_rebuild_trail` rebuilds the trail today).

### Phase 2: entries and side

- 2.1 **Calls only vs trend side** (Reece: try both). Add side rule `"calls_only"` to `SIDE_RULES` in
  `scalpcity/config.py`. A signal that would buy a put is skipped. Replay every bot both ways. The up-day and
  down-day split is the main result here.
- 2.2 **Range breakout buffer** (Nick's S07 rule 3). Fire only when the 1-minute close clears the range edge by
  `range_buffer_atr` x the 5-minute ATR. Sweep 0, 0.1, 0.2, 0.3, 0.5. This is the cheapest untested item in
  `rules.md`.
- 2.3 **Stacked filter.** Range break and price on the same side of VWAP, as one trigger. The noise band is left out
  because its formula is unknown.
- 2.4 **Entry window, replay only.** Report what 11:00-14:00 ET entries would have made on our own days. Live keeps
  the 11:00 cutoff.

### Phase 3: workers and sizing

- 3.1 **Presets.** A preset is a size budget plus an exit set, attached to a bot. Nick's three, with sizes guessed
  from 11/9:

  | Preset | Risk | Budget guess | Basis |
  |---|---|---|---|
  | QQQ | Low | about $5,000 | 9 contracts at 5.17-5.36 |
  | QQQ OG | Medium | unknown, start $8,000 | no clean size reading |
  | QQQ TREND | High | about $12,500 | 23 contracts at 5.24-5.55 |

  Because OG and TREND take the same signal, three presets on one signal triple exposure. Replay reports the
  combined worst day.
- 3.2 **Cash sizing** replaces the flat 10 contracts for preset bots.
- 3.3 **Per-preset loss cap.** Required before a QQQ preset above 10 contracts goes live, because QQQ is exempt from
  the engine-wide $800 cap.
- 3.4 **Not planned: the intraday size ramp.** Nick ramps from about 1 to 50 contracts through the day, losing days
  included. It adds exposure late with no stated reason. Revisit only if 3.1-3.3 pass.
- 3.5 **Profit brake.** `daily_goal = 600` per bot already does this. Nick's threshold is unknown. No change.

### Phase 4: UI (display only, no strategy risk)

Can run alongside Phases 1-3 once 1.1-1.5 fix the event fields and reason codes.

- 4.1 **Position panel**: entry, TP, state, side chip, trail line (`TRAIL ARMED · peak 1.88 ATR · now trailing at
  ...` or `NOT ARMED · needs 1.5 ATR, best 1.40`), lock line (`% LOCK arms at bid 6.45 (+5%) · best 6.39`), stop /
  trail / TP rows each in underlying price, option estimate and dollars, open P&L, "+N ATR in favour". The engine tick
  already carries `best_close` and `trail_stop`.
- 4.2 **Vault and Payroll**: day total, "N workers on shift", and a table of worker, trades, wins, earned with a crown
  on the top earner. Built from the existing `Leaderboard` data.
- 4.3 **Scanner header chips** showing live settings, for example `PROFIT LOCK 1.5% ON · NO BEARS`, and an
  `IN TRADE ▲ CALL x9 @ 5.36 · WINNING +$113` line.
- 4.4 **Tape lines** in his format: `QQQ TREND 11:12 ▲ bought 23 CALL @ 5.33`.
- 4.5 **Day chart**: a P&L pill at each exit, entry triangles coloured per worker with a legend, and a "market
  closed · earned" card.
- 4.6 **Pause today / pause indefinitely**, matching his help text. Today's single pause control is extended; the
  "today" pause clears at the next session.

Tests: `web3d/tests` for each formatter (`formatTime`, P&L pills, lock and trail lines).

### Phase 5: paper rollout

Only features that passed section 5 go live, one at a time. Each gets its own commit and an end-of-day compare
report against the replay.

## 7. Order and dependencies

```
Phase 0  ->  Phase 1  ->  Phase 2  ->  Phase 3  ->  Phase 5
                 \-> Phase 4 (after 1.1-1.5 fix the fields)
```

Phase 2.1 (calls only) and 2.2 (buffer) need only Phase 0 and can run before Phase 1 if wanted.

## 8. Not in this plan

- The 3D room art (robot at the desk, globe, city). Cosmetic, and `Room.tsx` already exists.
- ITM strikes and 2 DTE. Tested on 2026-11-17: $2 ITM does not lower cost and doubles it on SPY.
- Nick's 10 ATR "safety stop". His own panel prices it at total loss of premium. It is not a stop.
- Anything from the Discord feed's sub-minute trades. They cannot be reproduced without his fill model.
