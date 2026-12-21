import json, os, sys, statistics
import polars as pl
base = sys.argv[1]
GS = ["400","500","600","700","800","900","1000","1200","1500","100000000"]
rows = []
for g in GS:
    d = os.path.join(base, "g"+g)
    s = json.load(open(os.path.join(d, "summary.json")))
    t = s["total"]
    dd = pl.read_csv(os.path.join(d, "daily.csv"))
    day = dd.group_by("day").agg(pl.col("pnl").sum()).sort("day")
    p = day["pnl"].to_list()
    sd = statistics.stdev(p)
    mean = sum(p)/len(p)
    locked = sum(1 for x in p if False)
    rows.append(dict(goal=("none" if g=="100000000" else int(g)), trades=t["trades"], net=t["net_pnl"],
        avg_trade=t["avg_pnl"], win_pct=round(t["win_rate"]*100,1), pf=t["profit_factor"],
        mean_day=round(mean,1), sd_day=round(sd,1),
        t_stat=round(mean/(sd/len(p)**0.5),2), max_dd=t["max_drawdown_daily"],
        pos_days=f'{t["positive_days"]}/{t["days_traded"]}'))
df = pl.DataFrame(rows)
with pl.Config(tbl_rows=20, tbl_cols=20, tbl_width_chars=200):
    print(df)
df.write_csv(os.path.join(base, "sweep.csv"))
