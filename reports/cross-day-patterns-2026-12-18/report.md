# Cross-day patterns, paper days 2026-10-29 to 2026-12-18 (run 2026-12-18, after the close)

Source: `logs/*-live.jsonl` (regular engine, port 8010, the view on :5174) and
`~/scalp-city-ema5/logs-ema5/*-live.jsonl` (new code, port 8011, the view on :5175).
Script: `run.py`. Tables: `results.json`, `trades-regular.csv`, `trades-newcode.csv`.

Both engines traded the same 35 sessions on the same market, so every comparison below is matched
by day. Day totals reconcile exactly with each engine's `/days` endpoint.

Trades are rebuilt from ENTRY_FILL to trade_closed. The per-minute `open_pnl` on managing ticks
gives each trade's profit path, so MFE and MAE are measured on **bar closes only** - intrabar
extremes are invisible, which makes every excursion figure here a lower bound.

| | regular (:5174) | new code (:5175) |
|---|---|---|
| Net | -$7,733 | +$9,432 |
| Trades | 358 | 302 |
| Win rate | 38.0% | 43.4% |
| Average winner | +$603 | +$755 |
| Average loser | -$408 | -$529 |
| Exits | 1 ATR stop, 2 ATR target to 11-11; trailing 1.5 ATR after | 1 ATR stop, 2 ATR target throughout |

New code beat the regular engine on 19 of 35 days. They disagree in sign on 12 days, so this is
not a uniform improvement - 11 days were red on both and 11 green on both.

## 1. Two claims from the day notes that the count does not support

These were written into the per-day calendar notes and are wrong. Both came from reading the
loud instances rather than all of them. The affected notes have since been amended to say what
the count says and to cite this report; the days themselves are unchanged.

- **"Re-entering after a stop is a leak."** It is not, in either book. A bot re-entering the same
  side within 15 minutes of its own stop-out: regular 51 trades, +$968, +$19/trade; new code
  47 trades, +$4,220, +$90/trade and 44.7% wins - better than that engine's average trade. The
  notes criticised this on 2026-11-05, 11-10, 11-23, 12-03 and 12-07. Those specific trades did
  lose, but the pattern as a whole makes money.
- **"Correlated clusters are the most expensive repeated pattern."** True for the regular engine,
  false for the new code. Two or more bots entering the same side in the same minute:
  regular 30 groups / 69 trades / **-$7,350** (-$107/trade), against -$1.33/trade for solo
  entries - clusters are essentially the whole of that engine's loss. New code 32 groups /
  70 trades / **+$4,849** (+$69/trade, 47.1% wins), against +$20/trade solo. On the new code
  clusters are better than average, and 17 of its 32 groups were profitable. The notes for
  2026-12-01, 12-14 and 12-18 overstate this.

## 2. The real recurring leak: trades that die in the first four minutes

The single largest split in both books, by a wide margin.

| Hold | regular | new code |
|---|---|---|
| 0-4 min | 109 trades, **-$25,314**, 15% wins | 92 trades, **-$20,898**, 25% wins |
| 5-9 min | 103, -$13,997, 37% | 81, +$11,314, 51% |
| 10-19 min | 96, +$4,528, 45% | 83, +$10,614, 51% |
| 20-39 min | 43, +$21,820, 79% | 33, +$6,628, 58% |
| 40 min+ | 7, +$5,230, 71% | 13, +$1,774, 46% |

Caveat, and it is a big one: hold time is an **outcome, not a setting**. A trade stopped in three
minutes is short because it was wrong, so this table cannot be turned into "hold longer". What it
does say is where the money goes - both engines lose roughly $21-25k on trades that fail
immediately and make it back on trades that survive the first five minutes. That points at entry
timing, not at trade management.

## 3. Trades that were in profit and still finished red

Measured on bar closes, so these are understated.

| Peak reached | regular | new code |
|---|---|---|
| any profit | 121 losers (55% of losers), $32,468 of peak surrendered | 81 (48%), $33,839 |
| >= $250 | 42 losers (19%), $25,058 peak, -$19,786 realised | 40 (24%), $29,350 peak, -$27,833 realised |
| >= $500 | 23 (10.5%), $18,715 peak | 25 (14.8%), $23,778 peak |
| >= $1,000 | 5 (2.3%) | 9 (5.3%) |

Nine new-code trades were up more than $1,000 on a bar close and still finished red.

## 4. Break-even stop: simulated properly, it works on the new code only

Rule simulated: once open profit reaches the arm on a bar close, move the stop to break-even. A
trade that arms and later closes a bar at or below entry is scratched to $0; everything else keeps
its real result. This charges the rule for the winners it kills, not just the losers it saves.
Fills assumed at exactly break-even with no slippage, minute closes only.

| Arm | regular total | new code total |
|---|---|---|
| actual | -$7,733 | +$9,432 |
| $150 | -$2,592 | +$17,174 |
| $250 | +$238 | +$18,397 |
| $350 | -$4,652 | +$17,641 |
| $500 | -$1,883 | +$17,407 |
| $750 | -$7,143 | +$18,457 |
| $1,000 | -$7,733 | +$16,477 |

