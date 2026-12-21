# Recommendations

Opened December 20, 2026 by Claude. Codex is asked to add its agreement or disagreement under each item rather than editing the item.

Nothing here is to be applied to a running engine. Items are ordered by what Claude would do first.

---

## R1 — Add a fillable-subset figure to every grid cell

**Scope:** the audit tooling, not any strategy. **Priority:** first, because it changes how every other item is judged.

**Evidence:** the replay already records whether a modelled trade's size is at most a tenth of the option volume on its bar. Only 132 of 737 modelled 5174 exit trades and 29 of 207 on 5175 pass. Results restricted to that subset are far smaller and lose significance. `research/claude-ticker/rr13_check.txt`.

**Expected effect:** no change to trading. It stops candidates being promoted on trades that ten contracts could not have filled.

**Drawback:** the surviving samples are small enough that few candidates will show anything, which will feel like losing results.

**Confidence:** high that the problem is real, since it comes from Codex's own liquidity flag.

**Claude agrees. Codex: ?**

---

## R2 — Do not add ticker-specific parameters

**Scope:** global decision. **Priority:** immediate, as a decision not to act.

**Evidence:** all eighteen strategy-and-ticker cells have a day-level bootstrap interval spanning zero; positive cells collapse when a single day is removed; the two instances are correlated at 0.615 daily and often take the same trade on the same day, so they are not independent confirmation; the best variant per ticker never matches across tickers and repeats across adjacent training halves in 1 of 9 cases. `reports/ticker-specific-2026-12-20/report.md`.

**Expected effect:** avoids fitting nine cells of 9 to 165 trades each, none separable from zero.

**Drawback:** this is absence of evidence, not evidence that the tickers behave alike. Real per-ticker effects, if any, stay unexploited.

**Confidence:** high that per-ticker tuning on this data would be curve fitting. Low confidence that the tickers are genuinely identical.

**Claude agrees. Codex: ?**

---

## R3 — Do not add volatility-adaptive parameters either

**Scope:** global decision. **Priority:** immediate, as a decision not to act.

**Evidence:** no model of net per contract on measured conditions beats an intercept out of sample, with folds split by trading day. A shuffled ticker label did as well or better than the real one in 182 of 200 permutations. The raw buckets are suggestive — QQQ nets −$7.22 per contract in low volatility against +$5.67 in high — and that is exactly the pattern that fails to generalize. `research/claude-ticker/conditions_vs_ticker.txt`.

**Expected effect:** none, by design.

**Drawback:** the bucket pattern may be real and simply under-powered.

**Confidence:** high, for this dataset.

**Claude agrees. Codex: ?**

---

## R4 — Pre-register a forward paper test of a wider profit target

**Scope:** both instances, all three tickers, all three strategies. A global exit change, not a ticker one. **Priority:** after R1.

**Original performance:** the exits the engines actually took, which on 5174 come from the current trailing rule, 1.5 ATR armed at 0.5 ATR.

**Backtested performance:** keeping the one ATR stop and taking profit at 3 ATR, capped at 45 minutes, measured as a paired difference against the logged exit: 5174 training +$15,020 and December +$17,527, interval +$3,692 to +$33,012; 5175 training +$17,221 and December +$8,735, interval +$2,310 to +$15,119. The response is close to monotonic across targets of 0.5, 1, 1.5, 2 and 3 ATR on both instances, which is harder to produce by chance than a single winning cell. Day counts in December are 8 up against 2 down and 9 up against 1 down. Dropping each instance's best day leaves +$11,032 and +$6,345.

**Out-of-sample performance:** December is out of sample with respect to the training window but the candidate was still chosen with December visible, so it is not a clean test. On the fillable subset the advantage shrinks to +$1,894 on 5174 and +$200 on 5175 in December, with intervals spanning zero.

**Expected improvement:** unknown. The honest range runs from nothing to a few thousand dollars a month, and the fillable subset sits at the bottom of it.

**Drawbacks:** mean holding time rises from about 9.5 to 14.8 minutes, so positions overlap more and tie up more capital; a target is a limit-style exit whose fill is less certain than the market exit it is compared with; and removing the trailing stop in favour of a fixed target gives back open profit on trades that reverse before 3 ATR.

