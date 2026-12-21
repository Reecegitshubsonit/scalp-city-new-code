import sys, os
import polars as pl
base=sys.argv[1]
print(f"{'goal':>6} {'trades':>7} {'net $0':>9} {'net @0.65':>10}")
for g in ["600","700","800","900","1000","100000000"]:
    t=pl.read_csv(os.path.join(base,"g"+g,"trades.csv")).filter(pl.col("pnl").is_not_null())
    fee=(t["qty"]*2*0.65).sum()
    print(f"{('none' if g.startswith('1000000') else g):>6} {t.height:>7} {t['pnl'].sum():>9.0f} {t['pnl'].sum()-fee:>10.0f}")