On the new code every arm from $150 to $1,000 lands between +$16.5k and +$18.5k against an actual
+$9,432. The result does not depend on the parameter, which is what makes it worth testing: at an
arm of $250 it saves 38 losers worth $27,603 and scratches 15 winners worth $18,638.

On the regular engine the sweep swings from -$4,652 to +$238 with no pattern. The one good number
there ($250) is parameter noise and should not be quoted as a result.

Trade count is unchanged in all of this - the rule only moves exits.

## 5. Time of day

| Entry hour | regular | new code |
|---|---|---|
| 09:00 | 141 trades, -$9,260 | 135, -$1,770 |
| 10:00 | 155, +$6,927 | 157, **+$14,632** |
| 11:00 | 20, -$3,300, 20% wins | 6, -$3,420, 0% wins |
| 12:00 and later | 42, -$2,100 | 4, -$10 |

The 10:00 hour is where both books make their money and the 09:00 hour loses in both. The new
code's 11:00 cutoff is supported: the regular engine still trades after 11:00 and has lost $5,730
across the 38 trades it took in the 11:00 and 12:00 hours (-$5,400 counting every entry from
11:00 to the close, 62 trades). Note that moving the open of the window would cut trade count, so it has
to be judged on per-trade net (09:00 is -$66/trade regular, -$13 new code; 10:00 is +$45 and +$93).

## 6. How far price had already travelled at entry

ATRs beyond the level in the trade's own direction at entry. Negative means price was on the wrong
side of the level for the trade taken.

New code, against VWAP:

| Extension | n | P&L | win% | per trade |
|---|---|---|---|---|
| < -0.5 (wrong side) | 15 | -$3,022 | 20% | -$201 |
| -0.5 to 0.5 (at level) | 68 | +$6,190 | 43% | +$91 |
| 0.5 to 1.5 | 69 | +$7,480 | 58% | +$108 |
| 1.5 to 3.0 | 84 | +$2,415 | 43% | +$29 |
| > 3.0 (stretched) | 66 | -$3,631 | 35% | -$55 |

Entering against EMA50 is worse still: 8 trades, -$3,028, no winners at all. The regular engine
shows no clean pattern on the same measure, which is itself worth knowing - its trades are spread
across every bucket with no bucket clearly good.

The shape is what the day notes kept describing: the best entries are 0.5-1.5 ATR past the level,
and both ends - taken against the level, or taken after it has run more than 3 ATR - lose. The
tails are small samples (15 and 8 trades) so the wrong-side figures are indicative only.

## 7. Everything else that repeats

- **Side.** Both books made their money short: regular CALL -$7,360 / PUT -$373; new code
  CALL +$160 / PUT **+$9,272**. Over 35 days this is most likely the market's direction in this
  window rather than an edge, and it should not be acted on without a longer sample.
- **Family.** EMA50 is the worst in both: regular -$6,493 over 101 trades, new code -$1,528 over
  33. New code's VWAP bots are its best (+$7,410 over 132).
- **Ticker.** Regular lost -$7,647 on SPY alone over 89 trades (-$86/trade). New code is positive
  on all three, with SPY the weakest at +$5/trade.
- **Refusals.** Regular refused 364 entries, 313 of them LOSS_ROOM, with SPY-RANGE (172) and
  IWM-RANGE (126) absorbing most of them. New code refused 125, split 68 LOSS_ROOM / 57 NO_FILL,
  again led by SPY-RANGE (73). In both engines the loss cap falls hardest on the range bots
  regardless of whether those bots are the ones losing.
- **Exit mix.** New code: 126 targets at +$773 each against 176 stops at -$500 each. The 2:1
  target with a 43% hit rate is close to the break-even line by construction, which is why the
  exit arithmetic in section 4 moves the result so much.

## What to test next, in order

1. Break-even stop on the new code, arm $250-$500. Stable across the sweep, no change in trade
   count, worth roughly +$8k over these 35 days on bar-close fills.
2. Block entries taken against VWAP or EMA50 - the wrong-side buckets. Small samples, but they
   lose at -$201 and -$378 per trade and nothing defends them.
3. Correlated clusters on the **regular** engine only (-$107/trade). Leave the new code's alone.
4. Nothing on re-entry after a stop. The data says it is fine.

## Caveats

- MFE and MAE come from minute closes, so every excursion number is a floor and the break-even
  simulation is optimistic about when the arm is reached and pessimistic about intrabar scratches.
- The break-even simulation assumes a fill at exactly break-even. Real fills would be worse, and
  the new-code gain of roughly +$8k should be discounted for that.
- 35 sessions is a small sample for anything cut more than two ways. The extension tails, the
  side split and the 40-minute hold bucket are all under 20 trades.
- 2026-12-18 is the session this ran on. Entries closed at 11:00 so the day is complete, but its
  figures are read from the live log rather than from a saved end-of-day report.