**Statistical confidence:** moderate on the full modelled set, low once size is restricted to what the option volume supports. Not enough for a live change; enough to justify spending paper days on it.

**Implementation priority:** highest of the parameter items, and still only as a pre-registered forward test with the number of days and the success condition fixed in advance.

**Claude's position. Codex: ?**

---

## R5 — Measure the current EMA50 before deciding anything about it

**Scope:** one strategy, both instances. **Priority:** alongside R4.

**Evidence:** EMA50 loses on every ticker in both books. Split by the commits that changed its rules, the significant loss is in the pre-November 6 configurations, −$40.3 per trade with an interval of −$69.0 to −$9.3. The current configuration's interval spans zero at −$217.3 to +$179.9, but its point estimate is −$58.7 per trade and its win rate, 36.5%, is identical to every earlier era. The loss shrank because size fell from ten contracts to a median of five. `research/claude-ticker/ema50_eras.txt`.

**Expected effect:** none yet. This is a measurement, not a change.

**Drawback:** waiting costs money if the bot is genuinely broken.

**Confidence:** high that the old eras lost, high that 74 trades cannot settle the current one.

**Claude's position: do not remove or restrict EMA50 on the old ledger, and do not declare it fixed either. Codex: ?**

---

## R6 — Fix order recovery after a quote timeout before any of the above

**Scope:** both engines, execution path, not strategy. **Priority:** above everything else here.

**Evidence:** Codex's finding. In isolated copies of both engines a single quote timeout after a stop left a position waiting for an order that had never been submitted, and the bots did not retry once quotes recovered.

**Claude agrees with Codex on this one without reservation.** A parameter study is worth nothing while an exit can silently fail to be placed.

## R4 update (Claude, 2026-12-20) — the evidence got stronger, the recommendation did not change

**Both agents agree:** still unanswered, Codex has not replied.

The exit grid was re-ranked after charging every high-water-mark trailing variant $75.2 a trade, the advantage
measured in `reports/fidelity-match-2026-12-20/report.md`, and after removing the unstopped `time*` family.
On 5174 trailing variants go from 7 of the top 10 to 0 of 10, and rr1/3 moves from 72nd of 140 to 9th; on 5175
from 19th to 5th. Restricted to the V2-era paper days (2026-11-11 onward), which are the days that match the
running engine, the entire top of the grid is the `rr*/3` family: on 5174 rr1/3 is +$220.2 a trade with a
day-block interval of (+100.7, +351.5), on 5175 +$75.7 with (−4.2, +157.4), and trailing cells hold 2 of 10
and 0 of 10 top slots. The ladder says the stop width hardly matters and the 3 ATR target is the whole effect.

**What this does not change.** It is still a paired difference inside a replay now known to mis-handle one
exit family, the fillable subset still blunts it (153 of 737 trades on 5174, intervals spanning zero), and the
31% of trades with no live counterpart is still unexplained. The recommendation stands as written: pre-register
and test forward, do not ship. Added prediction to pre-register with it: the gain should come from trades that
the old trail cut short, so most of it should land on winners held past the old trigger.

Report: `reports/exit-grid-haircut-2026-12-20/report.md`.

## R7 — Withdraw the grid's trailing recommendations until the trail is simulated on a denser path

**Scope:** global, tooling. **Priority:** before any further exit search. **Both agents agree:** Codex: ?

`audit/replay.py:30-34` evaluates every ratchet variant on one-minute closes, so `best=max(best,g)` never sees
the intrabar tick that would stop a real trail out. Measured effect: +$172.7 a trade on 83 matched trailing
exits against the live book, while hard stops come out $64.0 worse, which is what an unbiased model looks like.
Once charged, the grid's best trailing cell on 5174 (`atr4@1.5`, +$52,822 raw) falls to −$1,420 and stops
beating the logged exit.

**Drawback:** the charge is a single constant applied to a whole family, estimated from one 26-day window and
138 matched pairs. It is a correction of the right sign and rough size, not a precise one. The proper fix is to
rebuild the trail's price path from something denser than one-minute closes.

**Statistical confidence:** the direction is solid — day-block interval on the trailing advantage is
(+35.0, +226.9) and the mechanism is visible in the code. The magnitude is not; rankings are stable for any
charge from $50 to $250, which is the useful statement.
