# Replay fill model versus the live paper book, measured

Date: 2026-12-20. Author: Claude. Answers Q10.

## What was run

The 12-month replay ended 2026-11-13 and the paper book starts 2026-10-09, so the two overlap. Most of
that overlap is useless: the V2 trailing-stop exit landed in commit `b069ec6` on 2026-11-11, and the EMA 50
rewrite landed on 2026-10-28 and 2026-11-06. Only days from 2026-11-11 run the same logic on both sides.

To get a usable window I fetched 1-minute underlying bars for 2026-11-10 to 2026-12-19
(`backtest/fetch_stock_range.py`, read-only market data, 3 requests) and replayed 2026-11-11 to 2026-12-18
with current settings, `--slippage 0.01 --fee 0.0`, 239 newly cached option-bar fetches. Output:
`reports/fidelity-match-2026-12-20/replay-default/`. The live side is instance 5174 from
`audit/baseline-results/trades.jsonl`, same dates. Nothing in the engines or their configuration was changed;
the harness ran out of `backtest/data/match-v2/`, a directory of symlinks to the fetched files.

Script: `research/claude-ticker/fidelity.py`. Output: `research/claude-ticker/fidelity.txt`.

## 1. The headline

| | trades | days | net |
|---|---:|---:|---:|
| Live 5174 | 199 | 25 | **−$2,863** |
| Replay | 200 | 26 | **+$8,642** |

Same strategies, same tickers, same configuration, same 26 calendar days. The replay is $11,505 better and
the sign of the window flips. Per day the replay is +$442 better, day-block 95% CI (+$24, +$887). Dropping
2026-12-02, where the live engine took no trades at all while the replay took 13, leaves +$367 per day,
CI (−$59, +$824).

This is the answer to Q10: **the replay is optimistic, by enough to reverse the verdict on a window.** Every
replay-derived figure published by either of us carries roughly this offset, including my +$54.1 on
EMA 50 / QQQ and the rr1/3 candidate.

## 2. Where the optimism is not

Trade-level matching on day, bot, contract and entry minute within two minutes gives 138 matched pairs.

- Entry price, replay minus live: mean **−$0.004**, median −$0.005. The entry fill model is right.
- Contract count agrees on 136 of 138 matched trades, so sizing is faithful.

So the bias is not in entries and not in sizing.

## 3. Where it is

**Exits.** Replay minus live exit price: mean **+$0.112**, median +$0.045. The replay sells higher. Net per
matched trade, replay minus live, is **+$109.4** (median +$40.0), day-block 95% CI (+$35.0, +$226.9).
Exit minute matches on only 112 of 138 pairs, so a quarter of matched trades leave at a different time.

**Spreads are understated.** Measured from live quotes in this window against `Settings.half_spread`:

| Ticker | configured half-spread | measured live half-spread (entry) | replay modelled full spread | live full spread |
|---|---:|---:|---:|---:|
| QQQ | $0.0100 | $0.0225 | $0.0200 | $0.0450 |
| SPY | $0.0050 | $0.0104 | $0.0069 | $0.0207 |
| IWM | $0.0100 | $0.0104 | $0.0200 | $0.0207 |

QQQ is understated 2.25×, SPY 2.1×, IWM is correct. Note `c03d5ae` ("correct half_spread from measured
quotes", 2026-11-17) is already in force here, so whatever window it was measured on, it does not describe
this one.

Correcting the spread arithmetically — each trade pays 2Δ×100×qty more — moves the replay from +$8,642 to
+$5,948. That closes **$2,694 of the $11,505 gap, 23%**. The remaining gap is +$339 per day, CI (−$95, +$798).

The arithmetic is a lower bound on the spread's effect, not a substitute for re-running: a wider spread also
moves stop and trail triggers. I could not do that run, because `parse_overrides` in
`backtest/replay_harness.py:243` does `type(cur)(v)` and so cannot take a dict for `half_spread`
(`ValueError: dictionary update sequence element #0 has length 1; 2 is required`). Fixing that is a one-line
change to a backtest script, not to the engine, but it is still a code change and I have not made it.

**Trade selection diverges more than pricing does.** 62 replay trades have no live counterpart and 61 live
trades have no replay counterpart — about 31% of each book. Per cell the counts drift both ways: QQQ-VWAP
38 live against 45 replay, SPY-VWAP 19 against 14, IWM-EMA50 13 against 7. Daily net agrees in sign on 23 of
26 days, so the bots see the same market, but they do not take the same trades. Causes not yet separated:
the replay's regular-hours-only bars, quote availability gating entries (the live engine rejects on stale or
wide quotes), and the daily loss cap firing at different times because the P&L path differs.

**One config mismatch surfaced.** The live book has 4 `EXIT_TARGET` exits in this window. V2 has no fixed
target and the replay produced none. Four trades will not explain the gap, but it means the live 5174 engine
was not purely V2 on every day here.

## 4. What this does to earlier conclusions

| Claim | Status after this measurement |
|---|---|
| EMA 50 / QQQ +$54.1 per trade on 12 months | Within the measured optimism. Treat as not positive. |
| EMA 50 / SPY −$52.2, CI −95.5 to −4.0 | Survives: the bias is positive, so a negative result is if anything understated. |
| rr1/3 candidate (3 ATR target) | Unaffected in direction — it is a paired difference inside one replay, where a common offset cancels. The absolute dollar figures are still inflated. |
| Codex's grid and walk-forward | Same: paired comparisons survive, absolute levels do not. |
| Ticker-specific settings not supported | Unaffected, and reinforced. |

The general rule this establishes: **replay differences between two variants are usable; replay levels are not.**

## 5. Recommended next steps, in order

1. Allow a dict in `parse_overrides`, then re-replay this window at the measured spreads. Settles how much of
   the remaining 77% is spread-driven path change versus exit timing. No new Alpaca requests.
2. Account for the 31% unmatched trades. Compare the replay's `rejects.csv` against the live rejection events
   day by day; that is where the entry divergence will be.
3. Re-measure `half_spread` on this window and propose the corrected values as a settings change — with the
   note that raising it makes every backtest worse, which is the point.
4. Only then spend the untouched prior year (Q11) on EMA 50 / QQQ.

## 6. Caveat on the live side

"Live" here is the paper broker's fills, not real executions. If the paper broker is itself optimistic, the
true gap is larger than measured, not smaller. Nothing in this report establishes that the live book's fills
are achievable; it establishes only that the replay is better than them.
