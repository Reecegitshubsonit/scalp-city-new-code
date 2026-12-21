# The paper window priced from Alpaca: the stop/target edge does not survive a change of price source

Run 2026-12-21. The paper days were replayed again over exactly the same 35 days, with the same new-code engine,
but priced from Alpaca 1-minute option bars instead of the recorded Webull bid/ask. This separates the calendar
from the data source for the first time: until now the paper window had only ever been priced from Webull, and
the 12-month window only from Alpaca.

No bars had to be fetched. `backtest/data/{SPY,QQQ,IWM}_1m_2026-11-10_2026-12-19.json` already existed in
`~/scalp-city`, and the option cache already held 4-20 contracts a day for every day in the window; the run
fetched 10 contracts it did not have.

## Method

- Window: 2026-10-29 .. 2026-12-18, 35 trading days — the same days as the Webull paper replay.
- Underlying: the two existing Alpaca files merged on timestamp (2025-11-17..2026-11-14 and
  2026-11-10..2026-12-19), cut at 2026-10-20 so the indicators warm up.
- Option prices: Alpaca 1-minute trade bars, buy at modeled ask + $0.01, sell at modeled bid − $0.01,
  half-spreads from config. Caps disabled, as in every other cell.
- Cells: the live 1.0/2.0, plus the three the Webull paper grid liked best.

## Same days, same engine, different price source

| Pricing | Trades | Net $ | $/trade | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|
| Live engine (what actually happened) | 302 | +9,432 | +31 | — | — |
| Webull replay, live settings | 337 | +10,593 | +31 | 42.1% | — |
| **Alpaca replay, live settings** | **383** | **+24,409** | **+64** | **43.9%** | **1.215** |

Alpaca pricing is *more* generous on this window, by +$33 a trade, which matches yesterday's per-trade
measurement (+$37 a trade on the 12 overlap days). It also takes 46 more trades, because the Webull replay
refuses an entry when the recorder saved no quote for that contract near that minute.

## The cells, priced from Alpaca, on the same 35 days

| Cell | Trades | Net $ | $/trade | t | Win rate | Profit factor | 1st half | 2nd half |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| live 1.0 / 2.0 | 383 | +24,409 | +64 | +1.58 | 43.9% | 1.215 | +0 | +123 |
| 0.7 / 1.75 | 414 | +24,684 | +60 | +1.82 | 41.1% | 1.247 | +4 | +110 |
| 0.7 / 1.8 | 413 | +23,845 | +58 | +1.74 | 40.4% | 1.237 | +8 | +104 |
| 0.6 / 1.5 | 429 | +26,164 | +61 | +2.14 | 42.9% | 1.289 | −12 | +130 |

Paired against the live settings on the same signal (day + bot + entry minute):

| Cell | Paired trades | Mean diff $/trade | Net diff $ | t |
|---|---:|---:|---:|---:|
| 0.7 / 1.75 | 380 | **−6.4** | −2,431 | −0.29 |
| 0.7 / 1.8 | 380 | **−6.7** | −2,556 | −0.30 |
| 0.6 / 1.5 | 379 | +0.7 | +269 | +0.03 |

Under Webull pricing the same three cells were +39, +28 and +36 a trade against the live settings. Under Alpaca
pricing, on the identical days and the identical engine, they are −6, −7 and +1. **The edge changes sign with
the price source.** It is not an exit-rule effect; it is a pricing-and-selection effect.

## What this settles

1. **The calendar explains the level.** Every cell is strongly positive on these 35 days under either price
   source (+24k to +26k), and every cell is strongly negative over the 248 days before them (−88k to −132k).
   The window, not the data source, decides the sign of the result.
2. **The price source explains the ranking.** The tighter stop and nearer target look like a $30-40 per trade
   improvement on Webull quotes and like nothing at all on Alpaca bars. A setting whose advantage disappears
   when you change how the same trades are priced has no demonstrated advantage.
3. **Do not put 0.7/1.75 or 0.7/1.8 live.** Across the three tests now run — Webull paper days, Alpaca paper
   days, Alpaca 12 months — the only one that favours them is the one whose pricing model is also the one that
   drops 30% of signals for missing quotes.

The live 1.0/2.0 setting is not vindicated either. It is negative over 12 months (−109,307, t −3.75) and
positive over the last 35 days under both pricings. The difference between the settings is noise; the
difference between the periods is the whole result.

## What would actually answer the question

Forward paper days are the only clean test left for the recent regime: the 35 days are already used up by the
search that produced these cells, so they cannot also judge them. Thirty more unseen days at the live settings,
compared against the same 30 days replayed at 0.7/1.75, would settle it without any of the above confounds.

## Files

- `paper_alpaca_base/`, `paper_alpaca_s0.7_t1.75/`, `paper_alpaca_s0.7_t1.8/`, `paper_alpaca_s0.6_t1.5/` —
  summary, params, trades and daily P&L for each cell.
- `day_by_day.txt` — per-day live, Webull replay and Alpaca replay P&L and trade counts.
