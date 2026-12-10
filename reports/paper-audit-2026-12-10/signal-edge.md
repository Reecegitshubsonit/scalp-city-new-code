# Signal edge on the underlying, generated 2026-12-10T08:21:21

Each real entry is replayed on the recorded Webull 1-minute closes with V2's exit rule (1 ATR stop, 1.5 ATR trail armed at 0.5 ATR, 15:55 flatten), scored in ATR units (R). The control repeats it from every minute of 09:30-10:59 on the same day, ticker and side. No option pricing, no spread, no fees: this measures the entry timing alone.

| scope | signal n | signal mean R | signal t | control n | control mean R | edge (signal - control) | signal mean MFE | control mean MFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 873 | 0.2301 | 2.59 | 63849 | 0.2146 | 0.0155 | 1.953 | 2.041 |
| engine:ema5 | 253 | 0.4015 | 2.48 | 21626 | 0.339 | 0.0625 | 2.13 | 2.064 |
| engine:main | 620 | 0.1601 | 1.51 | 42223 | 0.1509 | 0.0092 | 1.88 | 2.029 |
| eraD | 317 | 0.1458 | 1.2 | 18599 | 0.4047 | -0.2589 | 1.914 | 2.126 |
| eraD_main | 147 | 0.1698 | 0.9 | 4441 | 0.7488 | -0.579 | 1.942 | 2.448 |

## By bot

| bot | signal n | signal mean R | signal t | control mean R | edge |
|---|---:|---:|---:|---:|---:|
| IWM-EMA50 | 145 | -0.0386 | -0.2 | -0.117 | 0.0784 |
| IWM-RANGE | 110 | 0.5263 | 1.79 | 0.6433 | -0.117 |
| IWM-VWAP | 96 | 0.167 | 0.65 | 0.233 | -0.066 |
| QQQ-EMA50 | 67 | -0.2475 | -0.94 | 0.0133 | -0.2608 |
| QQQ-RANGE | 95 | 0.9171 | 2.82 | 0.5811 | 0.336 |
| QQQ-VWAP | 96 | 0.3911 | 1.7 | 0.0858 | 0.3053 |
| SPY-EMA50 | 87 | -0.2952 | -1.5 | -0.1764 | -0.1188 |
| SPY-RANGE | 89 | 0.3747 | 1.25 | 0.6644 | -0.2897 |
| SPY-VWAP | 88 | 0.1908 | 0.6 | 0.188 | 0.0028 |
