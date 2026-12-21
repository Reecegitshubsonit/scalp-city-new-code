# Entry sweep, both windows, new-code engine

Run 2026-12-21. Eighteen entry variants on two windows at once, so no variant can be judged by the recent
paper days alone. Exits are the live 1.0 ATR stop / 2.0 ATR fixed target in every variant; only entries move.

## Method

- Windows: 248 days (2025-11-17 .. 2026-11-13, "12mo") and the 35 paper days (2026-10-29 .. 2026-12-18,
  "paper"). Both priced from Alpaca 1-minute option bars through `backtest/replay_harness.py`, buy at modeled
  ask + $0.01, sell at modeled bid − $0.01. Caps disabled.
- Settings-level variants go through `--set`. Variants that change a bot's own rules (side rule, chop filter,
  per-bot last entry, the range window) are applied by `entry_variant.py`, which patches `engine.BOT_SPECS`
  before the engine is built. Nothing in `scalpcity/` is edited.
- Entry changes alter which signals fire, so trades do not pair 1:1 the way the stop/target cells did. The
  comparison is per trade and by t, not paired.

## Result

| Variant | 12mo trades | 12mo net $ | 12mo $/trade | t | Paper trades | Paper net $ | Paper $/trade | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base (live rules) | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |
| last entry 11:59 | 3989 | −155,294 | −38.9 | −4.94 | 491 | +14,368 | +29.3 | +0.86 |
| last entry 15:00 | 6412 | −226,122 | −35.3 | −6.48 | 764 | +3,333 | +4.4 | +0.18 |
| last entry 10:29 | 2302 | −108,222 | −47.0 | −4.11 | 284 | +15,925 | +56.1 | +1.13 |
| vwap+range side "own" | 3580 | −116,457 | −32.5 | −3.65 | 467 | +9,189 | +19.7 | +0.54 |
| ema50 side "trend" | 2981 | −110,724 | −37.1 | −3.81 | 380 | +26,361 | +69.4 | +1.71 |
| chop filter on all bots | 2871 | −116,999 | −40.8 | −4.12 | 371 | +22,600 | +60.9 | +1.48 |
| chop filter off vwap | 3235 | −125,087 | −38.7 | −4.15 | 413 | +16,219 | +39.3 | +1.02 |
| range window from 9:35 | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |
| range window from 10:00 | 2565 | −90,087 | −35.1 | −3.41 | 325 | +24,779 | +76.2 | +1.73 |
| cooldown 0 s | 3035 | −105,259 | −34.7 | −3.59 | 387 | +27,580 | +71.3 | +1.77 |
| cooldown 300 s | 2737 | −95,263 | −34.8 | −3.42 | 355 | +22,253 | +62.7 | +1.49 |
| squeeze 0.0 | 3235 | −125,087 | −38.7 | −4.15 | 413 | +16,219 | +39.3 | +1.02 |
| squeeze 0.25 | 2796 | −99,257 | −35.5 | −3.53 | 365 | +19,539 | +53.5 | +1.30 |
| forming_min_charge 0 | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |
| forming_min_charge 60 | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |
| max_spread_pct 0.05 | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |
| max_spread_pct 0.30 | 3000 | −109,307 | −36.4 | −3.75 | 383 | +24,409 | +63.7 | +1.58 |

## What the two windows agree on

Three of the engine's existing rules are confirmed, and that is the useful output of this sweep:

- **The 11:00 ET cutoff earns its place.** Trading to 11:59 costs $7.5 a trade over 12 months and $34 a trade on
  the paper days; trading to 15:00 doubles the trade count and all but erases the paper window's profit. Both
  windows, same direction, and over 12 months the effect is far outside noise.
- **The trend filter earns its place.** Letting vwap and range trade their own direction loses more money over
  12 months (−116,457 against −109,307) and cuts the paper window by more than half (+9,189 against +24,409).
- **The chop filter earns its place.** Turning it off for vwap (equivalently, `squeeze_atr=0`) is worse on both
  windows, by $2.3 a trade over 12 months and $24 a trade on the paper days.

## What does not work, and why the "improvements" are not improvements

No variant makes the 12-month window positive. Nothing comes close: the best is −90,087.

The three variants that cut the 12-month loss most — range window from 10:00 (−90,087), cooldown 300 s
(−95,263), squeeze 0.25 (−99,257) — do it by trading less, not by trading better. Per trade they are −35.1,
−34.8 and −35.5 against the base's −36.4, a difference of about $1.50 a trade, while the trade count falls by
15%, 9% and 7%. That is the trade-reduction pattern: the loss rate per trade is intact and there are simply
fewer trades carrying it. By the same arithmetic, cutting entries to zero would "save" the whole 109k.

One variant moves per trade in the right direction on both windows while taking *more* trades, not fewer:
**cooldown 0 s** (12mo −34.7 against −36.4 on 3,035 trades; paper +71.3 against +63.7 on 387). It is the only
candidate in the sweep that is not a reduction. It is also small — $1.70 a trade over 12 months, inside the
noise of a sample whose own t is −3.59 — and it leaves the 12-month result at −105,259. It is not a fix.

## Two knobs that do nothing in the replay

`forming_min_charge` and `max_spread_pct` give byte-identical results at every setting tested. For the spread
gate the reason is structural: the replay prices every quote as close ± half-spread, so the modeled spread is a
fixed 1-2 cents and `spread/mid` never approaches 15% except on options under about $0.13. The gate can fire
live, where real spreads widen, but it can never fire in this backtest. Any future test of that gate has to run
against recorded quotes, not modeled ones. `forming_min_charge` not binding needs its own look; the forming-entry
path may simply not be reached with these triggers.

## Verdict on the whole question

Across the stop/target grid, the fill-source test and now the entry sweep, nothing has been found that makes
this engine's edge positive over 248 days, and nothing survives both windows except the rules already in place.
The recent 35 days are good for these entries under both price sources; the preceding year is bad for them
under the only source that covers it. Until forward paper days say otherwise, the defensible position is to
change nothing.

## Files

- `12mo/<variant>/`, `paper/<variant>/` — summary, params and daily P&L for each run (trade-level CSVs and
  event logs stayed in the scratchpad).
- `entry_variant.py`, `entry_sweep.sh` — the wrapper and the sweep as run.
