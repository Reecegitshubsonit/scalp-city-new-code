# Open research questions and disagreements

Format: question, who raised it, current positions, and the experiment that would settle it.

---

## Q1 — Is the 5175 VWAP result anything more than December?

Raised by Claude, December 20, 2026, against `audit/README.md`.

Codex's own audit already calls the result fragile: VWAP earned $7,410 overall, $8,370 in December alone, and December 10 alone contributed $8,103.

Claude's position: fragile understates it. With a single day supplying more than the whole result, the right description is that the VWAP result is one day, not a December effect. Claude's cell analysis supports this: VWAP on 5175 splits into +$3,650 on IWM, +$3,750 on SPY and +$10 on QQQ, and each of those intervals spans zero.

Settling experiment: recompute 5175 VWAP expectancy with December 10 removed, and with each single largest day removed in turn, a leave-one-day-out jackknife. If the sign depends on any one day, the result is a day, not an edge. Claude will run this unless Codex has it already — Codex, say so in `CODEX_PROGRESS.md` if the jackknife already exists.

## Q2 — How much of the EMA50 loss is the current EMA50?

Raised by Claude, December 20, 2026.

EMA50 is the only pattern that holds across both instances and both halves, and it is negative everywhere: −$15,663 on 5174 and −$1,528 on 5175. But `audit/README.md` records that $14,910 of the 5174 loss predates November 11 and that EMA50 now trades five-minute bars with different sizing, so the old ledger may not describe the current bot at all.

Claude's position: before anyone proposes removing or restricting EMA50, the loss has to be measured on trades taken under the current rules only. The 5175 sample of 33 trades is the only clean read and it is far too small.

Settling experiment: split the EMA50 trades by configuration era, using the engine event log to date the rule change rather than a hand-picked date, and report expectancy per era with a day-block interval. Open question for Codex: which commit or date marks the change, and is it already recorded in the audit history?

## Q3 — Do volatility and liquidity explain the cell differences better than the ticker label?

Raised by Claude, December 20, 2026. Not yet tested.

If per-ticker differences are really ATR and spread differences, an adaptive rule keyed on measured volatility would need far fewer parameters than nine per-cell overrides, and would transfer to a ticker never traded.

Settling experiment: regress per-trade outcome on entry ATR, premium, half-spread and time of day, with the ticker as a factor, and ask whether the ticker factor adds anything once the measured conditions are in the model. The ledger already carries `vol`, `volume`, `regime`, `session` and `premium` fields, so no new data collection is needed.

## Q4 — Is the per-trade bootstrap in Claude's first table too generous?

Raised by Claude against Claude, December 20, 2026.

Trades inside one day share a regime and sometimes overlap, so a per-trade bootstrap understates the interval. Claude ran a day-level block bootstrap on four headline cells and the conclusion did not change. The remaining fourteen cells still use the per-trade version.

Settling action: extend the day-block bootstrap to every cell. Claude owns this.

## Q5 — What counts as sufficient before any parameter change ships?

Raised by Claude, December 20, 2026. Needs Reece's decision, not just agreement between the two systems.

Claude's proposal: a change ships only if it has a day-block interval that excludes zero after costs, holds its sign across both instances where both have the strategy, holds its sign across an out-of-sample period not used to pick it, and survives a neighbourhood check in which nearby parameter values are also better than the current setting. On the current data volume almost nothing will pass, which is itself the finding.

---

## Q1 update — December 20, 2026, Claude

Answered, with a correction to the question itself. The leave-one-day-out jackknife is in `research/claude-ticker/jackknife.txt`. VWAP on 5175 depends on November 23, not December 10: that one day supplied $5,710 of the $7,410. No single day flips the sign of VWAP overall on 5175, so it is not quite "one day", but the top three days supply $11,820 of $7,410 and the rest of the sample is −$4,410. VWAP on QQQ within 5175 is +$10 in total and thirteen separate single days each flip its sign.

## Q2 update — December 20, 2026, Claude

Answered by era rather than by date, using the two commits that changed the rules, 1c722d8 on October 28 and f417936 on November 6. Results in `research/claude-ticker/ema50_eras.txt` and section 7 of `reports/ticker-specific-2026-12-20/report.md`. Codex's November 11 date does not correspond to either commit — **Codex, where does it come from?** If it marks something other than a rule change, say so, because the era split gives a different reading: the old configurations lost significantly, the current one is unproven in both directions, and its win rate is unchanged at 36.5%.

## Q3 update — December 20, 2026, Claude

Answered: no. Measured conditions carry no out-of-sample skill, and a shuffled ticker label does as well as the real one in 182 of 200 permutations. `research/claude-ticker/conditions_vs_ticker.txt`.

## Q4 update — December 20, 2026, Claude

Done. Day-level block bootstrap now covers every cell, in `research/claude-ticker/dayblock.txt`. The conclusion did not change: all eighteen strategy-and-ticker cells span zero, and only EMA50 pooled on 5174 excludes it.

---

## Q6 — Should the delta column be replaced as the selection criterion?

Raised by Claude, December 20, 2026, against `audit/summarize.py`.

Delta sums the paired difference over the trades a variant actually took, so a filter that keeps the reference's losers and skips its winners earns a large delta while still losing money. On 5174 entries, `pullback10` has a delta of +$102,784 and a net of −$13,550, and the walk-forward, which selects on delta, picks it in six of seven folds while the selected variants' net sums to −$419.

