"""Independent clock audit and descriptive same-day matched controls for positive slots."""
import csv
import json
import math
import numpy as np
import feedback115 as f
import tape100 as tape
from feedback115 import ROOT,EARLY,START,DAYS,m,w,a,s,d,o,K,SPEC


def contrasts(net,slot,asset):
    """Same decision clock on the remaining assets and same asset on all possible clocks."""
    chosen=net[slot,asset]
    other=(net[slot].sum(1)-chosen)/(net.shape[1]-1)
    other_day=(net.mean(0).sum()-net.mean(0)[asset])/(net.shape[1]-1)
    same=net.mean(0)[asset]
    return np.array([chosen.mean(),same.mean(),other.mean(),other_day.mean()])


def returns(minutes):
    """Unconstrained price movement, VWAP in the two endpoint minutes, in basis points."""
    t=np.arange(K)*o.f.STEP+o.f.rates("normal")[0]
    def endpoint(i):
        x=minutes[:,i]
        base=x[:,:,m.COLUMNS.index("base")]
        quote=x[:,:,m.COLUMNS.index("quote")]
        close=x[:,:,m.COLUMNS.index("close")]
        return np.divide(quote,base,out=close.copy(),where=base>0),base>0
    before,left=endpoint(t)
    after,right=endpoint(t+w.SPEC["hold"])
    m.check((before>0).all() and (after>0).all(),"Missing endpoint price")
    return (after/before-1)*10000,left&right


def gross_panel():
    files=a.panel.verified()
    days=EARLY+DAYS
    gross=np.full((len(days),K,d.W),np.nan)
    printed=np.zeros_like(gross,bool)
    for month in sorted({day[:7] for day in days}):
        dates=[day for day in days if day[:7]==month]
        first=days.index(dates[0])
        part=slice(first,first+len(dates))
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==files[path.name],"Changed endpoint evidence")
            with np.load(path,allow_pickle=False) as z:
                m.check(z["days"].tolist()==dates and tuple(z["columns"])==m.COLUMNS and
                        z["asset"].item()==asset,"Misaligned endpoint")
                gross[part,:,k],printed[part,:,k]=returns(z["values"])
    m.check(np.isfinite(gross).all(),"Missing price series")
    return gross,printed


def attribution(book,net):
    """Reconstruct actual labels, isolating early liquidation from execution costs."""
    delay,share,buy,sell=o.f.rates("normal")
    entry=o.f.Market.entries(book,"normal")
    scheduled=np.arange(K)*o.f.STEP+w.SPEC["hold"]
    first=np.minimum(scheduled,entry.deadline[:K])
    qty=entry.qty[:K]
    paid=entry.paid[:K]
    def sale(t):
        x=book.sell.take(t+delay,1440,qty,share)
        m.check(((qty-x.used)<=qty*1e-12).all(),"Unsettled contrast")
        return x.got
    no_stop=sale(scheduled)
    gross=no_stop-entry.fills.used[:K]
    normal=no_stop*sell-paid
    actual=sale(first)*sell-paid
    np.testing.assert_allclose(actual,net,rtol=0.,atol=1e-8)
    return np.column_stack((paid,gross,normal-gross,actual-normal,actual,first<scheduled))


def decomposition(ev,y,prices):
    files=tape.manifest()
    report=[]
    for i,day in enumerate(EARLY+DAYS):
        slot=np.flatnonzero(ev[i].max(-1)>0)
        if not len(slot):
            continue
        assets=ev[i,slot].argmax(1)
        x=np.empty((len(slot),9))
        mean=np.empty_like(x)
        for k in np.unique(assets):
            book=tape.read(day,m.ASSETS[k],files)
            series=attribution(book,y[i,:,k])
            ret=prices[i,:,k]/10000.
            ideal=o.f.TICKET*ret
            scaled=series[:,0]/o.f.rates("normal")[2]*ret
            series=np.column_stack((series,ideal,scaled-ideal,series[:,1]-scaled))
            np.testing.assert_allclose(series[:,6:].sum(1),series[:,1],atol=1e-10)
            mask=assets==k
            x[mask]=series[slot[mask]]
            mean[mask]=series.mean(0)
        report.append((day,*x.mean(0),*mean.mean(0)))
    keys="paid gross cost stop_effect net stopped full_vwap size_effect fill_effect".split()
    m.save_csv(ROOT/"components.csv","day "+" ".join(keys+["control_"+k for k in keys]),report)
    def summary(rows):
        vals=np.mean([row[1:] for row in rows],axis=0)
        return {key:dict(zip(keys,v,strict=True)) for key,v in zip(("signal","control"),np.split(vals,2),strict=True)}
    return {p:summary([row for row in report if row[0] in days]) for p,days in (("warmup",EARLY),("test",DAYS))}


