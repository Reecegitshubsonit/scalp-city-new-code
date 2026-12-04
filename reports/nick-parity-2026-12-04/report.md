# Nick Fischer's rules on our paper days, 2026-12-04

Script: `backtest/nick_parity.py`. Outputs: `cap/` and `nocap/`, each with `params.json`, `summary.json`, `trades.csv`
and `daily.csv`. The per-day replay event logs (about 1 GB) are not committed. The script regenerates them in about
two minutes.

Data: 35 recorded Webull paper days, 2026-10-14 to 2026-12-03 (two have no trades in either live or replay). Every
day runs through the real `Engine` with V2's rules. Fills use the recorded Webull bid/ask: buy at the ask, sell at the
bid. Nothing in `scalpcity/` was changed. Each variant patches the engine inside the script only.

## Answer

**None of Nick's rules passed.** No variant beat the baseline in both halves of the days under both loss-cap settings.
Every |t| is below 1, except two rules that are clearly worse:

- **Nick's give-back-half trail** loses about four times more per trade than V2's trail (t = -4.5 and -4.0). On big
  runs it gives back half the move, where V2 gives back 1.5 ATR. On small runs it lets the trade fall to the full
  stop, where V2 exits earlier. Example: QQQ-RANGE on 11/19 made +$4,520 under V2 and +$1,100 under give-back.
- **Entries until 14:00 ET** lose money (t = -1.9 and -2.5). Trades entered from 11:00 on lost -$16,061 with the cap
  and -$28,516 without. **This backs your 11:00 cutoff.**

The best combination, Nick's exits plus calls only plus the 0.3 ATR breakout buffer, with the 11:00 cutoff kept, made
+$18.9 and +$21.2 per trade. That is not evidence of an edge:
- It takes 31% to 45% fewer trades, almost all from calls only.
- It made money in the first half of the days and lost in the second.
- It made money on days QQQ rose and lost on days QQQ fell.

That is a market-direction bet, not an edge.

## Variants

| Variant | Rule |
|---|---|
| baseline | V2 as live: 1 ATR stop, 1.5 ATR trail armed at 0.5 ATR, no target, entries until 10:59 ET |
| calls_only | Nick's NO BEARS: a signal that would buy a put is skipped. Trend filter kept. |
| window_14 | Entries until 13:59 ET on every bot |
| range_bufK | Range bot fires only when the close clears the 9:30-9:45 range by K x the 5-minute ATR (Nick: 0.3) |
| pct_lockL | Arms when bid >= entry x (1+L), then exits when bid <= entry + 0.6 x (best bid - entry) |
| tp_1.25 | Exit when bid >= 1.25 x entry |
| giveback_1.5 | Replaces V2's trail: arms once a close is 1.5 ATR in favour, exits on a close back at half the best excursion |
| nick_exits | pct_lock1.5 + tp_1.25 + giveback_1.5 |
| nick_all_11 | nick_exits + calls_only + range_buf0.3, 11:00 cutoff kept |
| nick_all_14 | nick_all_11 with entries until 13:59 |

"Both halves beat base" is the promotion rule from the game plan: net per trade above baseline in the first and the
second half of the days.

### Live loss cap ($800 engine-wide, QQQ exempt)

| Variant | Trades | vs base | Net | Per trade | t | 1st half | 2nd half | Up days | Down days | Worst day | Win % | Both halves beat base? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 275 | +0 | -7,517 | -27.3 | -0.63 | -37.3 | -12.9 | -46.0 (151) | -4.6 (124) | -3,013 | 33.8 | — |
| calls_only | 175 | -100 | -8,066 | -46.1 | -1.14 | +3.3 | -120.1 | -30.7 (117) | -77.1 (58) | -2,960 | 34.3 | no |
| window_14 | 442 | +167 | -23,578 | -53.3 | -1.89 | -43.7 | -67.3 | -57.3 (259) | -47.8 (183) | -4,018 | 32.6 | no |
| range_buf0.15 | 264 | -11 | -7,786 | -29.5 | -0.72 | -66.7 | +24.3 | -38.0 (150) | -18.3 (114) | -3,500 | 33.0 | no |
| range_buf0.3 | 262 | -13 | -3,432 | -13.1 | -0.34 | -29.4 | +9.7 | -9.5 (149) | -17.9 (113) | -2,880 | 36.6 | yes |
| pct_lock1.5 | 304 | +29 | -6,672 | -21.9 | -0.63 | -20.0 | -24.7 | -89.1 (161) | +53.6 (143) | -4,824 | 41.1 | no |
| pct_lock5 | 279 | +4 | -4,231 | -15.2 | -0.38 | -18.2 | -11.0 | -81.2 (143) | +54.3 (136) | -2,660 | 41.2 | yes |
| tp_1.25 | 277 | +2 | -5,461 | -19.7 | -0.52 | -5.8 | -40.2 | -38.1 (151) | +2.3 (126) | -3,443 | 34.7 | no |
| giveback_1.5 | 258 | -17 | -36,369 | -141.0 | -4.52 | -101.7 | -194.6 | -117.8 (135) | -166.3 (123) | -4,158 | 37.2 | no |
| nick_exits | 305 | +30 | -7,474 | -24.5 | -0.86 | -1.9 | -57.5 | -70.4 (161) | +26.8 (144) | -4,584 | 41.6 | no |
| nick_all_11 | 191 | -84 | +3,612 | +18.9 | +0.64 | +60.4 | -39.9 | +37.0 (126) | -16.1 (65) | -1,684 | 49.7 | no |
| nick_all_14 | 336 | +61 | -666 | -2.0 | -0.10 | +23.4 | -35.0 | +12.1 (225) | -30.5 (111) | -2,399 | 48.8 | no |

