# Webull against Alpaca: is the 12-month replay's fill model too harsh?

Run 2026-12-20. The last report left one open objection: the paper days price fills from the real Webull
bid/ask, while the 12-month replay prices them from Alpaca 1-minute option bars plus a modeled half-spread.
If the Alpaca model were systematically worse, every 12-month number would be too low. It is not. If anything
it is the other way round.

## Test 1: the same contract and the same minute, both sources

`fillgap.py` matches every (contract, minute) that appears in both `data/webull-ema5/<day>/snapshots.jsonl`
and `~/scalp-city/data/cache/option-<contract>-<day>.json`, over the 12 days both cover
(2026-10-29 .. 2026-11-13): **14,108 matched contract-minutes, 102 contracts**, almost all inside the
$0.50-$20 premium band the bots trade.

| Measure (per contract) | Mean | Median | p10 | p90 |
|---|---:|---:|---:|---:|
| Alpaca mid − Webull mid | −0.150 | −0.335 | −1.555 | +1.430 |
| Buy side: Alpaca ask − Webull ask | −0.153 | −0.335 | −1.555 | +1.425 |
| Sell side: Webull bid − Alpaca bid | +0.148 | +0.330 | −1.430 | +1.545 |
| **Round-trip cost difference** | **−0.005** | **0.000** | −0.020 | +0.010 |
| Webull's real full spread | +0.021 | +0.020 | +0.010 | +0.030 |

Round-trip cost difference by ticker: SPY −0.008, QQQ −0.009, IWM +0.002 per contract.

Reading: the modeled round trip costs the same as, or very slightly less than, Webull's real one. The configured
half-spreads (SPY 0.005, QQQ 0.010, IWM 0.010, so 0.010-0.020 round trip) match the measured Webull full spread
of 0.021. **The spread model is not the problem.**

What is large is the price level: the Alpaca close sits a median $0.335 below the Webull mid for the same minute,
with a wide two-sided spread of outcomes. That is staleness and trade-versus-quote, not cost — the last Alpaca
trade bar in a minute need not be at the quote. It injects noise into both legs, and the legs largely cancel.

## Test 2: re-price the actual trades

`reprice.py` takes the baseline paper-day trades on the overlap days and re-prices both legs from Alpaca bars
(buy at close + half-spread, sell at close − half-spread, bar at most 5 minutes stale), keeping the same
entries, exits and sizes. 116 trades, 114 repriced, 2 with no Alpaca bar.

| Pricing | Net $ | $/trade |
|---|---:|---:|
| Webull recorded bid/ask (as the paper-day grid uses) | +2,580 | +23 |
| Alpaca bars + modeled half-spread (as the 12-month replay uses) | +6,779 | +60 |
| Difference | **+4,199** | **+37 (t +1.31)** |

Alpaca pricing is $37 a trade *more generous* on these days, not less. Entry price: Alpaca − Webull averages
−0.052 (cheaper to buy); exit price −0.017. Sign flips go the same way: 14 trades that lose on Webull prices win
on Alpaca prices, against 4 the other way.

## Verdict on the objection

The objection is dead. The 12-month replay's fill model is, measured against real recorded Webull quotes, equal
on round-trip cost and slightly favourable on level. The −88k to −132k losses across the whole stop/target grid
over 248 days cannot be explained by pessimistic fills — correcting for the measured difference would make those
numbers *worse*, not better.

That leaves the disagreement between the two windows pointing at the windows themselves: 35 recent paper days are
a good stretch for these entries, and the 12-month sample is not. Nothing in the stop/target grid should be put
live on the strength of the paper days alone.

Caveat on this test's own size: 12 overlap days and 114 trades, and the +37/trade difference carries t +1.31, so
the magnitude of the level advantage is not pinned down. The round-trip cost result rests on 14,108
contract-minutes and is solid; the per-trade direction is suggestive, and it points away from the objection.

## Files

- `fillgap.py`, `reprice.py` — the two scripts as run (research scripts, nothing in `scalpcity/` touched).
