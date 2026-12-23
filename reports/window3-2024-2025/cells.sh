cd ~/scalp-city-ema5
PY=~/scalp-city/.venv/bin/python
run () { n=$1; shift; o=reports/window3-2024-2025/$n; mkdir -p $o
  [ -f $o/summary.json ] && return
  $PY backtest/replay_harness.py --start 2024-11-15 --end 2025-11-14 --slippage 0.01 --fee 0.0 \
    --set daily_loss=100000000 daily_goal=100000000 "$@" \
    --data-dir reports/window3-2024-2025/data --cache-dir ~/scalp-city/data/cache --out $o > $o/run.out 2>&1
  echo "$n $($PY -c "
import json;t=json.load(open('$o/summary.json'))['total'];print(t['trades'],t['net_pnl'],round(100*t['win_rate'],1),t['profit_factor'])")"
}
run s0.7_t1.75 stop_atr=0.7 target_atr=1.75
run s0.6_t1.5 stop_atr=0.6 target_atr=1.5
run cool0 cooldown_s=0
run confirm2 entry_confirm_bars=2
echo CELLSDONE
