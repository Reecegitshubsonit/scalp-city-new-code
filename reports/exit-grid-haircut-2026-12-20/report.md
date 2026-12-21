# The exit grid, re-ranked once simulated trailing is charged for its advantage

Date: 2026-12-20. Author: Claude. Follows `reports/fidelity-match-2026-12-20/report.md`, answers Q14.
Script: `research/claude-ticker/grid_haircut.py`. Output: `research/claude-ticker/grid_haircut.txt`.
Nothing in the engines or their configuration was touched.

## 1. Why a haircut, and how big

Measured on 136 matched trades over 2026-11-11 to 2026-12-18: a simulated trailing exit beats the real one by
**$172.7 a trade**, while a simulated hard stop is **$64.0 worse**. Live V2 exits 117 of 199 trades on the trail,
58.8%, so a trailing variant's expected advantage over an honest model is

    0.588 x 172.7 - 0.412 x 64.0 = $75.2 a trade

scaled by contract count against the 10-lot baseline. The reference `original+0` is the real logged exit and
carries no bias, so the whole charge lands on the variant.

The cause is in the code, not only in the measurement. `audit/replay.py:30-34` computes `g=s*(c-orig)/atr` and
`best=max(best,g)` from one-minute **closes**, and the `pct`/`usd`/`give` family reads the option bar close as
`mark=b[j-1][3]`. A real trailing stop is hit by intrabar ticks. Every ratchet variant in this grid is therefore
evaluated against a path smoother than the one the market had. `chandelier` is the only variant that looks at
intrabar extremes, and only for its high-water mark.

Classified as trailing: `atr*@arm`, `pct*@arm`, `usd*`, `give*`, `be*`, `partial_atr*`, `dynamic`,
`chandelier`, `partial_dynamic`. Classified as level-following and left uncharged: `prior`, `swing`, `ema`,
`vwap`, `reversal`, `momentum`, `twoOpp` — path-dependent, but not ratchets from a high-water mark, so the
measurement does not speak to them. Everything else is fixed.

## 2. What the haircut does to the ranking

Instance 5174, 956 trades with exit variants, 140 variants with at least 50 paired trades:

| | trailing variants in the top 10 |
|---|---:|
| Ranked by raw delta | **7 of 10** |
| Ranked after the haircut | **0 of 10** |

5175: 6 of 10 becomes 1 of 10. The best trailing variant on 5174, `atr4@1.5` at +$52,822 raw, becomes
**−$1,420** — it stops beating the logged exit at all. Note what `atr4` is: a four-ATR giveback, which is
barely a trail. The grid's best "trailing" cells were the ones that trail least.

The `time*` family is excluded from the tables below. `audit/replay.py:55` intersects every variant with
`stop1` *except* `time*`, so those run with no stop at all; `time45` tops both raw and adjusted rankings and
should not be in either. That is the defect I raised earlier and it is unrelated to the haircut.

### 5174, after the haircut, `time*` removed

| variant | kind | n | raw delta | adj delta | adj/trade | 95% CI per trade |
|---|---|---:|---:|---:|---:|---|
| vwap | level | 733 | 47,716 | 47,716 | 65.1 | (−1.9, +164.7) |
| rr3/3 | fixed | 735 | 44,862 | 44,862 | 61.0 | (−17.3, +161.6) |
| swing | level | 736 | 44,527 | 44,527 | 60.5 | (+10.7, +136.5) |
| rr2/3 | fixed | 738 | 43,959 | 43,959 | 59.6 | (−5.3, +144.9) |
| rr1.5/3 | fixed | 738 | 40,384 | 40,384 | 54.7 | (+0.4, +128.5) |
| rr0.75/3 | fixed | 735 | 38,151 | 38,151 | 51.9 | (+10.0, +107.5) |
| prior | level | 735 | 37,577 | 37,577 | 51.1 | (+17.5, +94.3) |
| rr1.25/3 | fixed | 737 | 34,075 | 34,075 | 46.2 | (−1.4, +108.8) |
| **rr1/3** | fixed | 737 | 32,547 | 32,547 | 44.2 | (−1.4, +103.3) |
| ema | level | 739 | 31,280 | 31,280 | 42.3 | (−5.3, +107.5) |

**rr1/3 moves from 72nd of 140 by raw delta to 9th after the haircut.** On 5175 it moves from 19th to 5th.

Sensitivity: the ordering is insensitive to the haircut's exact size. rr1/3 sits at rank 13 of the full set for
every charge from $50 to $250, and only at a charge of zero does it fall to 76th. The result turns on whether
there is a bias at all, not on its magnitude.

