# Failed-breakout retry entries vs ordinary entries

Live paper logs from 2026-11-10 (the first full day with the failed-breakout memory in the engine), 21 days, 149 closed trades.

| group | trades | wins | win % | P&L | avg |
|---|---|---|---|---|---|
| all | 149 | 55 | 36.9 | -610 | -4 |
| retry | 110 | 43 | 39.1 | +4070 | +37 |
| fresh | 39 | 12 | 30.8 | -4680 | -120 |

## VWAP

| group | trades | wins | win % | P&L | avg |
|---|---|---|---|---|---|
| retry | 65 | 26 | 40.0 | -1620 | -25 |
| fresh | 11 | 3 | 27.3 | -1530 | -139 |

## RANGE

| group | trades | wins | win % | P&L | avg |
|---|---|---|---|---|---|
| retry | 45 | 17 | 37.8 | +5690 | +126 |
| fresh | 28 | 9 | 32.1 | -3150 | -112 |

## By side

| group | trades | wins | win % | P&L | avg |
|---|---|---|---|---|---|
| VWAP-CALL retry | 26 | 11 | 42.3 | -370 | -14 |
| VWAP-CALL fresh | 7 | 1 | 14.3 | -2310 | -330 |
| VWAP-PUT retry | 39 | 15 | 38.5 | -1250 | -32 |
| VWAP-PUT fresh | 4 | 2 | 50.0 | +780 | +195 |
| RANGE-CALL retry | 24 | 6 | 25.0 | -3990 | -166 |
| RANGE-CALL fresh | 9 | 4 | 44.4 | +300 | +33 |
| RANGE-PUT retry | 21 | 11 | 52.4 | +9680 | +461 |
| RANGE-PUT fresh | 19 | 5 | 26.3 | -3450 | -182 |

## Dispersion and per-day effect

| group | n | sum | mean | median | sd | best | sum without best |
|---|---|---|---|---|---|---|---|
| VWAP retry | 65 | -1620 | -25 | -110 | 802 | +3050 | -4670 |
| VWAP fresh | 11 | -1530 | -139 | -450 | 617 | +1280 | -2810 |
| RANGE retry | 45 | +5690 | +126 | -200 | 1122 | +4590 | +1100 |
| RANGE fresh | 28 | -3150 | -112 | -100 | 511 | +1180 | -4330 |

Retry trades lost money on 12 of 21 days and made money on 9.


Cross-check on VWAP entries (76): the close-cross test and the engine's own "1/2 consecutive closes" log line disagree on 30 (the log line is hidden whenever the bot is in cooldown). The reconstructed failure state disagrees with the close-cross test on 35; RANGE entries are classified with that reconstruction, so RANGE counts are the weaker of the two.

EMA50 bots are excluded: Ema50Cross5m has no failed-breakout memory, so none of its entries can be retries.
