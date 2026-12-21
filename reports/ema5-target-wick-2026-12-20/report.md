# Two 2026-12-09 trades on the 5175 engine: the $210 IWM win and the QQQ wick through target

Date: 2026-12-20. Engine: `~/scalp-city-ema5`, port 8011, view 5175 (1 ATR stop, 2 ATR FIXED target, NO trail,
`--daily-loss 1000000`). Source: `logs-ema5/*-live.jsonl` and `data/webull-ema5/*/stock-*.json`.
Script: `run.py`. 302 closed trades over 34 days; 207 of them have recorded 1-minute bars for the holding period.

NOTE: an earlier pass in this session traced these trades in `~/scalp-city` (V2, port 8010, trail exit) by
mistake. Everything below is the 5175 engine.

## 1. IWM-RANGE 09:46 made $210 because "2 ATR" is not a dollar amount

```
09:46  BUY_OPEN 10 IWM261210C00272000  bid/ask 2.35/2.36   stop_und 271.9965  target_und 272.7569
09:46  ENTRY_FILL  bought 10 @ 2.36
09:56  EXIT_TARGET closing CALL: target
09:56  EXIT_FILL   sold 10 @ 2.57        trade P&L +210.00
```

The trade hit its target and exited correctly in 10 minutes. The size of the win is the point.

- Entry 272.25, target 272.7569 -> target distance 0.5069 underlying points = 2 ATR, so ATR was 0.2535.
- 0.5069 points is 0.19% of a $272 underlying.
- The option moved 2.36 -> 2.57 = 0.21, i.e. a realized capture of 0.21 / 0.5069 = **0.41 per underlying point**,
  fill-to-fill, after crossing the spread twice and 10 minutes of 1-DTE theta. Theoretical ATM delta is ~0.5.
- 0.21 x 10 contracts x 100 = $210.

**"2 ATR" means a very different number of dollars per ticker.** Median 2-ATR target distance over all 302 trades:

| Ticker | Trades | Median 2-ATR target distance | As % of price |
|---|---:|---:|---:|
| QQQ | 99 | 2.276 | 0.344% |
| SPY | 96 | 1.599 | 0.218% |
| IWM | 107 | 0.619 | 0.227% |

QQQ's target sits 3.7x further away than IWM's in points. The dollar outcomes follow exactly:

| Ticker | Exit | n | avg $ | median $ | total $ |
|---|---|---:|---:|---:|---:|
| IWM | EXIT_TARGET | 51 | +351 | +350 | +17,890 |
| IWM | EXIT_STOP | 56 | -239 | -220 | -13,390 |
| SPY | EXIT_TARGET | 36 | +866 | +798 | +31,163 |
| SPY | EXIT_STOP | 60 | -511 | -475 | -30,678 |
| QQQ | EXIT_TARGET | 39 | +1,240 | +1,130 | +48,359 |
| QQQ | EXIT_STOP | 60 | -732 | -750 | -43,912 |

This is not an IWM defect. Median win/loss ratio is 1.59 on IWM, 1.68 on SPY, 1.51 on QQQ — IWM scales down on
both sides together, it is simply a smaller bet. $210 is a below-median IWM target win because that morning's
ATR (0.2535) was below the IWM median (0.3095). Nothing is broken; the trade did what the config specifies.

The open question this raises is position sizing, not exits: all three tickers trade 10 contracts regardless of
how many dollars 1 ATR is worth, so IWM takes about a third of the risk and a third of the reward of QQQ per trade.

## 2. QQQ-RANGE 10:44: the wick cleared the target twice, and fixing that LOSES money

```
10:44  BUY_OPEN 10 QQQ261210C00653000  stop_und 652.8377  target_und 654.5847
10:44  ENTRY_FILL  bought 10 @ 6.68
11:22  EXIT_STOP   closing CALL: stop
11:22  EXIT_FILL   sold 10 @ 6.27        trade P&L -410.00
```

Bars between entry and exit:

| time | high | close | high > target 654.5847 |
|---|---:|---:|---|
| 10:49 | 654.53 | 654.21 | no, by 0.05 |
| 10:50 | **654.82** | 654.41 | **yes, by 0.24** |
| 10:51 | **654.72** | 654.13 | **yes, by 0.14** |
| 10:53 | 654.51 | 654.32 | no, by 0.07 |

The highest close was 654.41, short of the target by 0.17. Open P&L peaked at **+605 at 10:51** (mid 7.285) and the
trade closed for **-410**, a $1,015 give-back.

The target is close-based: `scalpcity/bot.py:185`, `elif sgn * (bar.close - p.target_und) >= 0: why = "TARGET"`,
with the comment at line 181, "Stops remain close-based. Wicks only affect entry memory in the trigger."

### Why switching the target to intrabar is a losing change

Counted over the 207 trades that have recorded bars for their holding period:

| | n | Actual P&L today |
|---|---:|---:|
| EXIT_STOP trades where the target was wicked first | 12 of 115 (10%) | **-5,424** |
| EXIT_TARGET trades where the stop was wicked first | 14 of 92 (15%) | **+11,360** |

Moving only the target to intrabar rescues 12 losers worth -$5,424. But the stop has to move intrabar too, or the
test is not a test — and that converts 14 trades currently worth **+$11,360** into stop-outs. The unfavourable side
is both more frequent (15% vs 10%) and more than twice as large in dollars.

**Changing only the favourable side to intrabar is the textbook intrabar backtest bias.** It would print a gain and
deliver a loss. On this sample, going intrabar on both sides is clearly negative before any replacement P&L is even
counted.

### Caveats on that count

- 207 of 302 trades have bar data (68%); the other 95 are days the recorder did not cover.
- Touch order is resolved at 1-minute granularity only. A bar whose high clears the target and whose low clears the
  stop within the same minute cannot be ordered from this data. One EXIT_TARGET trade is in that state (15 stop-wicks,
  14 ordered as stop-first).
- P&L figures are what the trades actually earned, not a simulation of the alternative exits. Sizing the change needs
  the option-priced replay over `data/webull-ema5/`, pre-registered.

## What to decide

1. **Sizing, not exits**, is the live issue behind the $210: 10 contracts on every ticker means the dollar risk and
   reward per trade differ about 3x between IWM and QQQ. Normalising contracts by ATR would equalise them.
2. **Do not make the target intrabar on its own.** If intrabar exits are worth testing, both sides move together and
   it goes through the option-priced replay first. On the log evidence that test is expected to come back negative.
