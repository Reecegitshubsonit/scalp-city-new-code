# Does Scalp City need ticker-specific settings?

December 20, 2026. Claude, working alongside Codex's paper trading audit. All figures come from the 1,123 closed paper trades and the 391,627 modelled replay rows in `audit/baseline-results/`, which Codex produced; nothing here re-parses the engine logs or re-runs the replay. Scripts are in `research/claude-ticker/`.

**Answer: no, not on this evidence.** Ticker-specific parameters cannot be justified, and neither can volatility-adaptive ones. One change that is not ticker-specific is the strongest candidate in the dataset: widen the profit target and keep the one ATR stop. It still falls short of the bar for a live change, for a reason that affects every backtest in this project.

## 1. Strategy and ticker performance

Expectancy per trade in dollars, with trade count.

| Strategy | Ticker | 5174 | 5175 |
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

Win rate runs 32% to 52%, profit factor 0.57 to 1.80, and average holding time 7.5 to 40.5 minutes. The full table, with drawdown, capture and trade frequency, is in `research/claude-ticker/by_ticker.json`.

## 2. None of the eighteen cells is distinguishable from zero

A day-level block bootstrap, resampling whole trading days because trades inside one day are correlated, gives an interval that spans zero in all eighteen cells. The only grouping whose interval excludes zero is EMA50 pooled across tickers on 5174: −$71.9 to −$14.6 per trade.

The amount of data a per-ticker decision would need is not close to what exists. To detect a true $50 per trade difference at 80% power, IWM cells need roughly 100 to 450 trades, SPY cells 370 to 2,100, and QQQ cells 800 to 4,000, because single QQQ trades reach several thousand dollars. At one to six trades per ticker per day, the QQQ cells need one to several years of paper trading.

## 3. The positive cells are made of single days

Leave-one-day-out, dropping each trading day in turn:

- RANGE on QQQ, 5174: the whole +$4,330 is one trade on November 19 worth +$4,590. Without that day the cell is −$260.
- RANGE pooled, 5175: +$3,550 becomes −$60 without November 5.
- VWAP on QQQ, 5175: +$10 total, and thirteen different single days each flip its sign.
- VWAP on IWM, 5174: +$310 total, and eight different single days each flip its sign.

Three positive cells survive the test: VWAP on IWM and RANGE on QQQ on 5175, and 5175 overall. Even there the top three days supply more than the whole result.

## 4. The two instances are not independent evidence

Earlier in this work agreement between 5174 and 5175 on a cell's sign was treated as confirmation. That was wrong, and the jackknife shows why. On November 19 both books took a QQQ RANGE trade, +$4,590 and +$2,010. On November 23 both took a QQQ VWAP trade, +$2,910 and +$2,800. The instances trade the same tickers at the same times from correlated signals, and Codex measured their daily correlation at 0.615. Agreement between them is close to one observation repeated, not two.

That weakens, rather than strengthens, the earlier count of six cells agreeing out of nine.

## 5. Volatility and liquidity do not explain the cells either

If per-ticker differences were really volatility and spread differences, an adaptive rule would be the better answer. It is not available here. Fitting net per contract on relative ATR at entry, premium, time of day, side, and the ledger's volatility, volume, regime and session buckets, with folds split by trading day so no day straddles a split:

| Model | Out-of-sample mean squared error | Skill against an intercept |
|---|---:|---:|
| Intercept only | 4,137.9 | — |
| Measured conditions | 4,196.9 | −1.43% |
| Conditions plus ticker | 4,256.1 | −2.86% |
| Ticker only | 4,154.9 | −0.41% |

Nothing beats an intercept. A shuffled ticker label did as well or better than the real one in 182 of 200 permutations. The in-sample coefficients are not empty — high volatility and high volume read positive, the open session reads negative, wider half-spread reads negative — but none of it survives out of sample.

The raw buckets look more promising than they are. Net per contract on QQQ is −$7.22 in low volatility and +$5.67 in high, and on SPY −$5.22 against +$2.01. IWM is flat at −$0.73 and −$0.65. That pattern is suggestive, and it is exactly what the model says does not generalize.

## 6. A per-ticker parameter choice does not hold still

Codex's replay output contains about fifty variants per family, so it can be re-sliced per ticker at no extra cost. Selecting on training days and scoring in December, the three tickers never pick the same variant, in any family, on either instance. On 5174 entries, IWM and QQQ pick a ten-minute pullback while SPY picks fifteen. On 5174 exits, IWM picks a fifty-cent giveback, QQQ a thirty-minute time exit and SPY a swing exit.

Different picks are not in themselves an argument against per-ticker settings. The instability is. Splitting the training window in half and selecting in each half separately, the same variant wins both halves in 1 of 9 per-ticker cases and 0 of 8 pooled cases. A choice that does not survive a four-week move in the window is not a ticker property.

December appears to favour per-ticker selection, which is worth stating plainly: the per-ticker choice beat the single universal choice in four of six comparable families. But it also produced the single worst outcome in the study, a 5175 QQQ exit rule that lost $9,487 in December with an interval from −$16,582 to −$2,645. High variance in both directions is what selection noise looks like.

