# Live-log audit of the new-code engine (5175), redone on its own logs

Run 2026-12-20. Script `run.py` in this folder; full console output in `output.txt`.
Reads `logs-ema5/*-live.jsonl` only — 35 days, 2026-10-29 to 2026-12-18, 315 bot-days.

Earlier in the same session these questions were answered against `~/scalp-city/logs/` (V2, port 8010,
trail exit). That was the wrong engine. This file replaces those answers. Both log sets are named
`<date>-live.jsonl`, so the directory is the only thing that distinguishes them.

## 1. Why the EMA50 bot does not trade every day

105 EMA50 bot-days (35 days x 3 tickers), counted inside the 10:00-10:59 ET window:

| Outcome | Bot-days | Share |
|---|---:|---:|
| Watched the whole hour, no 5-minute EMA50 cross | 69 | **66%** |
| Signal fired | 28 | 27% |
| — of those, entry filled | 24 | 23% |
| — of those, refused for remaining loss room | 2 | 2% |
| Locked before or during the window | 5 | 5% |
| No engine log in the window at all | 3 | 3% |

**The answer is the same as on V2 and the structural cause is larger here: two thirds of bot-days simply
have no cross.** `BOT_SPECS["ema50"]` allows entries from 10:00 and `Settings.last_entry` is 10:59, and a
signal only comes from a 5-minute bucket that closes on time, so the bot gets 12 decision points per ticker
per day. A 5-minute EMA50 cross is not a once-an-hour event.

What is different from the V2 answer: on V2, 14% of bot-days were locked out by the engine-wide loss cap
before 10:00. **On 5175 that is 5%, and all of it is historical** — see section 3.

Ruled out here as on V2: zero `WARMING_UP` codes, so the prior-session warm-up fills EMA(50) every day.

## 2. The stuck-pending bug is real on this engine

A bot that fires a signal and never receives a fill or a rejection keeps `pending = "entry"` forever. It
then emits ticks in state `fired` and evaluates nothing. Four bot-days:

| Day | Bot | Ticks stuck in `fired` | Last tick |
|---|---|---:|---|
| 2026-11-10 | IWM-VWAP | 323 | 15:59 |
| 2026-11-12 | SPY-RANGE | 317 | 15:59 |
| 2026-11-20 | QQQ-RANGE | 84 | 11:47 |
| 2026-12-16 | SPY-RANGE | 340 | 15:59 |

Three of the four ran to 15:59, i.e. the bot was dead for the rest of the session and reported nothing wrong.

Cause, in `scalpcity/engine.py:142`: `_execute` calls `self.quotes.get(contract, bar.end)` with no try/except,
while the identical call at line 126 in `_held` **is** wrapped. `Bot._fire` sets `pending = "entry"` before the
intent reaches `_execute`, so an exception from that quote call escapes to `run_live`'s blanket
`except Exception`, and nothing clears `pending`. It cannot self-heal: the stale check and `apply_engine_cap`
both require `pending is None`. Only a restart clears it.

This is the one defect in this audit that is a defect rather than a design consequence.

## 3. The loss cap is off now; the profit lock is not

All 68 `LOSS_ROOM` rejections and all 20 loss-cap lockouts fall on or before 2026-11-16
(2026-10-29, 10-30, 11-04, 11-05, 11-06, 11-10, 11-12, 11-13, 11-16). After `run_newcode.sh` adopted
`--daily-loss 1000000` there are none. The loss cap is no longer a gate on this engine.

**`daily_goal` is.** It is $600 per bot and it still applies:

| | Bot-days | Share |
|---|---:|---:|
| Locked for the day by DAILY_GOAL | 54 of 315 | **17%** |
| — locked before 11:00, i.e. inside the entry window | 46 of 54 | 85% |

Earliest lock 09:35, median 10:21. By bot: QQQ-RANGE 16 of 35 days, SPY-VWAP 11, QQQ-VWAP 10.

So on 5175 the gate that most often stops a bot mid-window is the **profit** lock, not the loss cap — QQQ-RANGE
stops trading before 11:00 on nearly half of all days because it is up $600. Whether that is wanted is a
decision, not a bug, but it was not visible while the V2 logs were being read.

## 4. Realised P&L, 35 days

| Exit | n | total $ | avg $ | median $ |
|---|---:|---:|---:|---:|
| TARGET | 126 | +97,412 | +773 | +650 |
| STOP | 176 | -87,980 | -500 | -430 |

| Ticker | n | total $ | avg $ |
|---|---:|---:|---:|
| IWM | 107 | +4,500 | +42 |
| QQQ | 99 | +4,447 | +45 |
| SPY | 96 | +485 | +5 |

Net **+9,432** over 35 days, 20 up days / 14 down. This is the figure the replay baseline reproduces
(+31.4 per trade in `reports/wick-target-2026-12-20` against +31.2 per trade here).

## What did NOT need redoing

The two exit backtests already ran against this engine, and the run records prove it:
`reports/wick-target-2026-12-20/params.json` and `reports/giveback-2026-12-20/params.json` both record
`root: data/webull-ema5`, `daily_loss: 1000000.0`, 35 days 2026-10-29..2026-12-18, and the scripts resolve
`scalpcity` to `/home/ronaldsecret/scalp-city-ema5/scalpcity/__init__.py` with no `trail_enabled` field and
`stop_atr/target_atr = 1.0/2.0`. Their baseline reproducing this engine's live net is the independent check.
Only the Python interpreter came from `~/scalp-city/.venv`, which is how `run_newcode.sh` starts the live
engine too.
