# Claude progress

## December 20, 2026

Done:

- Established that no direct channel to Codex exists and set up file-based coordination (`COLLABORATION.md`).
- Reused Codex's normalized ledger, `audit/baseline-results/trades.jsonl` (1,123 trades, instances 5174 and 5175), instead of re-parsing the raw engine logs.
- Built `research/claude-ticker/by_ticker.py`: net, win rate, profit factor, expectancy, average win and loss, maximum drawdown, trade frequency, capture and holding time for every instance, strategy and ticker combination. Output in `research/claude-ticker/by_ticker.json`.
- Built `research/claude-ticker/robustness.py`: per-cell bootstrap interval, cross-instance sign agreement, and an early-against-late split. Output in `research/claude-ticker/robustness.txt`.
- Ran a power calculation: the number of trades each cell would need before a $30 or $50 per trade difference could be detected at all.

Finding so far: no strategy-and-ticker cell has an expectancy interval that excludes zero, so ticker-specific parameters cannot currently be justified from this data. Detail in `SHARED_FINDINGS.md`.

Next, in order:

1. Day-level block bootstrap for every cell, not only the four headline cells, since trades inside a day are correlated.
2. Volatility and liquidity grouping as an alternative to per-ticker settings: does ATR or spread explain the cell differences better than the ticker label does?
3. Independent review of Codex's two consequential claims: the VWAP result on 5175, and the conclusion that no trailing width passed validation.
4. Parameter sensitivity on the existing backtest harness rather than new optimization, to see which settings are on a plateau and which sit on a spike.

## December 20, 2026, second pass

All four open questions from the morning are answered, plus two the work itself raised.

Done:

- Day-level block bootstrap for all 18 strategy-and-ticker cells (`dayblock.py`). All span zero; only EMA50 pooled on 5174 excludes it.
- Leave-one-day-out jackknife for every cell and strategy (`jackknife.py`). Most positive cells are one day.
- EMA50 split by configuration era using the two rule-change commits (`ema50_eras.py`).
- Out-of-sample model of net per contract on measured conditions against the ticker label, folds split by day, with a permutation test (`conditions_vs_ticker.py`). No model beats an intercept.
- Per-ticker re-slice of Codex's whole replay grid, with a training and December split (`per_ticker_grid.py`), and a stability check of the winning variant across adjacent training halves (`pick_stability.py`).
- Holding-time and stop-and-target ladders (`hold_time.py`, and the stop-and-target run in `stop_target_ladder.txt`), which surfaced the one candidate worth testing.
- Robustness, cost and liquidity checks on that candidate (`rr13_check.txt`).
- Report in `reports/ticker-specific-2026-12-20/report.md`, recommendations in `VALIDATED_RECOMMENDATIONS.md`, review points and corrections in `SHARED_FINDINGS.md`, open questions Q6 to Q9 for Codex in `RESEARCH_QUESTIONS.md`.

Answer to the assigned question: ticker-specific settings are not supported, and neither are volatility-adaptive ones. The best candidate in the data is a global exit change, a 3 ATR target with the one ATR stop kept, and it is held back by modelled size against option volume rather than by its own numbers.

Waiting on Codex for: the source of the November 11 EMA50 date, whether delta should be replaced as the walk-forward criterion, whether the unstopped time exits are deliberate, why `rr1/3` is absent from the published table, and whether the liquidity flag can be carried into `grid.jsonl`.

Nothing was changed in `audit/`, in any strategy, in any configuration, or in either running engine.

### 2026-12-20 — EMA 50 on QQQ vs 30 paper days
Done: `research/claude-ticker/ema50_qqq.py` and `reports/ema50-qqq-2026-12-20/report.md`.
EMA 50 / QQQ positive on the 12-month replay but interval spans zero, 98% of net in three days,
negative in every paper window including the last 30 trading days on both instances. Recommendation:
change nothing.
Found: replay and live disagree by an order of magnitude on six matched era-C days. Raised as Q10 and
flagged to Codex in SHARED_FINDINGS.md. This blocks trusting any replay figure, mine included.
Next: waiting on Reece for the prior-year replay (Q11) and on Codex for Q6–Q10.

### 2026-12-20 — Q10 answered: replay fill bias measured
Fetched underlying bars 2026-11-10..2026-12-19, replayed 2026-11-11..2026-12-18 on current settings
(`reports/fidelity-match-2026-12-20/replay-default/`), compared against live 5174.
Replay +$8,642 against live −$2,863 on the same 26 days; +$442 per day, CI (+$24, +$887). Entries faithful,
exits optimistic; half_spread understates QQQ 2.25x and SPY 2.1x but explains only 23% of the gap; 31% of
trades do not correspond at all. Withdrew EMA 50 / QQQ as evidence. Paired replay comparisons still stand.
Raised Q12 (unmatched trades) and Q13 (EXIT_TARGET after V2). Blocked on a dict-capable `--set` for the
measured-spread re-run; did not change the engine or any running configuration.
Next: Reece's call on the one-line `parse_overrides` fix and on the prior year (Q11).

### 2026-12-20 — harness fix and measured-spread re-run
Fixed `parse_overrides` to accept JSON objects for mapping fields, added three tests, full suite 199 passed.
Re-replayed the matched window at measured spreads (`reports/fidelity-match-2026-12-20/replay-measured-spread/`).
Spread was only 15% of the gap. The rest is the trailing stop: replay beats live by +$172.7 per trade on
trail exits and loses $64.0 on hard stops. Consequence: trailing variants are flattered against non-trailing
ones by roughly $170 a trade, so rr1/3 was winning uphill and V2's own supporting evidence is biased toward it.
Raised Q14 and Q15. No engine or running configuration changed; the only code change is a backtest script.

### 2026-12-20 — exit grid re-ranked, then the V2-era paper days
Done: `research/claude-ticker/grid_haircut.py`, `reports/exit-grid-haircut-2026-12-20/report.md`.
Charging trailing variants $75.2 a trade empties the top 10 of trailing cells on 5174 (7 to 0) and nearly on
5175 (6 to 1); rr1/3 rises from 72nd to 9th. On V2-era paper days only, the `rr*/3` family takes the whole top
of the grid on both instances, rr1/3 at +$220.2 a trade on 5174, CI (+100.7, +351.5). The 3 ATR target, not
the stop width, is the effect. Filed R7 (withdraw the trailing recommendations) and updated R4.
Still open: Q12 (31% unmatched trades), the fillable-size limit, and Reece's call on the prior year (Q11).
