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
