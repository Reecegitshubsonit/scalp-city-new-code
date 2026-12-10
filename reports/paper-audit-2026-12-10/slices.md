# Paper trades by rule era and engine, generated 2026-12-10T08:20:20

Eras come from the dates rules went live in `~/scalp-city` git history. `main` = port 8010 (V2: 1 ATR stop, 1.5 ATR trail, no target). `ema5` = port 8011 (pre-V2: 1 ATR stop, 2 ATR fixed target).

## Follow-through (underlying never moved 0.25 ATR in favour)

- all: 341 of 1023 trades (33.3%), net -103316
- era D main: 49 of 148 trades (33.1%), net -22853
- era D ema5: 56 of 170 trades (32.9%), net -26953

### By rule era (both engines pooled)

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| A 10-09..10-27 pre-5m-EMA50 | 392 | -8530 | -21.8 | -1.33 | 37.8 | 41.9 | 305 | -220 | -940 |
| B 10-28..11-05 5m EMA50 | 239 | -1780 | -7.4 | -0.22 | 38.9 | 39.8 | 488 | -323 | -1900 |
| C 11-06..11-10 trend filter, 11:00 cutoff, loss cap | 74 | -12504 | -169.0 | -2.29 | 32.4 | 48.2 | 557 | -517 | -1950 |
| D 11-11..now V2 trail (main only) | 318 | -3763 | -11.8 | -0.25 | 36.8 | 37.7 | 816 | -494 | -1690 |

### Era D by engine (main = V2 trail, ema5 = V1 2-ATR target)

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| ema5 | 170 | -2636 | -15.5 | -0.24 | 38.2 | 39.4 | 840 | -545 | -1690 |
| main | 148 | -1127 | -7.6 | -0.11 | 35.1 | 35.8 | 786 | -437 | -1360 |

### Era D main (V2) by bot

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| IWM-EMA50 | 11 | -716 | -65.1 | -0.99 | 18.2 | 31.2 | 345 | -156 | -250 |
| IWM-RANGE | 20 | -1290 | -64.5 | -0.87 | 25.0 | 37.5 | 322 | -193 | -460 |
| IWM-VWAP | 20 | 120 | 6.0 | 0.09 | 50.0 | 48.9 | 278 | -266 | -450 |
| QQQ-EMA50 | 6 | -1570 | -261.7 | -1.59 | 33.3 | 76.2 | 145 | -465 | -770 |
| QQQ-RANGE | 31 | 4630 | 149.4 | 0.63 | 38.7 | 31.0 | 1337 | -601 | -1250 |
| QQQ-VWAP | 30 | 1360 | 45.3 | 0.22 | 36.7 | 34.3 | 1241 | -647 | -1210 |
| SPY-EMA50 | 3 | 409 | 136.3 | 0.49 | 66.7 | 45.0 | 346 | -284 | -284 |
| SPY-RANGE | 13 | -130 | -10.0 | -0.04 | 38.5 | 39.2 | 780 | -504 | -1360 |
| SPY-VWAP | 14 | -3940 | -281.4 | -2.16 | 21.4 | 53.7 | 403 | -468 | -1080 |

### Era D main (V2) by direction

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| CALL | 71 | -6348 | -89.4 | -0.99 | 32.4 | 39.8 | 730 | -482 | -1250 |
| PUT | 77 | 5221 | 67.8 | 0.63 | 37.7 | 32.1 | 830 | -393 | -1360 |

### Era D main (V2) by exit reason

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| STOP | 64 | -31423 | -491.0 | -11.22 | 1.6 | 59.0 | 350 | -504 | -1360 |
| TARGET | 4 | 2340 | 585.0 | 2.31 | 100.0 | -0.0 | 585 | 0 | 150 |
| TRAIL_STOP | 80 | 27956 | 349.4 | 3.23 | 58.8 | 27.6 | 812 | -310 | -1210 |

### Era D main (V2) by entry hour

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| 09 | 59 | -9690 | -164.2 | -1.58 | 32.2 | 44.7 | 728 | -588 | -1360 |
| 10 | 89 | 8563 | 96.2 | 1.02 | 37.1 | 28.7 | 819 | -330 | -1210 |

