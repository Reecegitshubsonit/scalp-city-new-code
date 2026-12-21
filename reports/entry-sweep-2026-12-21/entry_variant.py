"""Run one entry variant through replay_harness, patching BOT_SPECS where Settings cannot reach."""
import sys, os, dataclasses
sys.path.insert(0, os.path.join(os.getcwd(), "backtest"))
sys.path.insert(0, os.getcwd())
from datetime import time
import scalpcity.engine as eng
from scalpcity.config import BOT_SPECS, BotSpec
import replay_harness

variant = sys.argv[1]
rest = sys.argv[2:]

def spec(key, **kw):
    return dataclasses.replace(BOT_SPECS[key], **kw)

patches = {
    "base": {},
    "late1159": {k: spec(k, last_entry=time(11, 59)) for k in BOT_SPECS},
    "late1500": {k: spec(k, last_entry=time(15, 0)) for k in BOT_SPECS},
    "early1029": {k: spec(k, last_entry=time(10, 29)) for k in BOT_SPECS},
    "own_all": {"vwap": spec("vwap", side="own"), "range": spec("range", side="own")},
    "trend_ema50": {"ema50": spec("ema50", side="trend")},
    "chop_all": {"ema50": spec("ema50", chop_filter=True), "range": spec("range", chop_filter=True)},
    "chop_off": {"vwap": spec("vwap", chop_filter=False)},
    "range_start_0935": {"range": spec("range", arm=time(9, 35), start=time(9, 40))},
    "range_start_1000": {"range": spec("range", arm=time(9, 55), start=time(10, 0))},
}
if variant not in patches:
    raise SystemExit(f"unknown variant {variant}")
specs = dict(BOT_SPECS)
specs.update(patches[variant])
eng.BOT_SPECS = specs
replay_harness.main(rest)
