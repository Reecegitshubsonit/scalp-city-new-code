#!/usr/bin/env bash
# Confirm engine: Scalp City new code with Settings.entry_confirm_bars = 1 (enter one bar after the trigger).
# MODELED fills, no broker orders: it places nothing, so it needs no paper account of its own and cannot
# interfere with the V2 engine (8010) or the Scalp City engine (8011).
cd ~/scalp-city-confirm || exit 1
export WEBULL_PAPER_ACCOUNT_NUMBER=DEA43J63
exec ~/scalp-city/.venv/bin/python scripts/run_live.py --modeled --port 8012 --logdir logs-confirm --webull-dir data/webull-confirm --daily-loss 1000000
