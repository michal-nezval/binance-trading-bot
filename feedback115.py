"""Learn the bias of positive leaders with one full day of embargo and equal day weights."""
import csv
import json
import numpy as np
from shadow115 import ROOT,SPEC,EARLY,START,DAYS,control,version,r,h,s,w,a,d,m,o,K

PRIMARY="feedback"
BASE=r.PRIMARY
ARMS=(PRIMARY,BASE)


def load():
    path=ROOT/"early.npz"
    info=a.ready94.load(ROOT/"fit.json")
    m.check(info["code"]==version() and info["signals"]==m.digest(path),"Wrong warmup inputs")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==EARLY and tuple(z["assets"])==m.ASSETS
                and z["ev"].shape==(len(EARLY),K,d.W),"Wrong early clock")
        return z["ev"]


def leaders(ev,net):
    """Return one row per day. Equal scores retain the original asset order."""
    m.check(ev.shape==net.shape and ev.ndim==3 and np.isfinite(ev).all() and np.isfinite(net).all(),
            "Invalid shadow observations")
    best=ev.max(-1)
    actual=np.take_along_axis(net,ev.argmax(-1)[...,None],axis=-1)[...,0]
    valid=best>0
    count=valid.sum(1)
    def average(values):
        return np.where(valid,values,0.).sum(1)/np.maximum(count,1)
    return count,average(best),average(actual)


def schedule(count,error):
    """Past outcomes from day i-2 are the last ones read for the start of day i."""
    m.check(count.shape==error.shape and error.ndim==1,"Invalid history")
    used=np.zeros(len(count),int)
    penalty=np.zeros(len(count))
    total=0.
    n=0
    for i in range(len(count)):
        if i>=2 and count[i-2]>0:
            total+=float(error[i-2])
            n+=1
        used[i]=n
        penalty[i]=max(0.,total/(n+SPEC["prior_days"]))
    return used,penalty


def adjust(x,penalty):
    m.check(x.shape[0]==len(penalty) and (penalty>=0).all(),"Bad correction")
    z=x.copy()
    z[...,4]-=penalty[:,None,None]
    return z


def measure(count,forecast,actual,penalty):
    active=count>0
    raw=forecast-actual
    corrected=raw-penalty
    gain=np.where(active,raw**2-corrected**2,0.)
    # Sum gains over calendar days. Zero-event resamples are neutral.
    bound=s.sim.perf.bootstrap(gain,np.zeros_like(gain))["vs_cash"]
    def mse(x):
        return float(np.mean(x[active]**2)) if active.any() else None
    return dict(days=int(active.sum()),signals=int(count.sum()),original_mse=mse(raw),
                adjusted_mse=mse(corrected),sum_gain=bound)


def inputs():
    old,ref=control()
    early=load()
    y=w.labels()[START:]
    n=len(early)
    count,p,t=leaders(np.concatenate((early,old[...,4])),y)
    used,penalty=schedule(count,p-t)
    dates=EARLY+DAYS
    m.check(dates==a.DAYS[START:] and len(count)==len(dates),"Incomplete clock")
    rows=[]
    for i,day in enumerate(dates):
        rows.append((day,dates[i-2] if i>=2 else "",used[i],penalty[i],count[i],p[i],t[i]))
    m.save_csv(ROOT/"feedback.csv","day available_through past_active penalty signals forecast actual",rows)
    stats=dict(warmup=measure(count[:n],p[:n],t[:n],penalty[:n]),
               test=measure(count[n:],p[n:],t[n:],penalty[n:]),
               start_penalty=float(penalty[n]),end_penalty=float(penalty[-1]),
               start_support=int(used[n]),end_support=int(used[-1]))
    return {PRIMARY:adjust(old,penalty[n:]),BASE:old},y[n:],stats,ref


def matched(orders,z,y):
    idx=tuple(np.array([(DAYS.index(t),minute//o.f.STEP,m.ASSETS.index(asset))
                        for t,minute,asset,*_ in orders]).T)
    net=y[idx]
    raw=z[BASE][idx][:,4]
    adjusted=z[PRIMARY][idx][:,4]
    accepted=adjusted>0
    result=r.random_subsets([row[0][:7] for row in orders],accepted,net)
    result.update(raw_sum=float(raw.sum()),adjusted_sum=float(adjusted.sum()),
                  raw_mse=float(np.mean((raw-net)**2)),adjusted_mse=float(np.mean((adjusted-net)**2)),
                  retained_ev=float(adjusted[accepted].sum()))
    return result


def replay(z,omit=None):
    slots=dict(zip(s.ARMS,ARMS,strict=True))
    data={slot:z[name] for slot,name in slots.items()}
    skip=None if omit is None else {(slot,sc):omit[name,sc] for slot,name in slots.items()
                                     for sc in o.SCENARIOS}
    accounts=s.replay(data,skip)
    return {(slots[k],sc):v for (k,sc),v in accounts.items()}


def run():
    z,y,stats,ref=inputs()
    main=replay(z)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(z,skip)
    subset=matched(main[BASE,"normal"].orders,z,y)
    passed=stats["test"]["sum_gain"]["low"]>0
    scenarios={}
    orders=[]
    daily=[]
    with (h.ROOT/"orders.csv").open(newline="") as src:
        original=[row for row in csv.DictReader(src) if row["arm"]==BASE]
    for sc in o.SCENARIOS:
        bound=s.sim.perf.bootstrap(*(list(main[k,sc].daily.values()) for k in ARMS))
        bound["vs_downside"]=bound.pop("vs_price")
        arms={}
        for arm in ARMS:
            report=dict(omitted=skip[arm,sc])
            for name,group in (("normal_days",main),("ex3",alt)):
                acc=group[arm,sc]
                summary=acc.summary()
                if arm==BASE:
                    expected=ref["scenarios"][sc]["arms"][arm][name]
                    m.check(all(expected[k]==v for k,v in summary.items()),"Baseline changed")
                    rows=[v for v in original if v["scenario"]==sc and v["sample"]==name]
                    for row,tx in zip(rows,acc.orders,strict=True):
                        m.check((row["day"],int(row["minute"]),row["asset"])==tx[:3] and
                                float(row["net"])==tx[-1] and float(row["ev"])==tx[3],"Order changed")
                else:
                    passed=passed and summary["active_days"]>=30 and summary["net"]>0 and not (
                        summary["halt"] or summary["residual"])
                report[name]=summary
                orders.extend((sc,arm,name,*row) for row in acc.orders)
                daily.extend((sc,arm,name,day,v) for day,v in acc.daily.items())
            arms[arm]=report
        if sc=="normal":
            passed=passed and all(b["low"]>0 for b in bound.values())
        scenarios[sc]=dict(bounds=bound,arms=arms)
    m.save_csv(ROOT/"orders.csv","scenario arm sample day minute asset ev p_large_win prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","scenario arm sample day net",daily)
    files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","feedback.csv","fit.json")}
    result=dict(passed=bool(passed),stats=stats,scenarios=scenarios,matched=subset,
                files=files,code=m.digest(m.BASE/"feedback115.py"))
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(stats,subset,scenarios["normal"]["arms"][PRIMARY]["normal_days"])


if __name__=="__main__":
    m.lower_priority()
    run()
