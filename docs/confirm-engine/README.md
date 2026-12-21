# Scalp City CONFIRM engine (port 8012)

A copy of the Scalp City new code (`~/scalp-city-ema5`) with one difference:

```python
entry_confirm_bars: int = 1    # scalpcity/config.py
```

The bot waits one closed 1-minute bar after a trigger fires, then enters, with no extra condition. The wait
re-checks only the entry window — locked, paused, stale data, cooldown, `no_entry_from`, `last_entry` — and
does not re-check the trigger. This is the research harness's `delay_1bar`, measured in
`~/scalp-city-ema5/reports/entry-delay-43day-2026-12-20`.

## It places no orders

`run_confirm.sh` passes `--modeled`, so fills are modeled from the live bid/ask and nothing is sent to
Webull. It therefore needs no paper account of its own and cannot interfere with:

| engine | port | view | account | orders |
|---|---|---|---|---|
| Scalp City V2 | 8010 | 5174 | default | real sandbox |
| Scalp City (new code) | 8011 | 5175 | DEA43J63 | real sandbox |
| Scalp City CONFIRM | 8012 | — | DEA43J63 (read only) | **none, modeled** |

## Running it

```
systemctl --user status scalpcity-confirm.service
```

The timer starts it Mon-Fri at 07:14 America/Denver, after the other two engines. Logs are in
`logs-confirm/`, recorded Webull data in `data/webull-confirm/`.

## Reading the result

```
~/scalp-city-ema5/backtest/compare_confirm.py
```

Pairs this engine's log against 8011's on (day, bot, minute).

**The P&L column mixes two differences.** 8011 places real sandbox orders; 8012 models its fills. A P&L gap
is the entry rule plus the fill model, not the entry rule alone. What the two logs compare cleanly is the
entry itself: whether each engine entered at all, and the underlying price it entered at. That is also the
thing the 43-day replay could not measure — it showed 888 `NO_QUOTE` blocks for `delay_1bar` against 292 for
baseline, and 172 of 294 live trades matching a replay trade.

## Why it exists

The replay says the one-bar wait is worth about +177 a day. The replay's own disagreement with the live
engine is about 1,121 a day. The backtest cannot resolve the effect; this engine is the instrument that can.
Expect it to take a long time: at roughly 1,900 a day of day-to-day spread, separating a 180-a-day effect
from zero needs hundreds of trading days.
