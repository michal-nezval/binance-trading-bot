"""Audit the downside forecasts, the fixed 113 subset, and the independent portfolio."""
import csv
import json
import numpy as np
import downside114 as h
from downside114 import s,w,a,d,m,o,K,LIMIT,DAYS,ROOT,SPEC,CONTROL

PRIMARY="downside"
ARMS=(PRIMARY,CONTROL)


def read():
    info=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"risk.npz"
    m.check(info["code"]==h.version() and info["signals"]==m.digest(path),"Wrong risk model")
    base=a.ready94.load(w.ROOT/"result.json")
    for folder,files in ((m.BASE,base["code"]),(w.ROOT,base["files"])):
        m.check(all(m.digest(folder/k)==v for k,v in files.items()),"Changed control")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS
                and tuple(z["fields"])==h.FIELDS,"Changed axes")
        risk=z["risk"]
    return risk,s.signals()[CONTROL],base


def update(old,risk,means):
    p,relative=old[...,0],old[...,1]
    loss=p*(1-relative)
    win=p*relative
    m.check((loss<1).all(),"No remaining probability")
    neg,center,pos=means
    np.testing.assert_allclose(old[...,4],loss*neg+(1-p)*center+win*pos,atol=1e-12,rtol=0.)
    prob,amount=risk[...,0],risk[...,1]
    m.check(((0<=prob)&(prob<=1)).all() and (amount>=LIMIT).all(),"Invalid risk")
    newwin=(1-prob)*win/(1-loss)
    large=prob+newwin
    revised=old.copy()
    revised[...,0]=large
    revised[...,1]=np.divide(newwin,large,out=np.zeros_like(large),where=large>0)
    revised[...,4]=-prob*amount+(1-large)*center+newwin*pos
    return revised,np.stack((loss,np.full_like(loss,-neg)),axis=-1)


def paired(old,risk):
    folds=a.ready94.load(w.ROOT/"fit.json")["folds"]
    revised=np.full_like(old,np.nan)
    prior=np.full_like(risk,np.nan)
    for _,_,test in w.folds():
        part=slice(test.start-d.START,test.stop-d.START)
        means=folds[a.DAYS[test.start]][CONTROL]["means"]
        revised[part],prior[part]=update(old[part],risk[part],means)
    m.check(np.isfinite(prior).all() and np.isfinite(revised).all(),"Missing forecasts")
    return {PRIMARY:revised,CONTROL:old},{PRIMARY:risk,CONTROL:prior}


def diagnostics(est,y):
    bad=y<=-LIMIT
    every=np.ones_like(bad)
    report={}
    for key,mask,truth in (("loss_brier",every,bad),("severity",bad,-y),
                           ("downside",every,np.where(bad,-y,0.))):
        daily={}
        count=mask.sum((1,2))
        for arm,r in est.items():
            value={"loss_brier":r[...,0],"severity":r[...,1],"downside":r[...,0]*r[...,1]}[key]
            daily[arm]=(((value-truth)**2)*mask).sum((1,2))
        report[key]=dict(n=int(count.sum()),errors={k:float(v.sum()/count.sum()) for k,v in daily.items()},
            gain=s.gain_interval(daily[CONTROL]-daily[PRIMARY],count))
    return report


def random_subsets(month,keep,net):
    month,keep,net=np.asarray(month),np.asarray(keep,bool),np.asarray(net,float)
    m.check(month.shape==keep.shape==net.shape and net.ndim==1,"Unmatched rows")
    rng=np.random.default_rng(SPEC["seed"])
    samples=np.zeros(SPEC["draws"])
    counts={}
    for k in np.unique(month):
        group=month==k
        pool=net[group]
        n=int(keep[group].sum())
        counts[str(k)]=dict(total=len(pool),kept=n)
        if n==0:
            continue
        if n==len(pool):
            samples+=pool.sum()
            continue
        rank=rng.random((len(samples),len(pool)))
        samples+=pool[np.argpartition(rank,n-1,axis=1)[:,:n]].sum(1)
    target=float(net[keep].sum())
    return dict(counts=counts,total=len(net),kept=int(keep.sum()),original=float(net.sum()),retained=target,
                random_mean=float(samples.mean()),range95=np.quantile(samples,[.025,.975]).tolist(),
                fraction_at_least=float(np.mean(samples>=target-1e-9)) if np.ptp(samples)>1e-9 else None)