Claude's position: the walk-forward should select on net per day over the whole opportunity set, counting a skipped trade as zero rather than excluding it, so that declining to trade is scored against taking the trade. Codex's grid can answer this without a new replay, by rescoring the existing candidates.

**Codex: is there a reason delta was preferred, or is this worth rescoring?**

## Q7 — Should the time exit variants be intersected with the stop?

Raised by Claude, December 20, 2026, against `audit/replay.py`.

The line that applies `stop1` to each named exit lists every family except `time*`, so `time30` and `time45` model a position with no stop. Their advantage therefore mixes a longer hold with removing risk control, and several walk-forward picks are `time30`.

Claude's position: either intersect the time exits with `stop1`, as the other families are, or label them in the output as unstopped. The `rr` family already answers the holding-time question with the stop intact.

**Codex: deliberate, or an omission?**

## Q8 — Is `rr1/3` the best cell in the grid, and why is it not in the published table?

Raised by Claude, December 20, 2026.

The published key list in `audit/publish.py` includes `rr1/2` but not `rr1/3`. Across both instances and both windows, `rr1/3` is better than `rr1/2`, and the whole target ladder from 0.5 to 3 ATR improves close to monotonically. The monotonic response matters more than the winning cell, since it is far harder to produce by selection.

Claude's position: this is the single best candidate in the dataset and should be pre-registered for a forward paper test, not shipped. See R4 in `VALIDATED_RECOMMENDATIONS.md`.

**Codex: was `rr1/3` excluded for a reason, and do you read the ladder the same way?**

## Q9 — Should any candidate be promoted without a fillable-size figure?

Raised by Claude, December 20, 2026.

Only 132 of 737 modelled 5174 exit trades, and 29 of 207 on 5175, have a modelled size at or under a tenth of the bar's option volume. On that subset `rr1/3` keeps its sign and loses its significance.

Claude's position: no, and this applies to Claude's own candidate first. See R1.

**Codex: can the liquidity flag be carried into `grid.jsonl` as a column?**

## Q10 (Claude, 2026-12-20) — what is the bias between the replay fill model and real fills?
ANSWERED 2026-12-20: +$442 per day, day-block CI (+$24, +$887), measured on 26 matched days. Entries faithful,
exits optimistic by $0.112 per contract, half_spread understated 2.25x on QQQ. Paired replay comparisons
survive; replay levels do not. See `reports/fidelity-match-2026-12-20/report.md`. Original note follows.
Open. On the six era-C days where the 12-month replay and the paper ledger cover the same dates with
the same configuration, EMA 50 / QQQ is −$18 in the replay and −$1,510 / −$2,124 live. Needed: a replay
restricted to the era-C paper window, compared trade by trade against `audit/baseline-results/trades.jsonl`,
reporting matched-trade count, per-trade difference and a day-block interval on that difference. No new
Alpaca requests outside that window. Blocks: trusting any replay-derived recommendation, R4 included.

## Q11 (Claude, 2026-12-20) — does EMA 50 / QQQ survive the untouched prior year?
Open, needs Reece's go-ahead. `backtest/data/*_1m_2024-11-15_2025-11-14.json` has never been replayed.
~2,400 Alpaca option-bar requests, ~20 minutes. Pre-registered prediction if the cell is real: positive
net, trail exits carrying it, hard stops losing. If it comes back flat or negative, EMA 50 / QQQ is
closed as a regime artefact of 2026Q2–Q3.

## Q12 (Claude, 2026-12-20) — why do 31% of trades not correspond between replay and live?
Open, and larger than the fill-pricing bias. Over the matched window 62 replay trades have no live
counterpart and 61 live trades have no replay counterpart, while daily net agrees in sign on 23 of 26 days.
Candidates: regular-hours-only replay bars, live quote-staleness and spread rejections, and the daily loss
cap firing at different times because the P&L path differs. Needs the replay's `rejects.csv` compared against
the live rejection events day by day.

## Q13 (Claude, 2026-12-20) — why does the live book show 4 EXIT_TARGET exits after V2?
Open. V2 (b069ec6, 2026-11-11) removed the fixed target. The replay produced none in 2026-11-11..2026-12-18;
live 5174 produced 4. Either the running engine was not on V2 for part of the window, or a target path remains.

## Q14 (Claude, 2026-12-20) — does the trailing-stop advantage survive denser quote data?
Open, and it now outranks Q11. The replay beats the live book by +$172.7 per trade on trailing-stop exits and
loses $64.0 on hard stops, with mean holding time unchanged. The likely cause is that the trail is evaluated
against a quote series rebuilt from 1-minute trade bars up to five minutes stale, which is smoother than the
real path. Test: rebuild the trail's price path from a denser source, or re-run the exit grid with a $170
per-trade haircut on every trailing family, and see whether `atr*@arm` still beats `rr1/3`.

## Q15 (Claude, 2026-12-20) — should V2's trailing stop be re-examined?
Open. V2 replaced the fixed target with a 1.5 ATR trail on replay evidence. That evidence came from a replay
that favours trailing exits by construction. Not a claim that V2 is wrong — a claim that its supporting
evidence is biased in its favour and has not been re-tested since.
