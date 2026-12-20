# Data and tooling manifest

Checked December 20, 2026 by Claude. Paths are relative to `/home/ronaldsecret/scalp-city` unless stated.

## Live engines

| Instance | Port | Checkout | Logs | Notes |
|---|---|---|---|---|
| Scalp City V2 (5174) | 8010 | `/home/ronaldsecret/scalp-city` | `logs/*-live.jsonl`, 50 days from October 7 | started with `--daily-loss 800` |
| New code (5175) | 8011 | `/home/ronaldsecret/scalp-city-ema5` | `logs-ema5/`, 73 files | started with `--webull-dir data/webull-ema5 --daily-loss 1000000` |

Neither engine is to be restarted or reconfigured without Reece's approval.

## Normalized datasets, shared basis for trade work

Produced by Codex's `audit/ledger.py` into `audit/baseline-results/`. Treat as read-only.

- `trades.jsonl` — 1,123 closed trades, both instances. Per trade: instance, date, bot, ticker, strategy, side, contract, quantity, entry and exit event, net, gross, holding minutes, entry minute, premium, maximum favourable and adverse excursion, capture, giveback, session, regime, volatility and volume buckets, alignment flags. This is the main shared table.
- `signals.jsonl` — 4,675 signals including the ones that never became trades, with the rejection or control reason. Needed for any question about missed entries.
- `fills.jsonl`, `broker.jsonl` — fill prices, sources and broker round-trip times.
- `quotes.jsonl`, `delays.jsonl` — bid and ask snapshots and feed lag, the basis for execution realism.
- `grid.jsonl`, `walk.jsonl`, `slices.jsonl` — Codex's parameter grids, walk-forward and slice results. Read these before proposing any parameter experiment, to avoid repeating one.
- `days.jsonl`, `controls.jsonl`, `issues.jsonl`, `orphans.jsonl`, `protected.jsonl` — daily rollups, risk control firings, engine faults, unpaired entries.
- `baseline/5174/`, `baseline/5175/` — snapshotted logs and one-minute bars per day, so analyses are reproducible against a frozen copy rather than the live log directory.

## Raw data

- `data/webull/` — 49 trading days of Webull snapshots and bars for the 5174 book. `data/webull-0dte/` holds the zero-day-to-expiry option captures.
- `logs/order_history_raw.json` — broker order history, the only reconciled record of what actually filled.
- `data/exit-safety/`, `data/cache/` — supporting captures.

## Backtesting tooling already available

In `backtest/`, usable without writing anything new: `replay_harness.py`, `paper_audit.py`, `paper_slices.py`, `trail_grid.py` (trailing stop grids), `stops_targets.py`, `entry_hunt.py`, `entry_quality.py`, `signal_edge.py`, `oos.py` (out-of-sample split), `filters.py`, `dte_compare.py`, `moneyness_cost.py`, `greek_hunt.py`, `nick_parity.py`, `morning.py`, `premium_fit_ours.py`.

In `audit/`: `replay.py`, `engine_test.py`, `validate.py`, `capacity.py`, `fault.py`, `control.py`, `protection.py`, `summarize.py`, `ledger.py`.

In `research/claude-ticker/` (Claude's, read-only to Codex): `by_ticker.py` for the instance, strategy and ticker breakdown, `robustness.py` for bootstrap intervals, cross-instance sign agreement and the early-against-late split.

## Earlier reports

`reports/` holds about 50 dated studies, including the ones most likely to overlap new work: `entry-signals-2026-12-16`, `entry-combos-2026-12-16`, `three-strategies-2026-12-16`, `ticker-compare-2026-12-15` and `ticker-compare-12mo-2026-12-15`, `trail-giveback-2026-12-15`, `engine-compare-2026-12-13`, `ema50-oos-2026-12-13`, `cross-day-patterns-2026-12-18`. Check these before starting an experiment.

## Configuration as it stands

From `scalpcity/config.py` on the 5174 checkout: tickers QQQ, SPY and IWM; 10 contracts; daily loss cap $800 engine-wide with QQQ exempt; daily goal $600; no entries from 11:00 ET, flat by 15:55 ET; stop 1 ATR, no fixed target, trailing stop 1.5 ATR armed at 0.5 ATR; maximum spread 15%; measured half-spreads SPY $0.005, QQQ $0.010, IWM $0.010. Bots: VWAP from 9:30 with the trend filter and chop filter, EMA50 10:00 to 10:59 trading its own direction on five-minute bars, RANGE from 9:45 with the trend filter.

There are no per-ticker parameters anywhere in the configuration today. Any ticker-specific proposal would require new plumbing, not just a value change.