window_14: 167 trades entered at or after 11:00 ET, net -16,061.

### No loss cap

| Variant | Trades | vs base | Net | Per trade | t | 1st half | 2nd half | Up days | Down days | Worst day | Win % | Both halves beat base? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | 395 | +0 | -5,136 | -13.0 | -0.40 | -54.9 | +37.6 | -33.9 (209) | +10.4 (186) | -4,660 | 36.5 | — |
| calls_only | 218 | -177 | -1,319 | -6.1 | -0.17 | +3.0 | -18.2 | +28.2 (145) | -74.1 (73) | -3,240 | 39.0 | no |
| window_14 | 711 | +316 | -33,652 | -47.3 | -2.47 | -54.4 | -39.2 | -52.0 (392) | -41.6 (319) | -7,920 | 31.4 | no |
| range_buf0.15 | 388 | -7 | -5,236 | -13.5 | -0.44 | -50.1 | +30.2 | -12.0 (209) | -15.3 (179) | -4,830 | 36.1 | no |
| range_buf0.3 | 373 | -22 | -8,066 | -21.6 | -0.76 | -38.1 | -3.4 | +6.6 (202) | -55.0 (171) | -4,710 | 37.3 | no |
| pct_lock1.5 | 415 | +20 | -293 | -0.7 | -0.03 | -3.9 | +3.0 | -41.4 (216) | +43.5 (199) | -5,164 | 46.0 | no |
| pct_lock5 | 409 | +14 | +2,822 | +6.9 | +0.24 | -8.1 | +24.7 | -25.2 (213) | +41.7 (196) | -3,720 | 46.9 | no |
| tp_1.25 | 396 | +1 | +2,808 | +7.1 | +0.24 | -19.9 | +40.5 | -7.7 (210) | +23.8 (186) | -4,660 | 37.6 | yes |
| giveback_1.5 | 381 | -14 | -37,201 | -97.6 | -3.95 | -101.0 | -93.5 | -80.2 (207) | -118.4 (174) | -5,130 | 39.9 | no |
| nick_exits | 414 | +19 | -2,384 | -5.8 | -0.25 | +10.2 | -24.8 | -33.7 (215) | +24.4 (199) | -4,874 | 46.1 | no |
| nick_all_11 | 217 | -178 | +4,609 | +21.2 | +0.79 | +52.7 | -14.9 | +44.1 (144) | -23.8 (73) | -2,500 | 50.2 | no |
| nick_all_14 | 394 | -1 | +306 | +0.8 | +0.05 | +16.4 | -15.6 | +18.9 (250) | -30.6 (144) | -2,653 | 49.2 | no |

window_14: 316 trades entered at or after 11:00 ET, net -28,516.
## Rules that passed in one run only

Each of these passed the both-halves rule in one cap setting and failed it in the other. Each has |t| below 0.4.

- `range_buf0.3`: passed with the cap, failed without it.
- `pct_lock5`: passed with the cap, failed without it. Its gain comes on down days (+$54 per trade) while it loses on
  up days (-$81 per trade with the cap).
- `tp_1.25`: passed without the cap, failed with it.

The cheapest next check is a fresh run of these three on days recorded after 2026-12-03.

## What the win rate shows

Nick's exits raise the win rate from 34% to 42% (with the cap) and from 37% to 46% (without). Net per trade barely
moves. This matches the 2026-11-17 reading of his ledgers: the percent lock closes small winners and leaves the stop
losses as they were.

## Limits

- **The replay fills better than live.** Over 2026-11-12 to 2026-12-03, live closed 95 trades for +$3,899. The
  baseline replay closed 88 trades for +$167, and 61 trades appear in both. On those 61, replay made +$7,101 against
  live +$5,180, about $31 per trade better. The other trades differ because the engine-wide loss cap depends on the
  order of fills. Compare variants with each other, not with live dollars.
- **Premium exits are checked once a minute**, on the newest snapshot at or before the bar close. Nick's panel updates
  every 3 seconds.
- **Snapshot gaps.** Snapshots hold about 10 strikes per ticker. A position whose contract drops out of them cannot
  exit. On 2026-11-05 one exit retried all day. The open-trade count per variant is in `summary.json`
  (`unpriced_open`, 2 to 16).
- **No fees.** The modeled broker charges none.
- **Days before 2026-11-12 ran older rules live.** The replay applies today's V2 rules to every day. That is the
  intended test, but it means live P&L on those days is not a reference.
- **35 days: QQQ rose on 17 and fell on 18.** Calls-only made money on the up days and lost on the down days, so its
  total depends on the mix of days.
- **Not tested:** worker presets and cash sizing. With negative per-contract results, more contracts only multiply the
  loss. `exit_at_cost` is not tested because its trigger is unknown.
