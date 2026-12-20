"""Distinguish late liquidation from the severe write-off-at-deadline scenario."""
import csv
import math

from exits import Exit, MARKETS
from minute_audit import timestamp, MINUTE
from regime_test import FIRST,LAST
from report import save_csv
from risk_replay import FIELDS, replay
from rotation_data import panel
from rotation_run import load
from staging_replay import inputs, OUT, MODES


def run():
    modes=inputs()
    bars=load(modes,panel(),False)
    rows,late=[],[]
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["basket"],r["mode"]):r for r in csv.DictReader(file)
             if r["period"]=="full" and r["market"]=="thin"}
    for name,(orders,trend) in modes.items():
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        for mode in ("paper","early"):
            rev,up=MODES[mode]
            for grace in (0,1,15):
                override={t:Exit("day",hold=1440,lead=up,grace=grace) for t in trend}
                stats,_,decisions,trades=replay(book,override,"stopped",MARKETS[1],FIRST,LAST,
                                                reversal=Exit("time",lead=rev,grace=grace))
                if not grace and any(not math.isclose(x,float(ref[name,mode][k]),abs_tol=1e-10)
                                     for k,x in zip(FIELDS.split(),stats,strict=True)):
                    raise ValueError("Mismatch with the zero-grace scenario")
                after=0
                for d,r in zip(decisions,trades,strict=True):
                    t=timestamp(d[0])
                    deadline=len(bars[r[0],t])-1
                    if not d[2]:
                        deadline=min(240,deadline)
                    minute=(timestamp(r[2])-t)//MINUTE
                    if minute>=deadline or r[-2]>0:
                        after+=1
                        late.append([name,mode,grace,d[0],r[0],r[2],minute-deadline,r[-2],r[-1]])
                rows.append([name,mode,grace,after,*stats])
                print(name,mode,grace,after,stats[6],*(f"{x:.3%}" for x in stats[3:5]),flush=True)
    save_csv(OUT/"retry.csv","basket mode grace_minutes pending_at_limit "+FIELDS,rows)
    save_csv(OUT/"late.csv","basket mode grace_minutes planned_utc pair last_minute_utc "
             "offset_from_limit_min residual pnl",late)


if __name__=="__main__":
    run()
