import sys, statistics, os
import polars as pl
base=sys.argv[1]
def day(g):
    d=pl.read_csv(os.path.join(base,"g"+g,"daily.csv")).group_by("day").agg(pl.col("pnl").sum()).sort("day")
    return d["day"].to_list(), d["pnl"].to_list()
d0,b=day("600")
print(f"{'vs 600':>10} {'n diff days':>12} {'net diff':>10} {'mean/day':>9} {'sd':>8} {'t':>6}")
for g in ["400","500","700","800","900","1000","1200","1500","100000000"]:
    d1,x=day(g)
    assert d1==d0
    diff=[a-c for a,c in zip(x,b)]
    nz=[v for v in diff if v!=0]
    sd=statistics.stdev(diff) if len(diff)>1 else 0
    m=sum(diff)/len(diff)
    t=m/(sd/len(diff)**0.5) if sd else 0
    print(f"{('none' if g.startswith('1000000') else g):>10} {len(nz):>12} {sum(diff):>10.0f} {m:>9.1f} {sd:>8.1f} {t:>6.2f}")
# how often goal binds: bot-days reaching each level in the no-lock run
nl=pl.read_csv(os.path.join(base,"g100000000","daily.csv"))
tot=nl.height
print("\nbot-days in no-lock run reaching level (of %d bot-days, %d days x 9 bots):" % (tot, tot//9))
for lvl in [400,600,800,1000,1500]:
    n=nl.filter(pl.col("pnl")>=lvl).height
    print(f"  >= ${lvl}: {n} bot-days ({100*n/tot:.1f}%)")
