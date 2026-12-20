"""First adverse price event. Features consume only the completed minute prefix."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from examples51 import (CACHE as BASE,MONTHS,SWITCH,raw_month,permitted,ASSETS,PLAN,TICKET,LAST,
                        digest,digest_raw,lower_priority,atomic,save_csv,DAY,stamp,utc)
from intraday40 import rates,execute
from verify40 import check

OUT = Path("reports/exit57")
CACHE = Path("data/exit57")
SPEC = json.loads(Path("plan57.json").read_text())
NAMES = ("asset","usdc","age","paid_share","remaining","move","peak","trough","variation",
         "minute_move","five_move","btc_move","btc_five","breadth5","prior15","prior_vol","midnight",
         "buy1","turnover1","buy5","turnover5","empty5","vs_vwap5")


def sources():
    return {str(p):digest(p) for p in (Path("exit57.py"),Path("plan57.json"),Path("intraday40.py"),
            Path("examples51.py"),BASE/"manifest.json")}


def buy(day,a,i,budget,scenario):
    delay,share,buy_factor,_ = rates(scenario)
    first = i*15+delay
    px,vol = day[first,a,:2]
    paid = min(budget,vol*share*buy_factor)
    if paid<=0 or budget<PLAN["minimum_submitted"]:
        return None
    return first,px,paid,paid/(px*buy_factor)


def alert(day,a,i,px):
    close = day[:,a,3]
    for t in range(i*15+5,LAST*15+1,5):
        j = t-1
        if t%15==0 and (t==LAST*15 or close[j]<=px*(1-PLAN["stop"]) or
                (t>=i*15+45 and close[j]<close[j-15]<close[j-30])):
            return None
        if close[j]<=px*(1-SPEC["drop"]):
            return t
    return None


def features(prefix,a,i,entry,usdc):
    t = len(prefix)
    first,price,paid,_ = entry
    start = i*15
    if not start<=first<t-1 or t%5 or t<start+5:
        raise ValueError("Invalid clock")
    close = prefix[:,:,3]
    path = close[first:,a]
    end = path[-1]
    # At midnight the previous close is not in this prefix. Mark the shorter window.
    curr = close[-1]
    prior = close[max(t-6,0)]
    prev = close[start-15:start,a] if start else None
    rows = prefix[-5:,a]
    buys,sells = rows[:,1],rows[:,2]
    total = buys+sells
    value = total.sum()
    return (a,int(usdc),t-first,paid/TICKET,1440-t,end/price-1,path.max()/price-1,path.min()/price-1,
            np.abs(np.diff(path)).sum()/price,end/path[-2]-1,end/prior[a]-1,curr[0]/close[first,0]-1,
            curr[0]/prior[0]-1,(curr>prior).mean(),prev[-1]/prev[0]-1 if start else 0.,
            (prev.max()-prev.min())/prev[-1] if start else 0.,int(not start),
            buys[-1]/total[-1] if total[-1] else .5,np.log1p(total[-1]),
            buys.sum()/value if value else .5,np.log1p(value),(total==0).mean(),
            end*(total/rows[:,0]).sum()/value-1 if value else 0.)


def liquidate(day,a,entry,t,scenario,mark=False):
    first,_,paid,qty = entry
    delay,share,_,sell = rates(scenario)
    sale = t+delay
    path = list(qty*day[first:sale,a,3]*sell-paid) if mark else None
    left,value = qty,0.
    for j in range(sale,len(day)):
        px,_,turnover,close = day[j,a]
        take = min(left,share*turnover/px)
        value += take*px
        left -= take
        if mark:
            path.append((value+left*close)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    net = value*sell-paid
    if mark:
        path[-1] = net
    return first,j,"early",paid,qty,left,value,net,path


def order(day,a,i,budget,scenario="normal",mark=False,*,usdc,model=None,log=None):
    entry = buy(day,a,i,budget,scenario)
    if entry is None:
        return None
    t = alert(day,a,i,entry[1])
    if t is not None:
        x = features(day[:t],a,i,entry,usdc)
        pred = None if model is None else float(model.predict(np.asarray([x],dtype=np.float32),num_threads=1)[0])
        if pred is not None and not np.isfinite(pred):
            raise ValueError("Invalid exit prediction")
        if log is not None:
            log.append((t,pred))
        if pred is None or pred>0:
            return liquidate(day,a,entry,t,scenario,mark)
    return execute(day,a,i,budget,scenario,mark)


def build(job):
    m,source = job
    panel,_,_ = raw_month(m)
    check(digest_raw(panel)==source["source"],"Changed archived minutes")
    archive = BASE/(m+".npz")
    check(digest(archive)==source["sha"],"Changed labels")
    with np.load(archive,allow_pickle=False) as data:
        dates,old,paid,res = (data[key] for key in ("t","net","paid","residual"))
    valid = permitted(dates)
    x,events = [],[]
    for d,i,a in np.argwhere(valid[:,None,None]&(paid>0)):
        day = panel[d]
        entry = buy(day,a,i,TICKET,"normal")
        check(entry is not None and entry[2]==paid[d,i,a],"Changed entry")
        t = alert(day,a,i,entry[1])
        if t is None:
            continue
        x.append(features(day[:t],a,i,entry,m>=SWITCH))
        new = liquidate(day,a,entry,t,"normal")
        events.append((dates[d],i,a,t,old[d,i,a],10000*new[7]/TICKET,res[d,i,a],new[5]>0))
    path = CACHE/(m+".npz")
    with path.with_suffix(".part").open("wb") as file:
        np.savez(file,x=np.asarray(x,dtype=np.float32),events=np.asarray(events,dtype=np.float64))
    path.with_suffix(".part").replace(path)
    return m,len(x),digest(path)


def main():
    lower_priority()
    before = sources()
    files = json.loads((BASE/"manifest.json").read_text())["files"]
    CACHE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    records = {}
    with ProcessPoolExecutor(4,initializer=lower_priority) as pool:
        for m,n,sha in pool.map(build,[(m,files[m]) for m in MONTHS]):
            records[m] = dict(events=n,sha=sha)
            print(m,n,flush=True)
    check(before==sources(),"Changed sources during build")
    atomic(CACHE/"manifest.json",json.dumps(dict(files=records,fields=NAMES,sources=before),indent=2))


if __name__=="__main__":
    main()
