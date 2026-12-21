# EMA 50 on QQQ — is it a change worth validating?

Date: 2026-12-20. Author: Claude. Data: `reports/ticker-compare-12mo-2026-12-15/trades.csv`
(248 trading days, 2025-11-17 to 2026-11-13, option-priced from Alpaca 1-minute trade bars,
current V2 settings) and `audit/baseline-results/trades.jsonl` (Codex's normalised paper ledger,
5174 47 trading days from 2026-10-09, 5175 34 trading days from 2026-10-29).
Script: `research/claude-ticker/ema50_qqq.py`, output `research/claude-ticker/ema50_qqq.txt`.
No engine, configuration or running service was touched.

## 1. Short answer

No. EMA 50 on QQQ is not a validated change. It is the only EMA 50 cell that is positive on the
12-month replay, but the interval spans zero, 98% of the net comes from three days, the first half
of the year loses money, and the live paper book on the same strategy and ticker loses money over
every window tested, including the most recent 30 trading days.

The honest statement is: **EMA 50 on QQQ is the only EMA 50 cell that is not convicted.** That is not
the same as being a profitable configuration, and it is not grounds for turning off EMA 50 on SPY
and IWM while keeping QQQ.

## 2. The 12-month replay

| Cell | n | days | net | per trade | 95% day-block CI | win rate | profit factor |
|---|---:|---:|---:|---:|---|---:|---:|
| EMA50 / QQQ | 111 | 76 | +$6,005 | +$54.1 | −34.0 to +151.3 | 45.0% | 1.36 |
| EMA50 / IWM | 141 | 88 | −$44 | −$0.3 | −29.4 to +33.9 | 39.7% | 1.00 |
| EMA50 / SPY | 141 | 84 | −$7,358 | −$52.2 | **−95.5 to −4.0** | 34.0% | 0.59 |

QQQ's interval includes zero. SPY's does not. IWM is flat.

Concentration: the whole QQQ result is three days. Net is +$6,005; the top three days are 98% of it.
Removing only the best day (2026-07-27, +$2,750) leaves +$3,255 on 75 days, and 35 of 76 days are
winners — under half.

By calendar quarter the sign is unstable: 2025Q4 −$155.9 per trade, 2026Q1 +$3.6, 2026Q2 +$108.8,
2026Q3 +$144.1, 2026Q4 +$59.7. Split chronologically in half: first half −$22.4 per trade
(CI −125.7 to +102.6), second half +$129.2 (CI +3.1 to +276.5). A result that lives in the second
half of the sample is the standard shape of a regime, not of an edge. 2026Q2 and Q3 were the quarters
QQQ trended; the loss quarters were the choppy ones.

Exit mix: 81 trail stops carry +$18,736 (+$231 each) and 30 hard stops carry −$12,731 (−$424 each).
The cell lives entirely on the trail. That is useful on its own, and it is the same mechanism the
3 ATR target candidate would remove, so the two proposals are in tension.

## 3. The paper book disagrees

| Cell | n | days | net | per trade | 95% day-block CI |
|---|---:|---:|---:|---:|---|
| 5174 EMA50/QQQ, all days | 94 | 27 | −$4,250 | −$45.2 | −159.4 to +58.0 |
| 5174 EMA50/QQQ, last 30 trading days | 14 | 12 | −$2,030 | −$145.0 | −484.2 to +199.9 |
| 5175 EMA50/QQQ, all days | 13 | 11 | −$673 | −$51.8 | −583.7 to +550.3 |
| 5175 EMA50/QQQ, last 30 trading days | 12 | 10 | −$93 | −$7.8 | −601.8 to +599.3 |

Every window is negative at the point estimate and every interval spans zero. The paper sample is
too small to convict EMA 50 on QQQ by itself, which is why the 12-month replay was worth running —
but it certainly does not confirm it. Sign agreement here is the opposite of the replay's.

Note the 30-day windows are not 30 days of EMA 50 trading. 5174 took 14 QQQ EMA 50 trades on 12 of
those days; 5175 took 12 on 10 days. Power is far below what is needed: detecting a +$54 per-trade
effect against the observed per-trade standard deviation needs roughly 600 trades, not 14.

