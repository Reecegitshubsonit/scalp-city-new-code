cd ~/scalp-city-ema5
S=/tmp/claude-1000/s/497944159014/scratchpad
PY=~/scalp-city/.venv/bin/python
run () { # name window extra_set...
  name=$1; win=$2; shift 2
  if [ "$win" = "12mo" ]; then rng="--start 2025-11-17 --end 2026-11-13 --data-dir $S/data12mo";
  else rng="--start 2026-10-29 --end 2026-12-18 --data-dir $S/dataPaper"; fi
  o=$S/entry/$win/$name
  mkdir -p $(dirname $o)
  [ -f $o/summary.json ] && { echo "skip $win/$name"; return; }
  base_variant=${name%%:*}
  $PY $S/entry_variant.py $base_variant $rng --slippage 0.01 --fee 0.0 \
     --set daily_loss=100000000 daily_goal=100000000 "$@" \
     --cache-dir ~/scalp-city/data/cache --out $o > $o.log 2>&1
  echo "$win/$name $($PY -c "
import json;t=json.load(open('$o/summary.json'))['total'];print(t['trades'],t['net_pnl'],round(100*t['win_rate'],1),t['profit_factor'])" 2>/dev/null)"
}
for w in 12mo paper; do
  run base $w
  run late1159 $w last_entry=11:59 no_entry_from=12:00
  run late1500 $w last_entry=15:00 no_entry_from=15:01
  run early1029 $w last_entry=10:29 no_entry_from=10:30
  run own_all $w
  run trend_ema50 $w
  run chop_all $w
  run chop_off $w
  run range_start_0935 $w
  run range_start_1000 $w
  run base:cool0 $w cooldown_s=0
  run base:cool300 $w cooldown_s=300
  run base:squeeze0 $w squeeze_atr=0.0
  run base:squeeze025 $w squeeze_atr=0.25
  run base:forming0 $w forming_min_charge=0
  run base:forming60 $w forming_min_charge=60
  run base:spread005 $w max_spread_pct=0.05
  run base:spread030 $w max_spread_pct=0.30
done
echo SWEEPDONE
