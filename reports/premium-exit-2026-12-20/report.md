# Premium exits: sell at +100%, cut at −50% (new-code engine, 35 paper days)

**Answer: it loses badly. −24,056 against the live exits' +10,593 over the same 35 days, paired t −1.97, and the
median trade is held 320 minutes instead of 8. Do not run this. The data also cannot measure it cleanly — 48% of
the bars in a held position have no recorded quote — so the size of the loss is less trustworthy than its sign.**

## What was asked and what was run

"2x profit and −1 of profit… 100% and 50" was read as: exit when the option premium is double what was paid
(+100%), cut when it has halved (−50%). Confirmed before running. Both readings of which price the rule watches
were run, because the spread decides a lot here:

- `prem100_50_bid` — the **bid**, what the position could actually be sold for. Realistic: the spread is paid at
  entry (filled at ask) and counted again on the way out.
- `prem100_50_mid` — the **mid**. Flatters the rule, but it is the number a chart or a broker P&L column shows.

Engine, days, bots and data are the same as `reports/stop-target-2026-12-20`: `~/scalp-city-ema5` (port 8011,
view 5175), all nine bots, all 35 recorded paper days 2026-10-29 … 2026-12-18, Webull only, fills at the
recorder's real bid/ask. The premium rule replaces both underlying levels; the 15:55 ET flatten still applies and
entries are untouched. Script: `backtest/premium_exit_sweep.py`.

## Results

| variant | exit rule | trades | net | per trade | t | win % | avg win | avg loss | median hold | worst day |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (live) | 1.0 / 2.0 ATR on the underlying | 337 | **+10,593** | +31.4 | +0.79 | 42.1 | +752 | −493 | 8 min | −4,900 |
| prem100_50_bid | +100% / −50% premium, bid | 83 | **−24,056** | −289.8 | −2.30 | 28.9 | +1,072 | −844 | 320 min | −7,172 |
| prem100_50_mid | +100% / −50% premium, mid | 83 | −23,756 | −286.2 | −2.28 | 28.9 | +1,072 | −839 | 326 min | −7,172 |
| atr0.5_1.5 (context) | 0.5 / 1.5 ATR on the underlying | 394 | +17,697 | +44.9 | +1.71 | 43.1 | +516 | −313 | 4 min | −3,115 |

Paired on the same day, bot and entry minute: 83 matched trades, **−251.5 per trade, −20,871 net, t = −1.97**,
27 better / 56 worse. Clustered by day: **−990 a day, t = −1.78, better on 13 of 35 days**. Bid vs mid changes
almost nothing (+300 on 35 days), so the spread is not what breaks it.

Bid and mid give the same answer because the rule almost never fires either way.

## Why it loses

Exit reasons, `prem100_50_bid`: **TARGET 10 trades +20,070 · STOP 25 trades −21,776 · TIME 48 trades −22,350**.

1. **The rule almost never triggers.** A ±100%/−50% move in an ATM 1DTE premium is a large move; across 35 days
   the take fired 10 times and the cut 25 times. Everything else — 48 of 83 closed trades — ran to the 15:55
   flatten. The strategy stops being a scalp and becomes "buy at 9:47, hold the 1DTE all day".
2. **Holding a 1DTE all day is the loss.** The TIME bucket alone is −22,350, essentially the whole deficit. Theta
   on a next-day expiry over six hours is not something a wide profit target can outrun.
3. **It blocks the bots.** 83 closed trades against the baseline's 337: a position held to 15:55 means no
   cooldown, no re-entry, one trade per bot per day at most. 254 trades the baseline took have no counterpart
   here. By the no-trade-reduction rule this alone disqualifies the variant — the few remaining trades are not a
   cleaner sample, they are the same early entries with their exits removed.
4. **Direction of the asymmetry is backwards for this engine.** The bots' edge, such as it is, shows up in the
   first few minutes after the trigger (baseline median hold 8 minutes, 0.5/1.5 ATR 4 minutes and the best net of
   the four). A rule that waits for a double is waiting past the window in which the signal means anything.

## The modeling trap this run hit first, and why the first numbers were thrown away

The first version fell back to the live ATR levels on any bar with no recorded quote. That produced a much
flatter-looking +6,738, and it was wrong: by the time a quote gap appears in a long hold, the underlying has
usually already breached the stale ATR stop, so the gap fires it instantly. 167 of 212 exits came out that way —
the rule under test governed only 30 of them. The reported run instead **holds through a quote-less bar**, so
every exit here is the premium rule, the 15:55 flatten, or an engine-level event.

## Data limits (read before trusting the magnitude)

- **28,293 of 59,097 managed bars (48%) had no recorded quote** for the held contract, against roughly 1% in the
  baseline. The recorder snapshots the ~30 symbols around the then-ATM strike each minute; a contract held for
  five hours drifts away from ATM and stops being snapshotted. Long holds are exactly the case this data covers
  worst.
- **132 trades never closed** in the premium variants (no quote at the flatten) and are excluded from P&L, against
  4 in the baseline. The excluded trades are the ones that moved furthest from ATM, i.e. the biggest winners and
  losers both.
- 35 days is one regime, and both halves are negative here (−414.5 then −127.1 per trade), so the sign at least
  does not depend on the split.

## Recommendation

Reject +100% / −50% on the premium. If the intent behind "2x profit" is a bigger reward-to-risk ratio rather
than premium-based levels specifically, the ATR grid already tests that honestly and on fully priced data:
0.5 ATR stop / 1.5 ATR target was the best of the four there (+17,697, still only t 0.64 day-clustered). A
premium rule that could plausibly work would need much nearer levels — on the order of +25% / −15%, which is
roughly where a 1 ATR underlying move lands on these contracts — and would need the recorder to snapshot held
contracts regardless of moneyness before the result could be believed.
