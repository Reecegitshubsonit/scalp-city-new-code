# Give-back of peak open profit: worse than the live target on every setting

Run 2026-12-20, after `reports/wick-target-2026-12-20`. Script `backtest/giveback_sweep.py`. Raw output:
`trades.csv`, `daily.csv`, `summary.json`, `params.json`, per-variant event logs under `logs/<variant>/`.

Engine: `~/scalp-city-ema5`, port 8011, view 5175 — 1 ATR stop, 2 ATR fixed target, no trail. 33 recorded days,
real recorded bid/ask. Nothing in `scalpcity/` changed.

The rule, checked each 1-minute bar close on the option: track the highest premium since entry, and exit once the
position hands back G of its best unrealised gain. The 1 ATR underlying stop is kept as a floor in every variant;
the 2 ATR target is kept except in the `_notgt` variants, where give-back replaces it.

## Result

| variant | trades | net | per trade | t | paired diff | t paired |
|---|---:|---:|---:|---:|---:|---:|
| **baseline** (as live) | 337 | +10,593 | **+31.4** | +0.79 | — | — |
| give50_mid | 386 | +6,397 | +16.6 | +0.63 | -19.0 | -0.65 |
| give40_mid | 386 | +3,485 | +9.0 | +0.36 | -27.6 | -0.90 |
| give25_mid | 386 | +821 | +2.1 | +0.09 | -32.1 | -1.04 |
| give40_bid | 386 | +2,991 | +7.7 | +0.31 | -29.3 | -0.96 |
| give25_bid | 386 | +815 | +2.1 | +0.09 | -32.4 | -1.05 |
| give25_mid_notgt | 381 | -8,699 | -22.8 | -1.04 | -51.1 | -1.59 |
| give40_mid_notgt | 383 | -16,955 | -44.3 | -2.15 | -70.4 | -2.16 |

Every cell is worse than baseline. The ordering is monotonic in G: the looser the give-back, the better the
result, so the best give-back is no give-back. Replacing the target outright is worse still, and
`give40_mid_notgt` is the only cell in either of today's runs that is significantly negative.

## Why it fails

It does what it promises on the loss side and pays too much for it. In `give25_mid`:

| exit | baseline trades | baseline net | give25_mid trades | give25_mid net |
|---|---:|---:|---:|---:|
| TARGET | 140 | +106,633 | 49 | +35,425 |
| STOP | 197 | -96,040 | 97 | -48,687 |
| GIVEBACK | — | — | 240 | +14,083 |

Stops are halved and stop damage drops by $47,353 — the rule really does cut losers early. But it also
intercepts 91 of the 140 target exits. A target exit was worth **+762 per trade**; a give-back exit is worth
**+59**. Cashing a winner after it hands back a quarter of its best tick turns the trades that pay for everything
into near-scratches. Median hold falls from 8 minutes to 4.

## The single-trade result did not generalise

This rule was ranked best of 17 exits on one trade in `reports/qqq-vwap-1007-exits-2026-12-16` (+955 on
QQQ-VWAP 10:07 on 2026-12-16). That file's own caveat said it: "Picking the best row here is curve fitting; it
only says which rules are worth a 250-day run." The 33-day run says this one was not. On the full sample it is
the worst family tested today.

## Verdict

Drop give-back-of-peak. It is not a tuning problem — the monotonic ordering says the rule's direction is wrong,
not its parameter.