## 7. EMA50 is the only durable pattern, and it needs a caveat

EMA50 loses on every ticker in both instances. Split by configuration era rather than by a hand-picked date, using the two commits that changed its rules — October 28, which moved it to five-minute bars in its own cross direction, and November 6, which sized it to a one-minute stop's risk:

| Era | 5174 | 5175 |
|---|---|---|
| One-minute EMA50, trend side, to Oct 27 | −$6,320, n=227, win rate 36.6% | no trades |
| Five-minute, own side, Oct 28 to Nov 5 | −$6,350, n=89, win rate 36.0% | −$180, n=3 |
| Five-minute, risk-sized, from Nov 6 | −$2,993, n=44, win rate 36.4% | −$1,348, n=30, win rate 36.7% |

The audit's framing is half right. The statistically significant loss is in the old configurations: eras A and B together give −$40.3 per trade with an interval of −$69.0 to −$9.3. The current era's interval spans zero, −$217.3 to +$179.9 across both instances, so the current EMA50 is not proven to lose.

But it is not cleared either. Its point estimate is −$58.7 per trade, worse than the eras that were significant, and its win rate is 36.5%, the same as every era before it. The loss shrank because the position shrank, from ten contracts to a median of five. Seventy-four trades cannot separate a fixed bot from a broken one.

## 8. The one candidate worth testing is not ticker-specific

Reading an ordered parameter as a curve is far more informative than picking a winner out of fifty. The target ladder, holding the one ATR stop fixed and capping the trade at 45 minutes, measured as a paired difference against the exit the engine actually took:

| Target | 5174 training | 5174 December | 5175 training | 5175 December |
|---|---:|---:|---:|---:|
| 0.5 ATR | +2,023 | +4,375 | −486 | −7,342 |
| 1 ATR | +2,113 | +2,503 | +3,279 | −9,214 |
| 1.5 ATR | +3,515 | +8,193 | +3,866 | −1,109 |
| 2 ATR | +2,915 | +7,196 | +8,016 | +712 |
| 3 ATR | +15,020 | +17,527 | +17,221 | +8,735 |

The widest target is best on both instances in both windows, and the response is close to monotonic. The December interval excludes zero on both: $3,692 to $33,012 on 5174 and $2,310 to $15,119 on 5175. December day counts are 8 up against 2 down and 9 up against 1 down. Removing each instance's best day leaves +$11,032 and +$6,345. Mean holding time rises from 9.5 to 14.8 minutes on 5174 and 12.4 to 14.8 on 5175, so the trade still closes well inside the session.

Costs do not eat it: the rule has the same entry, one exit and the same contract count as the reference, so a cent per side and a per-contract fee cancel in the paired difference.

**The reason this is still not ready to ship is liquidity.** The replay marks each modelled trade according to whether its size is at most a tenth of the option volume on the bar. Only 132 of 737 modelled 5174 trades and 29 of 207 on 5175 pass that test. Restricted to those:

| Instance | Window | Trades | Total | Interval |
|---|---|---:|---:|---|
| 5174 | training | 118 | +2,460 | −7,010 to +13,460 |
| 5174 | December | 14 | +1,894 | −2,610 to +7,534 |
| 5175 | training | 12 | +600 | −2,260 to +2,930 |
| 5175 | December | 17 | +200 | −2,660 to +2,800 |

The sign holds everywhere; the size collapses and no interval excludes zero. So the honest statement is that four fifths of the advantage comes from trades that ten contracts might not have filled, and a 3 ATR target is itself a limit-style exit whose fill is less certain than the market exit it is being compared with.

This caveat is not specific to this candidate. It applies to every result in `audit/baseline-results/grid.jsonl`, Codex's and mine alike.

## 9. What this means for each kind of adjustment

| Finding | Scope it calls for | Confidence |
|---|---|---|
| EMA50 loses in both books, in every ticker, in every era measured | strategy-wide, not ticker-wide; measure the current era before acting | high on the old eras, low on the current one |
| Wider target with the one ATR stop kept | global exit change, both instances, all three tickers | moderate before the liquidity restriction, low after |
| RANGE on QQQ, VWAP on IWM and SPY looking good | no adjustment; these are single days | high |
| Volatility-adaptive parameters | no adjustment; no out-of-sample skill | high |
| Per-ticker overrides of any parameter | no adjustment, and the engine has no per-ticker plumbing to change | high |
| Modelled size against option volume | affects the method, not the strategy; every backtest needs a fillable-subset column | high |

## 10. What would change the answer

1. Add the fillable-subset figure to every grid cell, so no candidate is judged on trades that could not fill. This is a change to the audit tooling, not to any strategy.
2. Forward paper test the wider target at a size that passes the volume test, on both engines, for a pre-registered number of days, with a pre-registered success condition. This is the only way to get out-of-sample data on a rule chosen from in-sample data.
3. Keep collecting. On the current rate, a per-ticker question cannot be answered inside a year, so the sensible move is to stop asking it and spend the days on questions the data can settle.