## 4. Why the two books differ, and what that costs the replay

A direct comparison on identical calendar days is possible for 2026-10-09 to 2026-11-13.

Across all 25 overlapping days the replay took 8 EMA 50 QQQ trades for +$785 and the 5174 book took
85 for −$3,520. That gap is **not** a replay bug: paper days before 2026-11-06 ran the older EMA 50
(one-minute, fixed 10 lots), which fires roughly ten times as often. The replay's quantities run 4
to 8 contracts, which is the risk-sized era-C configuration.

Restricting to the six era-C overlap days, where both sides run the same logic:

| Source | n | net |
|---|---:|---:|
| Replay | 4 | −$18 |
| Paper 5174 | 3 | −$1,510 |
| Paper 5175 | 4 | −$2,124 |

Same config, same days, same ticker — different trade counts and an order-of-magnitude difference in
P&L. Six days is far too few to draw a conclusion, but it is a reason not to treat the replay's
+$54.1 as a measurement of what the live bot would have earned. The replay prices every fill from the
last 1-minute Alpaca option trade bar up to five minutes old, plus a fixed half-spread and one cent of
slippage; the live book pays real quotes at the moment of the order. Until that gap is measured on a
longer matched window, the replay is evidence about the strategy logic, not about realised P&L.

This is the open question I would put ahead of any EMA 50 decision: run a replay restricted to the
era-C paper window and compare it trade-by-trade against the live ledger. It costs no new Alpaca
option-bar requests beyond that window and it tells us how much of every replay result to believe.

## 5. What would make this a change worth validating

The EMA 50 question is really three questions, and only the first is answerable today.

1. *Is EMA 50 losing money overall?* Yes, with confidence, on the paper book: eras A+B lose
   −$40.3 per trade (CI −69.0 to −9.3) and the 12-month replay puts the strategy at −$0.4 per trade
   across all tickers. Neither sample clears it.
2. *Is QQQ the exception?* Unproven. The replay says maybe, the paper book says no, and the replay's
   own evidence is three days inside one trending stretch.
3. *Should the configuration differ by ticker?* Still no. Everything in
   `reports/ticker-specific-2026-12-20/report.md` applies here. One cell failing to be convicted while
   its siblings are convicted is exactly the pattern multiple testing produces across nine cells.

A test that would actually settle question 2, in priority order:

- **Fidelity first.** Match the replay against the era-C live ledger as described in section 4.
  Without it, every replay number here has an unknown bias.
- **Out of sample.** `backtest/data/{QQQ,SPY,IWM}_1m_2024-11-15_2025-11-14.json` is a second full year
  of 1-minute bars that has never been replayed. If EMA 50 on QQQ is real, it should be positive
  there too, with the same trail-driven exit mix. Roughly 2,400 fresh Alpaca option-bar requests and
  about 20 minutes per run. This is the one clean out-of-sample window left and I would spend it on
  this question rather than on the ticker question.
- **Forward paper.** Pre-register EMA 50 on QQQ as watch-only for a fixed number of trades — 600 for
  80% power at the observed dispersion, which the current rate reaches in roughly a year, so a
  smaller pre-registered target with an honest power statement is the realistic version.

Until at least the first two come back, the recommendation is to change nothing. Not because EMA 50
on QQQ is bad, but because the only thing we know is that we cannot tell.

## 6. Scope of each finding

| Finding | Evidence | Scope required |
|---|---|---|
| EMA 50 loses money overall | paper eras A+B CI −69.0 to −9.3; replay −$0.4/trade all tickers | strategy — but see fidelity |
| EMA 50 / SPY is negative | replay CI −95.5 to −4.0; paper 5174 CI −145.7 to −2.5 | strategy-and-ticker, the only significant cell |
| EMA 50 / QQQ is positive | replay +$54.1, CI spans zero, 98% from three days, paper negative | no adjustment — unproven |
| EMA 50 / QQQ lives on the trail | 81 trail exits +$231 each vs 30 stops −$424 each | note; conflicts with the 3 ATR target candidate |
| Replay and live disagree on matched days | era-C overlap, 6 days, −$18 vs −$1,510 / −$2,124 | global — measure before trusting any replay figure |
