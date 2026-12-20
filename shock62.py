"""Causal common-market episodes and minute BTC execution for the two spot quotes."""
from pathlib import Path
import json
import numpy as np
from minute61 import (ASSETS,QUOTES,DATES,DAY,END,LIMIT,OUT as PREVIOUS,PLAN,MinuteAccount,
                      SUMMARY,TRADE,stamp,utc,digest,verify,load,months,save_csv,read,atomic,
                      lower_priority,check,compare)
from attribution44 import intervals

OUT = Path("reports/shock62")
RULES = json.loads(Path("plan62.json").read_text())
METHODS = ("drop","rebound","rise")
BTC = ASSETS.index("BTC")


def market(prefix,day):
    if prefix.shape!=(6,len(ASSETS),4) or day.shape!=(1440,len(ASSETS),4):
        raise ValueError("Invalid minute grid")
    data = np.concatenate((prefix,day[:LIMIT-1]))
    px = data[:,:,3]
    check(np.isfinite(data).all() and (px>0).all(),"Missing minutes")
    good = ((data[:,:,1]+data[:,:,2])>0).all(1)
    valid = good[5:]&good[4:-1]&good[:-5]
    five = px[5:]/px[:-5]-1.
    one = px[5:]/px[4:-1]-1.
    return (valid,np.median(five,axis=1),(five<0).sum(1),(five>0).sum(1),
            (one>0).sum(1),np.median(one,axis=1))


def episodes(valid,median,down,up,advance,one):
    threshold,q = RULES["drop"],RULES["quorum"]
    result = {k:[] for k in METHODS}
    falling,rising,confirmed = None,False,False
    for i,ok in enumerate(valid):
        if not ok:
            falling,rising,confirmed = None,False,False
            continue
        if falling is not None:
            if not confirmed and advance[i]>=q:
                result["rebound"].append((i,falling))
                confirmed = True
            if median[i]>=0:
                falling = None
        if median[i]<=0:
            rising = False
        if falling is None and median[i]<=-threshold and down[i]>=q:
            falling,confirmed = i,False
            result["drop"].append((i,i))
        if not rising and median[i]>=threshold and up[i]>=q:
            rising = True
            result["rise"].append((i,i))
    return result


def recent(indices,n):
    flag = np.zeros(n,dtype=bool)
    for i,_ in indices:
        flag[i:i+15] = True
    return flag


def build(meta):
    with load(meta,"USDT","2024-12") as data:
        prefix = data["day"][-1,-6:]
    events,history,rows = {},[],[]
    for m in months("2025-01",END):
        with load(meta,"USDT",m) as data:
            panel = data["day"]
        for d,day in enumerate(panel):
            now = stamp(m+"-01")+d*DAY
            check(now==DATES[len(history)],"Wrong calendar")
            inputs = market(prefix,day)
            valid,median,down,up,advance,one = inputs
            result = episodes(*inputs)
            history.append(np.stack((valid,recent(result["drop"],LIMIT),recent(result["rise"],LIMIT)),axis=-1))
            for name,group in result.items():
                events[name,now] = [(i,BTC,float(abs(median[j])*10000)) for i,j in group]
                for i,j in group:
                    rows.append([name,utc(now+i*60000),utc(now+j*60000),i-j,median[j]*10000,
                                 median[i]*10000,one[i]*10000,down[j],up[j],advance[i]])
            prefix = day[-6:]
    check(len(history)==len(DATES),"Incomplete panel")
    save_csv(OUT/"signals.csv","method decision onset wait_minutes onset_bp current_bp last_bp down up advancing",rows)
    return events,np.stack(history)


def overlap(history):
    check(digest(PREVIOUS/"trades.csv")==RULES["reference"],"Changed model 61")
    background = history.reshape(-1,3)
    result = []
    def count(name,z,gains):
        both = z[:,1]&z[:,2]
        for label,mask in (("all",np.ones(len(z),bool)),("drop_only",z[:,1]&~both),
                           ("rise_only",z[:,2]&~both),("both",both),("neither",~z[:,1]&~z[:,2])):
            result.append([name,label,int(mask.sum()),int((z[:,0]&mask).sum()),gains[mask].sum() if gains is not None else None])
    count("minutes",background,None)
    for name in ("events","trades"):
        rows = [r for r in read(name+".csv",PREVIOUS) if r["quote"]=="USDC" and r.get("scenario","normal")=="normal"]
        times = [r["decision"] for r in rows]
        d = [(stamp(t[:10])-int(DATES[0]))//DAY for t in times]
        i = [int(t[11:13])*60+int(t[14:]) for t in times]
        count(name,history[d,i],np.array([float(r["net"]) for r in rows]) if name=="trades" else None)
    save_csv(OUT/"overlap.csv","sample recent count valid net61",result)


def replay(meta,methods,events,out):
    keys = [(name,q,s) for name in methods for q in QUOTES for s in PLAN["scenarios"]]
    accounts = {k:MinuteAccount(*k[1:]) for k in keys}
    def run(target):
        for quote in QUOTES:
            group = [k for k in keys if k[1]==quote]
            for m in months("2025-01",END):
                with load(meta,quote,m) as data:
                    panel = data["day"]
                for d,day in enumerate(panel):
                    now = stamp(m+"-01")+d*DAY
                    for k in group:
                        target[k].day(now,events[k[0],now],day)
    run(accounts)
    without = {k:MinuteAccount(*k[1:],sorted(a.days,key=a.days.get,reverse=True)[:3]) for k,a in accounts.items()}
    run(without)
    summary = [[k[0],*a.summary(without[k])] for k,a in accounts.items()]
    save_csv(out/"simulation.csv","method "+SUMMARY,summary)
    save_csv(out/"trades.csv","method "+TRADE.replace("forecast_bp","onset_size_bp"),
             ([k[0],*r] for k,a in accounts.items() for r in a.trades))
    save_csv(out/"days.csv","method quote scenario day net replay_ex3",
             ([*k,utc(d)[:10],v,without[k].days[d]] for k,a in accounts.items() for d,v in a.days.items()))
    for r in summary:
        if r[1:3]==["USDC","normal"]:
            print(r,flush=True)
    return accounts,{name:all(bool(r[-1]) for r in summary if r[0]==name) for name in methods}


def bounds(accounts,methods,comparisons,out):
    stats = []
    for q in QUOTES:
        daily = {name:np.array([accounts[name,q,"normal"].days[d] for d in DATES]) for name in methods}
        for label,a,b in comparisons:
            daily[label] = daily[a]-daily[b]
        _,ci,n = intervals(np.column_stack((np.ones(len(DATES)),*daily.values())))
        for j,(label,net) in enumerate(daily.items()):
            stats.append([q,label,net.sum(),*(ci[:,j]*len(DATES)),n])
    save_csv(out/"intervals.csv","quote sample net lo hi draws",stats)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = verify()
    events,history = build(meta)
    overlap(history)
    accounts,passed = replay(meta,METHODS,events,OUT)
    bounds(accounts,METHODS,[("wait_minus_drop","rebound","drop"),("drop_minus_rise","drop","rise")],OUT)
    atomic(OUT/"result.json",json.dumps(dict(spec=RULES,passed=passed,valid=int(history[...,0].sum()),
        code=digest(Path(__file__)),engine=digest(Path("minute61.py")),signals=digest(OUT/"signals.csv"),
        trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
