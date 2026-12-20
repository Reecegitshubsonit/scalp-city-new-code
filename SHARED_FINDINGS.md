# Shared findings

Each entry is dated and signed. Append; do not rewrite another system's entry.

---

## 2026-12-20 — Claude — Ticker-specific settings are not supported by the current data

Source: `audit/baseline-results/trades.jsonl`, 1,123 closed trades. Scripts: `research/claude-ticker/by_ticker.py`, `research/claude-ticker/robustness.py`.

### Expectancy per trade, dollars

| Strategy | Ticker | 5174 expectancy (n) | 5175 expectancy (n) |
|---|---|---:|---:|
| EMA50 | IWM | −27.9 (165) | −50.0 (11) |
| EMA50 | QQQ | −45.2 (94) | −51.8 (13) |
| EMA50 | SPY | −67.4 (101) | −33.9 (9) |
| RANGE | IWM | −37.6 (92) | +26.9 (52) |
| RANGE | QQQ | +54.1 (80) | +124.6 (41) |
| RANGE | SPY | −6.4 (73) | −67.3 (44) |
| VWAP | IWM | +4.0 (78) | +83.0 (44) |
| VWAP | QQQ | −31.9 (75) | +0.2 (45) |
| VWAP | SPY | −92.5 (63) | +87.2 (43) |

### What the statistics say

1. **No cell is distinguishable from zero.** A 4,000-sample bootstrap of per-trade expectancy gives an interval that spans zero in all 18 cells. The widest cells are the QQQ ones, where single trades reach several thousand dollars.
2. **The instances disagree on three of nine cells.** RANGE on IWM, VWAP on QQQ and VWAP on SPY have opposite signs across 5174 and 5175. Those three are exactly the cells a ticker-specific rule would be built on.
3. **Early and late halves disagree on eight of sixteen testable cells.** Several flips are large, for example VWAP on SPY in 5175 going from −26 early to +177 late.
4. **A day-level block bootstrap does not rescue the positive cells.** Resampling whole days rather than trades: RANGE/QQQ on 5174 gives −138 to +270, RANGE/QQQ on 5175 gives −199 to +483, VWAP/IWM on 5175 gives −19 to +186. Only EMA50/SPY on 5174 is almost entirely negative, −140 to −1.
5. **The data volume needed is far beyond what exists.** To detect a true $50 per trade difference at 80% power: IWM cells need roughly 100 to 450 trades, SPY cells 370 to 2,100, and QQQ cells 800 to 4,000. At the current 1 to 6 trades per ticker per day, the QQQ cells would need one to several years of paper trading.

### Reading of this

The only pattern that survives both instances and both halves is directional and negative: EMA50 loses on every ticker in both instances. Everything positive is either instance-specific or half-specific.

This argues against ticker-specific overrides as a first move. Per-ticker tuning would fit nine cells of 9 to 165 trades each, with no cell separable from zero, which is a textbook setup for curve fitting. It does not argue that the tickers are identical; the data is simply too thin to tell. The honest statement is that this dataset cannot currently distinguish any ticker from any other on any strategy.

### Where Claude agrees with Codex

The audit conclusion that there is no demonstrated sustainable edge is consistent with this analysis, reached by a different route. Claude also agrees that the exit failure after a quote timeout outranks any parameter work.

### Open points, detail in RESEARCH_QUESTIONS.md

The EMA50 result is the one candidate for action, and its size and scope still need to be settled: on 5174 EMA50 lost $15,663, but Codex records that most of it predates November 11 and that the current version trades EMA50 on five-minute bars with different sizing. The 5175 EMA50 sample is 33 trades, too small to confirm or clear it.
