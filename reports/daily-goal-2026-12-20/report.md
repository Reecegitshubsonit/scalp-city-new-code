# Daily profit goal raised from $600 to $800-$1,000: option-priced replay

Run 2026-12-20. Script `backtest/replay_harness.py`, unchanged engine code (Scalp City V2 settings:
1 ATR close-based stop, no fixed target, trail 1.5 x current ATR armed at 0.5 ATR, entries to 10:59 ET).
The only setting changed between runs is `daily_goal`. Everything else, including the engine-wide
`daily_loss = 800` cap and the QQQ exemption, is the live default.

## What `daily_goal` actually is

`Settings.daily_goal` is **per bot**, not per engine (`scalpcity/bot.py:280` — a bot locks when its own
`pnl_day >= daily_goal`). With 9 bots (QQQ/SPY/IWM x vwap/ema50/range), today's $600 setting is a cap of
up to $5,400 across the engine on a day when every bot hits it. Raising it to $800-$1,000 raises that
ceiling to $7,200-$9,000. It does not set a target of $800-$1,000 for the day; it only decides when a bot
that is already up stops taking new entries.

## Runs

- Window A, 12 months: 2025-11-17 .. 2026-11-13, 248 trading days.
  Data `backtest/data/{QQQ,SPY,IWM}_1m_2025-11-17_2026-11-14.json`.
- Window B, paper-match window: 2026-11-11 .. 2026-12-18, 26 trading days.
  Data `backtest/data/match-v2/`, the same data as `reports/fidelity-match-2026-12-20/`.
- Option prices: Alpaca 1-minute option trade bars (real premiums), buy at modeled ask + $0.01 slippage,
  sell at modeled bid - $0.01. Half-spreads from config: SPY 0.005, QQQ 0.010, IWM 0.010.
- Commissions $0 in the headline numbers; a $0.65/contract/side sensitivity is at the end.
- Every run was online, `option_bars_missing_offline = 0` in all 20 runs, so no trade was priced from a
  missing bar. Raw outputs: `replay-12mo/g<goal>/` and `replay-match/g<goal>/`, `g100000000` = no goal lock.

## Window A, 12 months, 248 days

| daily_goal | Trades | Net $ | Avg $/trade | Win rate | Profit factor | Mean $/day | SD $/day | t | Max DD $ | Positive days |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 400 | 2,253 | −7,098 | −3.15 | 33.0% | 0.985 | −29 | 2,919 | −0.15 | −63,657 | 92/248 |
| 500 | 2,268 | −6,733 | −2.97 | 32.9% | 0.986 | −27 | 2,917 | −0.15 | −64,877 | 91/248 |
| **600 (live)** | 2,283 | **−4,913** | −2.15 | 32.9% | 0.990 | −20 | 2,971 | −0.10 | −67,197 | 91/248 |
| 700 | 2,297 | −5,363 | −2.33 | 32.8% | 0.989 | −22 | 2,972 | −0.11 | −68,907 | 91/248 |
| **800** | 2,301 | **−6,023** | −2.62 | 32.8% | 0.988 | −24 | 2,972 | −0.13 | −69,027 | 91/248 |
| 900 | 2,315 | −7,173 | −3.10 | 32.7% | 0.985 | −29 | 2,983 | −0.15 | −69,617 | 90/248 |
| **1,000** | 2,318 | **−6,745** | −2.91 | 32.7% | 0.986 | −27 | 2,984 | −0.14 | −69,189 | 91/248 |
| 1,200 | 2,322 | −7,785 | −3.35 | 32.6% | 0.984 | −31 | 2,987 | −0.17 | −69,189 | 91/248 |
| 1,500 | 2,328 | −8,159 | −3.50 | 32.6% | 0.983 | −33 | 2,992 | −0.17 | −69,563 | 91/248 |
| none | 2,343 | −12,929 | −5.52 | 32.6% | 0.974 | −52 | 2,976 | −0.28 | −73,033 | 90/248 |

## Window B, paper-match window, 26 days

| daily_goal | Trades | Net $ | Avg $/trade | Win rate | Profit factor | Mean $/day | SD $/day | t | Max DD $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 400 | 198 | 8,432 | 42.59 | 40.4% | 1.161 | 324 | 2,276 | 0.73 | −7,759 |
| **600 (live)** | 200 | **8,642** | 43.21 | 40.5% | 1.164 | 332 | 2,284 | 0.74 | −7,642 |
| 700 | 202 | 8,174 | 40.47 | 40.1% | 1.154 | 314 | 2,294 | 0.70 | −8,110 |
| **800** | 202 | **8,174** | 40.47 | 40.1% | 1.154 | 314 | 2,294 | 0.70 | −8,110 |
| 900 | 203 | 8,174 | 40.27 | 39.9% | 1.154 | 314 | 2,294 | 0.70 | −8,110 |
| **1,000** | 205 | **10,474** | 51.09 | 40.5% | 1.197 | 403 | 2,369 | 0.87 | −8,110 |
| 1,200 | 205 | 10,474 | 51.09 | 40.5% | 1.197 | 403 | 2,369 | 0.87 | −8,110 |
| 1,500 | 205 | 10,474 | 51.09 | 40.5% | 1.197 | 403 | 2,369 | 0.87 | −8,110 |
| none | 206 | 11,994 | 58.22 | 40.8% | 1.226 | 461 | 2,479 | 0.95 | −8,110 |