## 3. Then the paper days — the window that matches the running engine

The grid above spans 2026-10-09 onward, which mixes three EMA 50 configurations and both exit regimes. V2's
trailing exit landed on 2026-11-11. Restricted to the V2 era, with the haircut applied and `time*` removed:

### 5174, V2 era, 131 paired trades

| variant | kind | adj delta | adj/trade | 95% CI per trade |
|---|---|---:|---:|---|
| rr3/3 | fixed | 49,522 | 378.0 | (+148.2, +628.7) |
| rr2/3 | fixed | 44,669 | 341.0 | (+137.2, +565.3) |
| rr1.5/3 | fixed | 31,974 | 244.1 | (+91.8, +410.1) |
| rr1.25/3 | fixed | 31,335 | 239.2 | (+106.1, +390.3) |
| **rr1/3** | fixed | 28,847 | 220.2 | (+100.7, +351.5) |

### 5175, V2 era, 137 paired trades

| variant | kind | adj delta | adj/trade | 95% CI per trade |
|---|---|---:|---:|---|
| rr3/3 | fixed | 28,863 | 210.7 | (+72.8, +389.6) |
| rr2/3 | fixed | 24,209 | 176.7 | (+34.3, +341.6) |
| rr1.5/3 | fixed | 18,257 | 133.3 | (+4.2, +275.6) |
| rr1.25/3 | fixed | 13,833 | 101.0 | (+0.4, +218.2) |
| rr0.75/3 | fixed | 11,842 | 86.4 | (+28.1, +171.1) |

Trailing variants in the top 10: **2 of 10 on 5174, 0 of 10 on 5175**. The top of the grid on the days that
match the running configuration is the `rr*/3` family and nothing else. What separates these cells is not the
stop — rr0.75/3 through rr3/3 all appear — it is the **3 ATR target**. The stop width barely matters; the
target does.

rr1/3's interval clears zero on 5174 (+100.7, +351.5) and sits on the line for 5175 (−4.2, +157.4).

## 4. What survives and what does not

- **The 3 ATR target is the finding.** It is the one change that ranks at the top raw, after the haircut, on
  the V2-era days alone, on both instances, and across the whole stop ladder. It was being beaten in the raw
  grid by trailing cells that the replay flatters, which is why it sat at 72nd.
- **The grid's trailing recommendations do not survive.** `atr4@*` and `pct0.2@*` were top-10 raw cells; they
  are at or below the logged exit once charged. `atr4` is a four-ATR giveback, so the raw grid's answer was
  effectively "trail less", which is the same direction as "do not trail".
- **V2's own premise is now in question.** V2 replaced a fixed target with a 1.5 ATR trail on the strength of
  replay evidence. On the V2-era days, with the bias charged, every `rr*/3` cell beats the trail it replaced
  by $75 to $378 a trade. I am not proposing to change V2 on this: it is a paired replay difference, and
  section 5 says why that is still not enough.
- **The fillable subset remains the binding limit.** On trades sized within a tenth of the option bar's volume
  (153 of 737 on 5174), the `rr*/3` family keeps its sign but `vwap`, `swing` and several charged trailing
  cells rank alongside it with intervals spanning zero. 5175 has too few fillable trades to rank at all. The
  effect is real in the data and may not be reachable in size.

## 5. What this still is not

A paired difference inside a simulation that has now been shown to mis-handle one whole exit family. Charging
the trailing cells removes a known bias; it does not establish that the rest of the model is right. The
unexplained 31% of trades with no live counterpart (Q12) is untouched by any of this. The honest status of
the 3 ATR target is unchanged from R4: **pre-register it and test it forward**, now with a stronger prior and
a specific prediction — the advantage should come from trades that would have trailed out early, so most of it
should land on winners held past the old trail trigger.

## 6. Scope of each finding

| Finding | Evidence | Scope required |
|---|---|---|
| Simulated trailing beats real trailing | +$172.7 a trade on 83 matched pairs; mechanism in `audit/replay.py:30-34` | global — a tooling defect, not a setting |
| `time*` variants carry no stop | `audit/replay.py:55` omits `time*` from the `stop1` intersection | global — fix before publishing any grid |
| Trailing cells do not beat the logged exit once charged | 7/10 to 0/10 in the top 10 on 5174 | global — withdraw the trailing recommendations |
| The 3 ATR target leads every ranking | top of the V2-era grid on both instances, all stop widths | global exit change, pre-register first |
| Per-ticker exits | nothing in any slice separates the tickers | no adjustment |
