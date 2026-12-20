"""Ex post opportunity totals under fixed causal exits. Never used to forecast."""
from pathlib import Path
import json
import numpy as np
from universe88 import (OUT,CACHE,SPEC,TICKETS,SCENARIOS,ASSETS,DATES,DAY,stamp,utc,digest,atomic,lower_priority,check)
from sizing87 import window,RECENT,save_csv,parent


def optimize(net,end):
    if net.shape!=end.shape or net.ndim!=3 or not np.isfinite(net).all():
        raise ValueError("Invalid daily grid")
    count,n,assets = net.shape
    if np.any((net>0)&(end<15*np.arange(n)[None,:,None])) or np.any(end>=1440):
        raise ValueError("Impossible timing")
    release = np.maximum(1+np.arange(n)[None,:,None],np.minimum(n,end//15+1))
    best = np.zeros((count,n+1))
    decision = np.full((count,n),-1,dtype=int)
    days = np.arange(count)
    for i in reversed(range(n)):
        future = net[:,i,:]+best[days[:,None],release[:,i,:]]
        take = future.max(1)>best[:,i+1]
        decision[take,i] = future[take].argmax(1)
        best[:,i] = np.maximum(future.max(1),best[:,i+1])
    # Independent forward pass. Every arrival is strictly after the last sale.
    prefix = np.zeros_like(best)
    for i in range(n):
        prefix[:,i+1] = np.maximum(prefix[:,i+1],prefix[:,i])
        np.maximum.at(prefix,(days[:,None],release[:,i,:]),prefix[:,i,None]+net[:,i,:])
    np.testing.assert_allclose(best[:,0],prefix[:,-1],atol=1e-8,rtol=0.)
    trades = []
    for d in range(count):
        i = 0
        while i<n:
            a = decision[d,i]
            if a<0:
                i += 1
            else:
                trades.append((d,i,a,int(end[d,i,a]),float(net[d,i,a])))
                i = release[d,i,a]
    return best[:,0],trades


def outcomes():
    meta = json.loads((OUT/"data.json").read_text())
    check(meta["spec"]==SPEC and tuple(meta["assets"])==ASSETS and tuple(meta["scenarios"])==SCENARIOS,"Wrong panel")
    for f,h in meta["sources"].items():
        check(digest(Path(f))==h,"Stale code")
    path = CACHE/"outcomes.npz"
    check(digest(path)==meta["sha"],"Bad data")
    with np.load(path,allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"][-len(DATES):],DATES)
        return tuple(data[k][-len(DATES):] for k in ("net","last","residual"))


def main():
    lower_priority()
    p = parent()["single"]>0
    gains,last,residual = outcomes()
    rows,calendar,schedules = [],[],[]
    for j,ticket in enumerate(TICKETS):
        for case in ("normal","worst"):
            k = SCENARIOS.index("normal")
            if case=="normal":
                net,end,bad = (x[...,j,k] for x in (gains,last,residual))
            else:
                net = gains[...,j,:].min(3)
                end = last[...,j,:].max(3)
                bad = residual[...,j,:].any(3)
            for name,eligible in (("chosen",p),("times",p.any(2,keepdims=True)),
                                  ("days",p.any((1,2),keepdims=True)),("all",True)):
                pnl = np.where(eligible&~bad,net,0.)
                best,orders = optimize(pnl,end)
                count = np.bincount([r[0] for r in orders],minlength=len(DATES))
                one = np.maximum(0.,pnl.max((1,2)))
                head = [ticket,case,name]
                for d,i,a,exit_at,net_value in orders:
                    schedules.append([*head,utc(int(DATES[d]+i*900000)),ASSETS[a],exit_at,net_value])
                for t,v,w,n in zip(DATES,best,one,count):
                    calendar.append([*head,utc(int(t))[:10],v,w,n])
                rows.append([*head,len(orders),int((best>0).sum()),int((one>=3000/365).sum()),
                             best.sum(),best[~RECENT].sum(),best[RECENT].sum(),*window(best)[:2],
                             one.sum(),one[~RECENT].sum(),one[RECENT].sum(),*window(one)[:2]])
                print(*head,len(orders),round(best[~RECENT].sum(),2),round(best[RECENT].sum(),2),round(window(one)[1],2))
    fields = "ticket case scope "
    save_csv(OUT/"summary.csv",fields+"trades active_days target_days net net_2025 net_2026 min365 max365 one one_2025 one_2026 one_min365 one_max365",rows)
    save_csv(OUT/"days.csv",fields+"day net one trades",calendar)
    save_csv(OUT/"hindsight.csv",fields+"decision asset last_minute net",schedules)
    files = ("summary.csv","days.csv","hindsight.csv","data.json")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,files={f:digest(OUT/f) for f in files},
        code=digest(Path(__file__)),proposals=digest(Path("reports/prints81/result.json"))),indent=2))


if __name__=="__main__":
    main()