## Paired per-day test against the live $600

Each run replays the same days, so the difference can be taken day by day. `n diff days` is the number of
days on which the setting changed anything at all.

12 months (248 days):

| vs $600 | Days changed | Net diff $ | Mean $/day | SD | t |
|---|---:|---:|---:|---:|---:|
| 700 | 10 | −450 | −1.8 | 129 | −0.22 |
| 800 | 13 | −1,110 | −4.5 | 135 | −0.52 |
| 900 | 20 | −2,260 | −9.1 | 169 | −0.85 |
| 1,000 | 23 | −1,832 | −7.4 | 238 | −0.49 |
| 1,500 | 31 | −3,246 | −13.1 | 261 | −0.79 |
| none | 36 | −8,016 | −32.3 | 320 | −1.59 |

26 days:

| vs $600 | Days changed | Net diff $ | Mean $/day | SD | t |
|---|---:|---:|---:|---:|---:|
| 800 | 1 | −468 | −18.0 | 92 | −1.00 |
| 1,000 | 2 | +1,832 | +70.5 | 464 | +0.77 |
| none | 3 | +3,352 | +128.9 | 544 | +1.21 |

## How often the goal binds at all

Bot-days in the no-lock 12-month run that reached each level (2,232 bot-days = 248 days x 9 bots):

| Level | Bot-days | Share |
|---|---:|---:|
| ≥ $400 | 268 | 12.0% |
| ≥ $600 | 197 | 8.8% |
| ≥ $800 | 152 | 6.8% |
| ≥ $1,000 | 114 | 5.1% |
| ≥ $1,500 | 58 | 2.6% |

A bot clears $600 on 8.8% of its days. Moving the threshold to $800 or $1,000 only affects the 2-4% of
bot-days that sit between the two levels, and only the entries taken after the old lock would have fired.
That is why the whole sweep moves trade count by 1.5% (2,283 to 2,318) across 12 months.

## Commission sensitivity, $0.65 per contract per side

| daily_goal | Trades | Net at $0 | Net at $0.65 |
|---|---:|---:|---:|
| 12mo 600 | 2,283 | −4,913 | −33,130 |
| 12mo 800 | 2,301 | −6,023 | −34,468 |
| 12mo 1,000 | 2,318 | −6,745 | −35,415 |
| 12mo none | 2,343 | −12,929 | −41,910 |
| 26d 600 | 200 | 8,642 | 6,178 |
| 26d 800 | 202 | 8,174 | 5,700 |
| 26d 1,000 | 205 | 10,474 | 7,961 |
| 26d none | 206 | 11,994 | 9,468 |

Every dollar of goal increase buys more trades, and each trade costs about $13 in commission at 10
contracts. On real commissions the 12-month ranking is monotonic: higher goal is worse.

## Finding

Raising the daily goal from $600 to anywhere in $800-$1,000 is not measurable in this data.

1. **12 months says slightly worse, inside noise.** $800 gives −$1,110 and $1,000 gives −$1,832 against
   $600, over 248 days with a day-to-day SD of about $2,970. t = −0.52 and −0.49. Nothing significant,
   and the sign of the change is negative at every level above $600.
2. **The 26-day window says better, also inside noise.** $1,000 gives +$1,832, but it comes from exactly
   2 days out of 26, t = 0.77. One good day is worth more than the whole effect.
3. **The two windows disagree about the sign.** No lock at all is the worst setting over 12 months
   (−$12,929 vs −$4,913) and the best over 26 days (+$11,994 vs +$8,642). A parameter whose sign flips
   between samples is fitting the sample, not an edge.
4. **With commissions, higher is strictly worse over 12 months**, because the only thing the change buys
   is extra trades at a negative average.
5. **The setting is too rare to matter.** It touches 10-23 days of 248. It cannot be the lever that moves
   the strategy's result either way.

The one real consideration is not P&L but risk: $600 per bot is up to $5,400 of engine exposure on a
good day, $1,000 per bot is up to $9,000, and the engine-wide loss cap stays at $800 with QQQ exempt.
Raising the goal widens the band between the best and worst possible day without a measured return.

## Reproduce

```
.venv/bin/python backtest/replay_harness.py --start 2025-11-17 --end 2026-11-13 --slippage 0.01 --fee 0.0 \
  --set daily_goal=800 --data-dir <dir with {QQQ,SPY,IWM}_1m.json> --out reports/daily-goal-2026-12-20/replay-12mo/g800
.venv/bin/python backtest/replay_harness.py --start 2026-11-11 --end 2026-12-18 --slippage 0.01 --fee 0.0 \
  --set daily_goal=800 --data-dir backtest/data/match-v2 --out reports/daily-goal-2026-12-20/replay-match/g800
```

Tables: `tab2.py <run dir>`, paired test `paired.py <run dir>`, commissions `fees.py <run dir>`.
Runs must be serial, not parallel: parallel runs race on the shared `data/cache` option-bar files and
can leave a truncated JSON file behind.
