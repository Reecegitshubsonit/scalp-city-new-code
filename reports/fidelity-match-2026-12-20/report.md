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

The arithmetic is a lower bound, not a substitute for re-running, because a wider spread also moves stop and
trail triggers. That run has now been made — see section 3a — and it closes less than the arithmetic predicted.

### 3a. Re-replayed at the measured spreads

`parse_overrides` in `backtest/replay_harness.py` now takes a JSON object for `half_spread` and for any other
mapping or sequence field, with unknown keys rejected; three tests cover it and the suite is green at 199
passed. The window was replayed again with
`--set 'half_spread={"SPY":0.0104,"QQQ":0.0225,"IWM":0.0104}'`, output
`reports/fidelity-match-2026-12-20/replay-measured-spread/`.

| | trades | net | modelled spread | entry price vs live |
|---|---:|---:|---:|---:|
| Replay, configured spread | 200 | +$8,642 | $0.018 | −$0.004 |
| Replay, measured spread | 196 | +$6,962 | $0.031 | +$0.002 |
| Live 5174 | 199 | −$2,863 | $0.033 | — |

The spread model is now correct: modelled $0.031 against live $0.033, and the matched-trade entry price is
within a fifth of a cent. The gap closes from +$442 to **+$378 per day**, day-block 95% CI (−$50, +$822) —
$1,680 of $11,505, about **15%**, less than the 23% the arithmetic predicted, because the wider spread also
trips stops earlier and that partly offsets.

So the spread was real but minor. **The remaining 85% is the trailing stop.**

### 3b. The optimism is in the trail, not the fill

Decomposing the 136 matched pairs by the live exit code:

| Live exit | pairs | net difference, replay minus live |
|---|---:|---:|
| `EXIT_TRAIL_STOP` | 83 | **+$172.7** mean, +$70.0 median |
| `EXIT_STOP` | 52 | −$64.0 mean, −$20.0 median |
| `EXIT_TARGET` | 1 | +$2,100 |

The asymmetry is the whole story. On hard stops the replay is slightly *worse* than live, which is what an
honest fill model should look like. On trailing stops it is +$172.7 better. 83 trail pairs at +$172.7 is
+$14,334; 52 stop pairs at −$64.0 is −$3,328. That accounts for the entire matched-trade gap.

Splitting instead by whether the exit minute agrees:

| | pairs | net difference | exit price per contract |
|---|---:|---:|---:|
| Same exit minute | 112 | +$38.7 mean, +$20.0 median | +$0.047 |
| Different minute | 24 | **+$365.6** mean, +$85.0 median | — |

Mean holding time is 11.9 minutes in the replay against 11.5 live, so the replay is not simply holding longer.
It is leaving at *better moments*.

The mechanism follows from how the replay builds quotes. Option prices come from 1-minute Alpaca trade bars,
accepted up to five minutes old. A trailing stop is a path-dependent exit: it fires on the first adverse tick
after the high-water mark. A quote series reconstructed from sparse, up-to-five-minutes-stale trade prints is
smoother than the real one, so the wiggles that would stop a live trail out are not there. The replay's trail
survives moves that the live trail does not, and then exits at a print that is on average 4.7 cents better even
when the minute agrees.

This is worse news than a mispriced spread. A spread error is a constant that cancels in a paired comparison.
A trail that survives noise the market actually had is a **structural advantage that does not cancel** — it
flatters every trailing variant against every non-trailing one. That directly undermines the exit grid, where
the `atr*@arm` and `pct*@arm` families are trailing and the `rr*` family is not.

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
| rr1/3 candidate (3 ATR target) | **Now looks better, not worse.** rr1/3 removes the trail, and the trail is what the replay flatters. A non-trailing variant beating a trailing reference in the replay is beating it uphill. |
| Codex's grid and walk-forward | Paired comparisons survive only *within* a family. Trailing against non-trailing is biased toward trailing by roughly $170 a trade. |
| V2 itself (trailing stop, no fixed target) | The case for V2 over a fixed target rests on replay evidence that favours trailing exits by construction. Worth re-examining. |
| Ticker-specific settings not supported | Unaffected, and reinforced. |

The rule this establishes is narrower than it first looked: **replay differences are usable only between
variants of the same exit type; replay levels are not usable at all; and anything trailing is flattered.**

## 5. Recommended next steps, in order

1. ~~Allow a dict in `parse_overrides`, then re-replay at the measured spreads.~~ Done, sections 3a and 3b.
   The spread was 15% of the gap; the trailing stop is the rest.
2. Build the quote series for the trail from something denser than 1-minute trade bars, or stop trusting
   trailing results. Option quote data at 1-second resolution would settle it; failing that, every trailing
   variant needs a haircut of roughly $170 a trade before it is compared with a non-trailing one.
3. Account for the 31% unmatched trades. Compare the replay's `rejects.csv` against the live rejection events
   day by day; that is where the entry divergence will be.
4. Re-measure `half_spread` on this window and propose the corrected values as a settings change — with the
   note that raising it makes every backtest worse, which is the point. Measured here: QQQ $0.0225,
   SPY $0.0104, IWM $0.0104 against the configured $0.010 / $0.005 / $0.010.
5. Only then spend the untouched prior year (Q11) on EMA 50 / QQQ.

## 6. Caveat on the live side

"Live" here is the paper broker's fills, not real executions. If the paper broker is itself optimistic, the
true gap is larger than measured, not smaller. Nothing in this report establishes that the live book's fills
are achievable; it establishes only that the replay is better than them.
