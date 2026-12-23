"""A failure on the way to the broker must never leave a bot stuck in EXITING.

Four live sessions lost a 10-contract position this way (2026-11-11, 2026-11-17, 2026-12-03, 2026-12-14): the
option quote raised HTTP 429, the bot had already set pending="exit", and nothing clears pending, so the bot
stopped managing, stopped exiting and held the position to the end of the log. The engine's EXIT_RETRY path
existed the whole time; a raising quote source jumped straight over it.
"""
from datetime import datetime

import pytest

from scalpcity.broker import ModeledBroker
from scalpcity.bot import State
from scalpcity.config import Settings
from scalpcity.engine import Engine
from scalpcity.events import EventLog
from scalpcity.live import LiveQuoteSource
from scalpcity.types import ET, Bar, Quote

from tests.test_recover import DAY, OPEN

CONTRACT = "SPY261012P00776000"
STOPPED_OUT = 777.00   # above the 776.60 stop of the recovered 10-lot put position


class Throttled:
    """A quote source that raises like Webull does once its own retries are spent."""

    def __init__(self, raising: bool = True):
        self.raising, self.calls = raising, 0

    def get(self, contract, ts):
        self.calls += 1
        if self.raising:
            raise RuntimeError("HTTP Status: 429, Code: TOO_MANY_REQUESTS")
        return Quote(contract, ts, 2.00, 2.10)


def holding_engine(tmp_path, quotes):
    e = Engine(Settings(), EventLog(str(tmp_path), "live"), ModeledBroker(), quotes)
    e.start_session(DAY, {})
    e.recover(OPEN)   # SPY-VWAP holds 10 puts bought at 1.96, entry 776.20, stop 776.60
    return e


def bar(close, minute):
    return Bar("SPY", datetime(2026, 10, 9, 10, minute, tzinfo=ET), close, close, close, close, 1000)


def events(e, kind):
    return [ev for ev in e.log.read(DAY) if ev["bot"] == "SPY-VWAP" and ev["kind"] == kind]


def test_a_raising_quote_leaves_the_bot_managing_and_retries_the_exit(tmp_path):
    quotes = Throttled()
    e = holding_engine(tmp_path, quotes)
    bot = e.by_id["SPY-VWAP"]

    e.on_bar(bar(STOPPED_OUT, 0))   # stop breached: the bot decides to exit and the quote fetch fails
    assert bot.pending is None, "pending must be released, or the bot never manages or exits again"
    assert bot.state is State.MANAGING
    assert bot.position is not None, "the position is still open: nothing was sold"
    assert bot.exit_reason == "STOP", "the exit decision must survive, so the next bar retries it"
    rejected = events(e, "order_rejected")
    assert [r["reason_code"] for r in rejected] == ["NO_QUOTE"]
    assert not events(e, "order_sent"), "no order may be sent without a quote"

    quotes.raising = False          # the throttle clears
    e.on_bar(bar(STOPPED_OUT, 1))   # the retry gets its quote and the position closes
    assert bot.position is None and bot.pending is None
    assert [f["reason_code"] for f in events(e, "fill")] == ["EXIT_FILL"]
    assert len(events(e, "trade_closed")) == 1


def test_the_retry_keeps_running_for_as_long_as_the_feed_is_down(tmp_path):
    quotes = Throttled()
    e = holding_engine(tmp_path, quotes)
    bot = e.by_id["SPY-VWAP"]
    for minute in range(6):
        e.on_bar(bar(STOPPED_OUT, minute))
        assert bot.pending is None and bot.position is not None
    assert len(events(e, "order_rejected")) == 6, "every bar must try again, not give up"
    assert quotes.calls == 6


def test_a_fault_after_the_order_reaches_the_broker_is_not_retried(tmp_path):
    """on_fill and the event log run after the broker has filled. Clearing pending there would sell twice."""
    quotes = Throttled(raising=False)
    e = holding_engine(tmp_path, quotes)
    bot = e.by_id["SPY-VWAP"]
    broken = e.log.append

    def fail_once(*args, **kwargs):
        if kwargs.get("reason_code") == "EXIT_FILL" or (len(args) > 5 and args[5] == "EXIT_FILL"):
            raise RuntimeError("log write failed after the fill")
        return broken(*args, **kwargs)

    e.log.append = fail_once
    with pytest.raises(RuntimeError):
        e.on_bar(bar(STOPPED_OUT, 0))
    assert e._sent is True, "the guard must see that an order went out and re-raise instead of retrying"
    assert bot.position is None and bot.pending is None, "the fill was applied, so the raise came after the sale"
    assert bot.exit_reason is None, "a cleared exit reason cannot re-fire a second SELL_CLOSE next bar"


def test_live_quote_source_returns_none_and_records_why(tmp_path):
    class Raising:
        def option_quote(self, contract):
            raise RuntimeError("HTTP Status: 429, Code: TOO_MANY_REQUESTS")

    source = LiveQuoteSource(Raising())
    assert source.get(CONTRACT, datetime(2026, 10, 9, 10, 0, tzinfo=ET)) is None
    assert "429" in source.last_error and "RuntimeError" in source.last_error


def test_the_no_quote_event_names_the_cause(tmp_path):
    class Raising:
        def option_quote(self, contract):
            raise RuntimeError("HTTP Status: 429, Code: TOO_MANY_REQUESTS")

    e = holding_engine(tmp_path, LiveQuoteSource(Raising()))
    e.on_bar(bar(STOPPED_OUT, 0))
    rejected = events(e, "order_rejected")[-1]
    assert rejected["reason_code"] == "NO_QUOTE"
    assert "429" in rejected["quote_error"] and "429" in rejected["reason_text"]
