"""Live paper run: Webull sandbox feed + paper orders + API server on http://127.0.0.1:8000
Start before 9:30 ET on a trading day, in a 3.11 venv:  .venv/bin/python scripts/run_live.py
"""
import os
import sys
import threading
import time
from datetime import datetime

import uvicorn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scalpcity.broker import ModeledBroker
from scalpcity.config import TICKERS, Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.guard import SANDBOX_HOST, assert_paper_only
from scalpcity.history import BarStore
from scalpcity.live import LiveFeed, LiveQuoteSource, market_open
from scalpcity.recorder import Recorder
from scalpcity.server import create_app
from scalpcity.types import ET
from scalpcity.webull_broker import WebullPaperBroker
from scalpcity.webull_client import WebullClient


def load_env(path=".env"):
    for raw in open(path):
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--modeled", action="store_true", help="no broker orders: fills are modeled from live bid/ask")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--logdir", default="logs")
    ap.add_argument("--webull-dir", default="data/webull", help="recorded Webull bars, option snapshots and end-of-day bars per day; served by /history?day=")
    ap.add_argument("--daily-loss", type=float, default=Settings.daily_loss, help="ENGINE-WIDE realized loss cap for the day, all bots summed (dollars); entries whose est. stop loss exceeds the room left are skipped")
    ap.add_argument("--daily-goal", type=float, default=Settings.daily_goal, help="per-bot profit that locks the bot for the day (dollars)")
    args = ap.parse_args()
    load_env()
    client = WebullClient.from_env(os.environ)
    account = assert_paper_only(os.environ, SANDBOX_HOST, client.accounts())
    settings, log = Settings(daily_loss=args.daily_loss, daily_goal=args.daily_goal), EventLog(args.logdir, "live")
    broker = ModeledBroker() if args.modeled else WebullPaperBroker(client, account["account_id"], fallback=ModeledBroker())
    engine = Engine(settings, log, broker, LiveQuoteSource(client))
    feed = LiveFeed(client, TICKERS, lambda: datetime.now(ET))
    store = BarStore()

    def begin_day(day):
        prior, todays = feed.startup(day)
        store.clear()
        store.extend(todays)   # candles for the dashboard's /history
        engine.start_session(day, prior)
        engine.catch_up(todays)   # a mid-session start still gets the real VWAP and opening range
        engine.recover(log.read(day))   # and its day P&L, cooldowns and open positions from the event log

    today = datetime.now(ET).date()
    begin_day(today)
    # full market picture of the day, all from Webull; background priority, so engine calls always go first
    recorder = Recorder(client, args.webull_dir, events_fn=log.read,
                        held_fn=lambda: [b.position.contract for b in engine.bots if b.position is not None and b.position.contract])
    recorder.start()
    app = create_app(log, lambda: datetime.now(ET).date(), engine.set_paused, [b.bot_id for b in engine.bots], history_fn=store.get, webull_dir=args.webull_dir)
    threading.Thread(target=uvicorn.run, args=(app,), kwargs=dict(host="127.0.0.1", port=args.port, log_level="warning"), daemon=True).start()
    print(f"Live paper run ({'MODELED fills, no broker orders' if args.modeled else 'Webull sandbox orders'}). Dashboard: http://127.0.0.1:{args.port}   Ctrl+C to stop.", flush=True)
    quote_wall: dict[str, datetime] = {}
    while True:
        try:
            now = datetime.now(ET)
            if now.date() != today:
                # Long-running engine: start the new trading day (indicators, bot P&L and locks) without a restart.
                if any(b.position is not None for b in engine.bots):
                    print(f"Day rollover to {now.date()} held: a bot still has an open position.", flush=True)
                else:
                    feed.last_ts.clear()
                    feed.last_bar_wall.clear()
                    quote_wall.clear()
                    begin_day(now.date())   # a failed fetch raises before today moves, so the next poll retries
                    today = now.date()
                    print(f"New trading day {today}: session reset.", flush=True)
            if market_open(now):
                for bar in feed.poll():
                    store.add(bar)
                    recorder.on_bar(bar)
                    engine.on_bar(bar)
                for bot in engine.bots:
                    if bot.position is not None and bot.position.contract:
                        try:
                            if client.option_quote(bot.position.contract):
                                quote_wall[bot.bot_id] = now
                        except Exception:   # a freshness probe must not abort the poll before check_stale runs;
                            pass            # a quote it cannot fetch simply leaves the wall clock where it was
            engine.check_stale(now, feed.last_bar_wall, quote_wall)
        except Exception:   # one bad poll must not kill the run; the traceback is printed and the loop continues
            import traceback
            traceback.print_exc()
        time.sleep(5)


if __name__ == "__main__":
    main()
