# Why nearly every VWAP entry is a retry

42 VWAP bot-days from 2026-11-10, each with a CALL and a PUT side. 8 of the 22 days in the window have no Webull stock file for all three tickers and are skipped.

- Sides marked failed at some point in the day: 83 of 84
- Median minute of the first failure: 09:32 ET
- Share of entry-window bars with that side already failed: 89.5%
- Wick rejections: 1101 (26.2 per bot-day)
- Clears (a TARGET exit, or a trail stop closing at/past entry, on a failed side): 21

A side fails on any bar whose wick crosses VWAP while the close does not hold past it. Price sits
on VWAP most of the session, so both sides fail early and only a TARGET exit clears them.
