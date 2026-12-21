# Scalp City CONFIRM engine (port 8012)

A copy of the **Scalp City new code** — the localhost 5175 code, `~/scalp-city-ema5` — with one difference:

```python
entry_confirm_bars: int = 1    # scalpcity/config.py
```

The bot waits one closed 1-minute bar after a trigger fires, then enters, with no extra condition. The wait
re-checks only the entry window — locked, paused, stale data, cooldown, `no_entry_from`, `last_entry` — and
does not re-check the trigger. This is the research harness's `delay_1bar`, measured in
`~/scalp-city-ema5/reports/entry-delay-43day-2026-12-20`.

Everything else is the 5175 code: the same bots, triggers, sizing, 1 ATR stop and 2 ATR fixed target.

## Real sandbox orders, on its own account

| engine | repo | port | view | paper account | orders |
|---|---|---|---|---|---|
| Scalp City V2 | `~/scalp-city` | 8010 | 5174 | DEA33J5B (CASH) | real sandbox |
| Scalp City (new code) | `~/scalp-city-ema5` | 8011 | 5175 | DEA43J63 (MARGIN) | real sandbox |
| Scalp City CONFIRM | `~/scalp-city-confirm` | 8012 | none | **DEA73GHB (MARGIN)** | real sandbox |

DEA73GHB is MARGIN, the same type as the 5175 engine's account, so buying power and settlement behave the
same way. No two engines share an account.

## It must start before the open, not mid-session

Starting a third engine during market hours hit the sandbox's rate limit:

```
webull.core.exception.exceptions.ServerException: HTTP Status: 429, Code: TOO_MANY_REQUESTS
```

The burst comes from `feed.startup`, which fetches history for all three tickers at once. The timer starts
the service Mon-Fri at **07:14 America/Denver**, hours before the open, where that burst is harmless. Do not
`systemctl --user restart scalpcity-confirm` while the market is open unless the 8011 engine is flat: the
8011 engine takes 429s of its own under that load, and it is the one holding real positions.

## Reading the result

```
~/scalp-city-ema5/backtest/compare_confirm.py
```

Both engines now place real orders, so the P&L comparison is apples to apples — the entry rule is the only
difference between them.

One thing to watch: `WebullPaperBroker` is built with `fallback=ModeledBroker()`, so an order that the
sandbox refuses is filled from the modeled bid/ask instead, and the fill is recorded with
`source = "modeled"` rather than the broker's own source. `compare_confirm.py` counts fills by source. If
the confirm engine shows modeled fills and 8011 does not, the comparison is contaminated and the account is
probably unfunded or refusing orders.

## Why it exists

The 43-day replay says the one-bar wait is worth about +177 a day. The replay's own disagreement with the
live engine is about 1,121 a day, so the backtest cannot resolve the effect; this engine can. Expect it to
take a long time: at roughly 1,900 a day of day-to-day spread, separating a 180-a-day effect from zero needs
hundreds of trading days. Read the entry columns long before the P&L column means anything.