def describe(matrix,mask):
    active=mask.sum()
    def compare(series):
        weight=mask.astype(float)
        span=s.sim.perf.SPAN
        rng=np.random.default_rng(115)
        n=len(mask)
        start=rng.integers(0,n,(5000,(n+span-1)//span))
        idx=(start[:,:,None]+np.arange(span)).reshape(len(start),-1)[:,:n]%n
        denom=weight[idx].sum(1)
        available=denom>0
        means=(series*weight)[idx].sum(1)[available]/denom[available]
        return dict(mean=float(series[mask].mean()),low=float(np.quantile(means,.025)),
                    high=float(np.quantile(means,.975)),usable=int(available.sum()))
    selected,other_time,peers,peer_day=matrix.T
    return dict(days=int(active),selected=float(selected[mask].mean()),same_asset_day=float(other_time[mask].mean()),
                other_assets=float(peers[mask].mean()),other_assets_day=float(peer_day[mask].mean()),
                timing=compare(selected-other_time),asset=compare(selected-peers),
                timing_on_peers=compare(peers-peer_day),incremental=compare(selected-other_time-peers+peer_day))


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["code"]==m.digest(m.BASE/"feedback115.py") and
            all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Different evaluation")
    with (ROOT/"feedback.csv").open(newline="") as src:
        rows=list(csv.DictReader(src))
    baseline,_=f.control()
    ev=np.concatenate((f.load(),baseline[...,4]))
    y=w.labels()[START:]
    matrix=np.zeros((len(ev),4))
    prices,printed=gross_panel()
    gross=np.zeros_like(matrix)
    observed=np.zeros((len(ev),2),int)
    valid=np.zeros(len(ev),bool)
    history=[]
    best=-math.inf
    minimum=math.inf
    for i,(day,row) in enumerate(zip(EARLY+DAYS,rows,strict=True)):
        start=m.stamp(day)
        available=[v for ts,v in history if ts+2*a.DAY<=start]
        bias=max(0.,math.fsum(available)/(len(available)+SPEC["prior_days"]))
        m.check(row["day"]==day and len(available)==int(row["past_active"]) and
                abs(float(row["penalty"])-bias)<1e-12,"Incorrect available outcomes")
        if i>=len(EARLY):
            best=max(best,float(ev[i].max()-bias))
            minimum=min(minimum,bias)
        slot=np.flatnonzero(np.any(ev[i]>0,axis=1))
        m.check(len(slot)==int(row["signals"]),"Wrong count")
        if not len(slot):
            continue
        asset=np.argmax(ev[i,slot],axis=1)
        matrix[i]=contrasts(y[i],slot,asset)
        gross[i]=contrasts(prices[i],slot,asset)
        observed[i]=len(slot),printed[i,slot,asset].sum()
        valid[i]=True
        pred=float(ev[i,slot,asset].mean())
        m.check(abs(float(row["forecast"])-pred)<1e-12 and
                abs(float(row["actual"])-matrix[i,0])<1e-12,"Wrong shadow labels")
        history.append((start,pred-matrix[i,0]))
    n=len(EARLY)
    m.check((best>0)==bool(report["scenarios"]["normal"]["arms"][f.PRIMARY]["normal_days"]["submitted"]),
            "Decision audit failed")
    result=dict(max_adjusted=best,min_penalty=minimum,max_raw=float(ev[n:].max()),
                warmup=describe(matrix[:n],valid[:n]),test=describe(matrix[n:],valid[n:]),
                code=m.digest(m.BASE/"check115.py"),evidence=m.digest(ROOT/"result.json"))
    for name,part in (("warmup",slice(0,n)),("test",slice(n,None))):
        result[name]["gross_bp"]=describe(gross[part],valid[part])
        result[name]["total_and_printed"]=observed[part].sum(0).tolist()
    result["components"]=decomposition(ev,y,prices)
    result["components_digest"]=m.digest(ROOT/"components.csv")
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2,allow_nan=False))
    print(result["components"])


if __name__=="__main__":
    m.lower_priority()
    run()