def selection(orders,z,est,y):
    month=[]
    indices=[]
    for day,minute,asset,*_ in orders:
        indices.append((DAYS.index(day),minute//o.f.STEP,m.ASSETS.index(asset)))
        month.append(day[:7])
    idx=tuple(np.array(indices,dtype=int).T)
    net=y[idx]
    keep=z[PRIMARY][idx][:,4]>0
    bad=net<=-LIMIT
    stats=random_subsets(month,keep,net)
    stats.update(actual_count=int(bad.sum()),actual_loss=float(-net[bad].sum()),
                 kept_losses=int((bad&keep).sum()),kept_wins=int(((net>=LIMIT)&keep).sum()),
                 kept_loss_amount=float(-net[bad&keep].sum()))
    for arm,r in est.items():
        p,amount=r[idx].T
        stats[arm]=dict(count=float(p.sum()),loss=float(p@amount),ev=float(z[arm][idx][:,4].sum()))
    return stats


def replay(z,omit=None):
    # score113 replays two named slots. Only the first slot changes, with new labels in all exports.
    mapping=dict(zip(s.ARMS,ARMS,strict=True))
    data={slot:z[name] for slot,name in mapping.items()}
    skip=None if omit is None else {(slot,sc):omit[name,sc] for slot,name in mapping.items()
                                     for sc in o.SCENARIOS}
    accounts=s.replay(data,skip)
    return {(mapping[k],sc):acc for (k,sc),acc in accounts.items()}


def calibration_path(z,est,y,orders):
    """Audit the selection effect at fixed budget. These overlapping rows are not P&L."""
    ev=z[...,4]
    top=ev.argmax(axis=-1)
    leader=top[...,None]==np.arange(d.W)
    chosen=np.zeros_like(leader)
    for day,minute,asset,*_ in orders:
        chosen[DAYS.index(day),minute//o.f.STEP,m.ASSETS.index(asset)]=True
    valid=leader&(ev>0)
    m.check(int(chosen.sum())==len(orders) and not (chosen&~valid).any(),"Selection mismatch")
    masks={"all":np.ones_like(chosen),"leader":leader,"positive_leader":valid,"orders":chosen}
    result={}
    for name,mask in masks.items():
        net=y[mask]
        bad=net<=-LIMIT
        win=net>=LIMIT
        p,amount=est[mask].T
        up=z[mask][:,0]*z[mask][:,1]
        result[name]=dict(rows=len(net),days=int(mask.any((1,2)).sum()),
            predicted_losses=float(p.sum()),losses=int(bad.sum()),predicted_amount=float(p@amount),
            amount=float(-net[bad].sum()),predicted_wins=float(up.sum()),wins=int(win.sum()),
            average_ev=float(ev[mask].mean()) if len(net) else None,
            average_result=float(net.mean()) if len(net) else None)
    return result


def simultaneous(y,orders):
    """Keep the original decision clock, changing only the coin. No replay or lookahead ranking."""
    m.check(len(orders)>0 and y.shape[2]==d.W,"No matched decisions")
    day,slot,coin=np.array([(DAYS.index(t),minute//o.f.STEP,m.ASSETS.index(asset))
                             for t,minute,asset,*_ in orders]).T
    panel=y[day,slot]
    chosen=panel[np.arange(len(panel)),coin]
    others=(panel.sum(axis=1)-chosen)/(d.W-1)
    diff=np.bincount(day,weights=chosen-others,minlength=len(DAYS))
    count=np.bincount(day,minlength=len(DAYS))
    # Sparse event blocks can contain no trades. Include these in the sum distribution.
    bound=s.sim.perf.bootstrap(diff,np.zeros_like(diff))["vs_cash"]
    return dict(n=len(panel),days=int((count>0).sum()),selected=float(chosen.mean()),
                other_seven=float(others.mean()),btc=float(panel[:,0].mean()),
                positive_other_average=int((others>0).sum()),beat_others=int((chosen>others).sum()),
                sum_difference=bound)


def control_check(main,alt,base):
    with (w.ROOT/"orders.csv").open(newline="") as src:
        original=list(csv.DictReader(src))
    for sc in o.SCENARIOS:
        for name,group in (("normal_days",main),("ex3",alt)):
            acc=group[CONTROL,sc]
            ref=base["scenarios"][sc]["arms"][CONTROL][name]
            m.check(all(ref[k]==v for k,v in acc.summary().items()),"Control account mismatch")
            rows=[r for r in original if r["scenario"]==sc and r["arm"]==CONTROL and r["sample"]==name]
            for r,tx in zip(rows,acc.orders,strict=True):
                m.check((r["day"],int(r["minute"]),r["asset"])==tx[:3] and
                        float(r["net"])==tx[-1] and float(r["ev"])==tx[3],"Wrong control order")


def run():
    risk,old,base=read()
    z,est=paired(old,risk)
    y=w.labels()[d.START:]
    metrics=diagnostics(est,y)
    main=replay(z)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(z,skip)
    control_check(main,alt,base)
    matched=selection(main[CONTROL,"normal"].orders,z,est,y)
    paths={k:calibration_path(z[k],est[k],y,main[k,"normal"].orders) for k in ARMS}
    peers={k:simultaneous(y,main[k,"normal"].orders) for k in ARMS if main[k,"normal"].orders}
    passed=all(row["gain"]["low"]>0 for row in metrics.values())
    scenarios={}
    orders=[]
    daily=[]
    for sc in o.SCENARIOS:
        bounds=s.sim.perf.bootstrap(*(list(main[k,sc].daily.values()) for k in ARMS))
        bounds["vs_intraday"]=bounds.pop("vs_price")
        arms={}
        for arm in ARMS:
            report=dict(omitted=skip[arm,sc])
            for name,group in (("normal_days",main),("ex3",alt)):
                acc=group[arm,sc]
                summary=acc.summary()
                summary["stops"]=sum(tx.reason=="risk" for *_,tx in acc.ledger)
                report[name]=summary
                if arm==PRIMARY:
                    passed=passed and summary["active_days"]>=30 and summary["net"]>0 and not (
                        summary["halt"] or summary["residual"])
                orders.extend((sc,arm,name,*row) for row in acc.orders)
                daily.extend((sc,arm,name,day,v) for day,v in acc.daily.items())
            arms[arm]=report
        if sc=="normal":
            passed=passed and all(r["low"]>0 for r in bounds.values())
        scenarios[sc]=dict(bounds=bounds,arms=arms)
    m.save_csv(ROOT/"orders.csv","scenario arm sample day minute asset ev p_large_win prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","scenario arm sample day net",daily)
    files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","fit.json")}
    result=dict(passed=bool(passed),metrics=metrics,scenarios=scenarios,matched=matched,paths=paths,
                peers=peers,files=files,code=m.digest(m.BASE/"score114.py"))
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(metrics,matched,scenarios["normal"]["arms"][PRIMARY]["normal_days"])


if __name__=="__main__":
    m.lower_priority()
    run()
