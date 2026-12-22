"""Identify the closest historical peer, then look for the laggard starting to recover."""
import json
import numpy as np
import breakout100 as bars
import score153 as q
from score153 import TEST,ROOT as PREV,e,m,LOAD

ROOT=m.BASE/"reports/peer155"
COST=float(np.log(q.u.BUY/q.u.SELL))
ARMS=("lag","peer","btc")


def version():
    return dict(q.version(),**{k:m.digest(m.BASE/k) for k in ("peer155.py","plan155.json","breakout100.py",
                "reports/shock153/result.json","reports/shock153/audit.json","reports/market92/verified.json")})


def fit(past):
    m.check(past.shape==(28,288,8,3),"28 days required")
    close=past[:,11::12,:,1]
    active=past[:,11::12,:,2]>0
    delta=np.diff(np.log(close),axis=1).reshape(-1,8)
    ok=(active[:,:-1]&active[:,1:]).reshape(-1,8)
    pairs={}
    for i in range(8):
        for j in range(8):
            if i==j:
                continue
            mask=ok[:,i]&ok[:,j]
            n=int(mask.sum())
            if n<300:
                continue
            x,y=delta[mask,j],delta[mask,i]
            a,b=x-x.mean(),y-y.mean()
            xx,yy=a@a,b@b
            if min(xx,yy)<=0:
                continue
            corr=float(a@b/np.sqrt(xx*yy))
            beta=float(a@b/xx)
            sd=float(np.std(b-beta*a))
            if corr<.7 or sd<=1e-10:
                continue
            if i not in pairs or corr>pairs[i][1]:
                pairs[i]=(j,corr,float(y.mean()-beta*x.mean()),beta,sd,n)
    return pairs


def detect(day,pairs,shock=None):
    # At t=65 minutes, the formation closes are at 00:00 and 01:00 UTC.
    # day[0] is the last close of yesterday, day[13] the 01:05 close.
    t=np.arange(13,min(268,len(day)))
    if shock is not None:
        t=t[t*5<shock]
    if not len(t):
        return None
    hour=np.log(day[t-1,:,1]/day[t-13,:,1])
    last=np.log(day[t,:,1]/day[t-1,:,1])
    active=(day[t-1,:,2]>0)&(day[t-13,:,2]>0)&(day[t,:,2]>=50000.)
    choices=[]
    for i,(j,corr,alpha,beta,sd,n) in pairs.items():
        gap=alpha+beta*hour[:,j]-hour[:,i]
        recovery=last[:,i]-beta*last[:,j]
        left=gap-recovery
        ok=active[:,i]&active[:,j]&(hour[:,j]>0)&(gap>=max(2*sd,4*COST))&(
            last[:,i]>0)&(recovery>=COST)&(left>=2*COST)
        valid=np.flatnonzero(ok)
        if len(valid):
            k=valid[0]
            choices.append((int(t[k])*5,-float(left[k]/sd),i,j,float(gap[k]),float(left[k])))
    if choices:
        minute,_,i,j,gap,left=min(choices)
        return minute,i,j,gap,left
    return None


def run():
    code=version()
    m.check(LOAD(PREV/"audit.json")["source"]==m.digest(PREV/"result.json"),"Invalid common signal")
    events=q.read()
    panel=bars.bars().reshape(len(m.DAYS),288,8,3)
    weights=[]
    entries=[]
    for day in TEST:
        idx=m.DAYS.index(day)
        pairs=fit(panel[idx-28:idx])
        weights.extend((day,m.ASSETS[i],m.ASSETS[j],corr,alpha,beta,sd,n,m.DAYS[idx-28],m.DAYS[idx-1])
                       for i,(j,corr,alpha,beta,sd,n) in pairs.items())
        data=np.vstack((panel[idx-1,-1:],panel[idx]))
        shock=events[day].get(200,(None,))[0]
        signal=detect(data,pairs,shock)
        if signal is None:
            continue
        t,i,j,gap,left=signal
        end=t//5
        m.check(detect(data[:end+1],pairs)==signal and detect(data[:end],pairs) is None,"Future data")
        entries.append((day,t,m.ASSETS[i],m.ASSETS[j],gap,left))
    m.check(code==version(),"Input drift")
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"peers.csv","day asset peer corr alpha beta sd count start last",weights)
    m.save_csv(ROOT/"signals.csv","day minute lag peer gap left",entries)
    info=dict(code=code,days=len(TEST),signals=len(entries),pairs=len(weights),files={
        k:m.digest(ROOT/k) for k in ("peers.csv","signals.csv")})
    m.atomic(ROOT/"input.json",json.dumps(info,indent=2))
    print(len(weights),len(entries),sum(200 not in events[d] for d,*_ in entries))


if __name__=="__main__":
    m.lower_priority()
    run()
