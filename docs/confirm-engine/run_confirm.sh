#!/usr/bin/env bash
# Confirm engine: Scalp City new code (the localhost 5175 code) with Settings.entry_confirm_bars = 1,
# so it enters one closed 1-minute bar after the trigger. Real Webull sandbox orders, on its own paper
# account DEA73GHB (MARGIN, the same type as the 5175 engine's DEA43J63) so it never shares an account
# with another engine.
cd ~/scalp-city-confirm || exit 1
export WEBULL_PAPER_ACCOUNT_NUMBER=DEA73GHB
exec ~/scalp-city/.venv/bin/python scripts/run_live.py --port 8012 --logdir logs-confirm --webull-dir data/webull-confirm --daily-loss 1000000