### Era D ema5 (V1) by exit reason

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| STOP | 108 | -56676 | -524.8 | -13.36 | 3.7 | 80.6 | 132 | -550 | -1690 |
| TARGET | 62 | 54040 | 871.6 | 11.33 | 98.4 | 2.2 | 886 | -20 | -20 |

### Shared days only (28 days both engines traded)

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| ema5 | 253 | -5140 | -20.3 | -0.41 | 39.1 | 40.7 | 767 | -526 | -1950 |
| main | 307 | -5997 | -19.5 | -0.47 | 36.5 | 38.3 | 646 | -402 | -1900 |

### Shared days in era D (19 days): V2 trail vs V1 target

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| ema5 | 170 | -2636 | -15.5 | -0.24 | 38.2 | 39.4 | 840 | -545 | -1690 |
| main | 148 | -1127 | -7.6 | -0.11 | 35.1 | 35.8 | 786 | -437 | -1360 |

### era D main: entry ATR % of price

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| <0.05 | 1 | -200 | -200.0 |  | 0.0 | 100.0 | 0 | -200 | -200 |
| <0.08 | 17 | 419 | 24.6 | 0.16 | 47.1 | 43.9 | 440 | -345 | -830 |
| <0.11 | 33 | -2486 | -75.3 | -1.14 | 30.3 | 42.1 | 370 | -269 | -670 |
| >=0.11 | 97 | 1140 | 11.8 | 0.11 | 35.1 | 34.3 | 989 | -516 | -1360 |

### era D main: entry spread % of mid

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| <1 | 108 | -6306 | -58.4 | -0.75 | 34.3 | 39.0 | 758 | -484 | -1360 |
| <1.5 | 23 | -426 | -18.5 | -0.08 | 21.7 | 23.1 | 1078 | -323 | -1060 |
| <2.5 | 14 | 4105 | 293.2 | 1.29 | 57.1 | 26.2 | 699 | -248 | -420 |
| >=2.5 | 3 | 1500 | 500.0 | 0.95 | 66.7 | 26.5 | 915 | -330 | -330 |

### era D main: strike distance % (+ = OTM)

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| <0.0 | 82 | 1777 | 21.7 | 0.2 | 37.8 | 36.2 | 858 | -487 | -1360 |
| <0.3 | 66 | -2904 | -44.0 | -0.51 | 31.8 | 36.0 | 679 | -381 | -1250 |

### era D main: trade number in day

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 19 | -2130 | -112.1 | -0.49 | 36.8 | 44.3 | 833 | -663 | -1360 |
| 2 | 19 | -5870 | -308.9 | -2.43 | 26.3 | 60.6 | 356 | -546 | -1210 |
| 3 | 19 | -3730 | -196.3 | -1.32 | 21.1 | 36.6 | 800 | -462 | -1110 |
| 4+ | 91 | 10603 | 116.5 | 1.23 | 39.6 | 29.8 | 835 | -354 | -1250 |

### era D main: day of week

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| Fri | 24 | 3465 | 144.4 | 0.78 | 37.5 | 27.1 | 1013 | -377 | -1060 |
| Mon | 19 | -2250 | -118.4 | -0.53 | 31.6 | 39.3 | 927 | -601 | -1210 |
| Thu | 33 | 2334 | 70.7 | 0.38 | 39.4 | 34.1 | 874 | -452 | -1010 |
| Tue | 39 | 2682 | 68.8 | 0.52 | 38.5 | 32.3 | 759 | -363 | -1250 |
| Wed | 33 | -7358 | -223.0 | -2.53 | 27.3 | 54.1 | 381 | -450 | -1360 |

### era D main: DTE

| key | n | net | per_trade | t | win_pct | breakeven_win_pct | avg_win | avg_loss | worst |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 117 | -3012 | -25.7 | -0.32 | 35.0 | 37.2 | 761 | -450 | -1360 |
| 2 | 7 | -1580 | -225.7 | -1.26 | 28.6 | 61.1 | 270 | -424 | -1110 |
| 3 | 24 | 3465 | 144.4 | 0.78 | 37.5 | 27.1 | 1013 | -377 | -1060 |
