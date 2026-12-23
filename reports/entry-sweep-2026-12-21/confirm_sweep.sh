cd ~/scalp-city-ema5
PY=~/scalp-city/.venv/bin/python
for w in 12mo paper; do
  if [ "$w" = "12mo" ]; then rng="--start 2025-11-17 --end 2026-11-13 --data-dir reports/window12mo-data";
  else rng="--start 2026-10-29 --end 2026-12-18 --data-dir reports/windowpaper-data"; fi
  for n in 1 2; do
    o=reports/entry-sweep-2026-12-21/$w/confirm$n
    mkdir -p $o
    [ -f $o/summary.json ] && continue
    $PY backtest/replay_harness.py $rng --slippage 0.01 --fee 0.0 \
      --set daily_loss=100000000 daily_goal=100000000 entry_confirm_bars=$n \
      --cache-dir ~/scalp-city/data/cache --offline --out $o > $o/run.out 2>&1
    echo "$w/confirm$n $($PY -c "
import json;t=json.load(open('$o/summary.json'))['total'];print(t['trades'],t['net_pnl'],round(100*t['win_rate'],1),t['profit_factor'])")"
  done
done
echo CONFIRMDONE
