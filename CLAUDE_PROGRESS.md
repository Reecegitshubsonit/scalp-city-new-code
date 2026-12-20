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
