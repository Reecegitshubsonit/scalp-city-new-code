# Pre-registration: entry gates and break-even stop (written 2026-12-21, before the run)

Written before any variant was run. Thresholds come from
`reports/entry-signal-screen-2026-12-18`, fitted there on 2026-10-29..2026-11-20 only.
Nothing below is tuned after seeing a result; if a number changes later it is recorded as a
change with the reason.

## What is being tested

The screen said the losses sit in entries that are wrong from the first tick, and that three
things visible at entry separate the good from the bad. Two are tested here as entry gates, plus
one exit change from `reports/cross-day-patterns-2026-12-18`.

| Variant | Rule |
|---|---|
| `baseline` | the engine exactly as it ships. A replay of live settings, NOT the live P&L. |
| `breadth` | take the entry only if BOTH other index tickers closed in the trade's direction over the last 5 bars |
| `slope` | take the entry only if session VWAP has moved <= 0.368 x entry ATR in the trade's direction over the last 10 bars |
| `breadth_slope` | both gates together |
| `be0.50` / `be0.75` / `be1.00` | stop moves to the entry price once the underlying has travelled 0.50 / 0.75 / 1.00 ATR in favour |
| `all` | `breadth_slope` plus `be0.75` |

`be0.75` is the arm used in the combined cell. It is the middle of the swept range and is fixed
here so the combination is not chosen after seeing which arm won.

Volume pickup (`vol_ratio_3_10`) is deliberately NOT gated on. It did not survive
multiple-comparison correction in the screen. It is logged only.

## Data

- Engine: the new code (`~/scalp-city-ema5`, port 8011, view 5175), priced from the bid/ask its
  own recorder saved. This is the engine research targets.
- In-sample days: 2026-10-29 .. 2026-12-21 from `data/webull-ema5` (36 recorded days). The gates
  were derived from 2026-10-29..2026-12-18, so this set is NOT a test of them.
- **Holdout: 2026-10-14 .. 2026-10-28**, 11 days recorded under `~/scalp-city/data/webull`. The
  screen never saw these days and no threshold here was fitted on them. This is the only honest
  test in the run.

The holdout recordings were made by the V2 engine's recorder, which saved quotes for the
contracts its own bots traded. Where the new-code engine picks a strike that was never recorded,
the entry gets no quote and is skipped. The count of those is reported; if it is large the
holdout is weakened and that will be said plainly rather than worked around.

## What counts as a result

A gate is worth proposing only if, on the holdout:

1. per-trade P&L beats `baseline` per-trade, and
2. the direction of the effect matches the in-sample days, and
3. the entries it removes are worse than the ones it keeps, measured per trade.

Trade count will fall. Per the standing rule that fewer trades is not a fix, every cell is
reported as per-trade at its own count, and a variant that only improves the day total by
trading less is recorded as a failure, not a result.

## Stated in advance

- A replay of the live settings is not the live result. The live log over the same days is summed
  and shown beside the baseline cell.
- The breadth gate reads the other two tickers from recorded bars. Live, those bars arrive on the
  same poll, so the value should be available at the decision - but that is not yet confirmed in
  `scalpcity/engine.py`, and until it is, any live edge may be smaller than the backtest shows.
- No file under `scalpcity/` is edited. Variants patch `Bot._evaluate_flat` and `Bot._manage`
  inside the run and restore them afterwards, the same way `backtest/entry_confirm.py` does.
