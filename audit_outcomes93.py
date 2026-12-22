"""Verify paper labels against minute volumes and price bounds, without model fitting."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import time

import numpy as np

import outcomes93 as o
from outcomes93 import f,m


def cumulative(volume):
    scaled=np.rint(volume*1e8)
    m.check((scaled>=0).all() and (scaled<2**53).all(),"Bad minute volume")
    result=np.r_[np.int64(0),np.cumsum(scaled.astype(np.int64))]
    m.check((result[1:]>=result[:-1]).all(),"Daily overflow")
    return result


def check_day(x,a):
    """Verify all candidate settlements, including risk exits and zero proceeds."""
    m.check(x.shape==(1440,len(m.COLUMNS)) and np.isfinite(x).all(),"Incomplete reference")
    sold=cumulative(x[:,4]-x[:,9])
    turnover=cumulative(x[:,5]-x[:,7])
    missing=residual=filled=0
    for k,name in enumerate(o.SCENARIOS):
        delay,share,buy,sell=f.rates(name)
        starts=f.DECISIONS+delay
        paid,qty,px,limit,net,last=(a[v][k] for v in ("paid","qty","price","deadline","net","finish"))
        actual=paid>0
        gross=paid/buy
        np.testing.assert_allclose(paid,np.minimum(f.TICKET,x[starts,7]*share*buy),atol=1e-8,rtol=1e-10)
        np.testing.assert_allclose(qty*px,gross,atol=1e-9,rtol=1e-10)
        m.check(np.array_equal(actual,x[starts,7]>0) and np.array_equal(qty>0,actual)
                and np.array_equal(px>0,actual) and (qty>=0).all() and (px>=0).all(),"Wrong purchase")
        incomplete=paid<f.TICKET-1e-8
        np.testing.assert_allclose(qty[incomplete],x[starts[incomplete],9]*share,atol=1e-10,rtol=1e-10)
        eps=1e-8+share*1.1e-8*x[starts,6]
        m.check(((x[starts,2]*qty-eps<=gross)&(gross<=x[starts,1]*qty+eps)).all(),
                "Purchase price out of range")
        m.check(((limit>starts)&(limit<=f.END)).all(),"Bad deadline")
        threshold=px*(1-f.PLAN["stop"])
        hit=limit<f.END
        m.check((x[limit[hit]-1,3]<=threshold[hit]).all(),"Early forced sale")
        # A first breach at close of minute r cannot sell before r+1+delay.
        bar=np.arange(f.END)
        earlier=(bar>=starts[:,None])&(bar+1<limit[:,None])
        m.check(not (earlier & (x[:f.END,3]<=threshold[:,None])).any(),"Missed stop")
        valid=actual[o.I]
        m.check(np.array_equal(last==o.MISSING,~valid) and np.isfinite(net[valid]).all()
                and np.isnan(net[~valid]).all(),"Wrong missing outcome")
        start=np.minimum(limit[o.I],f.SALES[o.J])+delay
        ok=last>=0
        left=last==o.RESIDUAL
        m.check((ok|left|~valid).all() and ((start[ok]<=last[ok])&(last[ok]<1440)).all(),
                "Execution clock inconsistent")
        i=o.I[ok]
        end=last[ok].astype(np.int64)
        before=sold[end]-sold[start[ok]]
        through=sold[end+1]-sold[start[ok]]
        target=qty[i]*1e8/share
        # The previous minute cannot already have completed the sale. Near a rounding
        # boundary, check the last whole unit required at the tape's 8-decimal precision.
        nearest=np.rint(target)
        need=np.where(abs(target-nearest)<=3*np.spacing(target),nearest,np.ceil(target))
        m.check(((before<need)&(through>=need)).all(),"Infeasible final sale minute")
        remaining=np.maximum(0,qty[i]-before*share/1e8)
        proceeds=(net[ok]+paid[i])/sell
        previous=(turnover[end]-turnover[start[ok]])*share/1e8
        eps=1e-7+share*1.1e-8*x[end,6]
        m.check(((previous+remaining*x[end,2]-eps<=proceeds)&
                 (proceeds<=previous+remaining*x[end,1]+eps)).all(),"Sale price out of range")
        if left.any():
            idx=o.I[left]
            m.check(((sold[-1]-sold[start[left]])*share/1e8<qty[idx]).all(),"Unexplained residual")
            value=(turnover[-1]-turnover[start[left]])*share/1e8
            np.testing.assert_allclose(net[left],value*sell-paid[idx],atol=1e-7,rtol=1e-10)
        missing+=int((~valid).sum())
        residual+=int(left.sum())
        filled+=int(ok.sum())
    return [filled,missing,residual]


def residual_profile(arrays,asset,profile):
    """Keep distinct entry attempts separate from requests reaching the same stop."""
    for k,name in enumerate(o.SCENARIOS):
        counts=profile.setdefault((asset,name),Counter())
        counts["bought"]+=int((arrays["qty"][k]>0).sum())
        mask=arrays["finish"][k]==o.RESIDUAL
        if not mask.any():
            continue
        i,j=o.I[mask],o.J[mask]
        when=np.minimum(f.SALES[j],arrays["deadline"][k,i])
        counts["requests"]+=len(i)
        counts["entries_affected"]+=len(np.unique(i))
        counts["earliest_request_failed"]+=int((i==j).sum())
        counts["distinct_exits"]+=len(np.unique(i.astype(np.int64)*1440+when))
        counts["at_deadline"]+=int((when==f.END).sum())
        counts["last_half_hour"]+=int((when>=f.END-30).sum())


def audit(preview=False):
    sources=o.sources()
    records=o.inventory()
    manifest=m.OUT/"verified.json"
    files=json.loads(manifest.read_text())["files"]
    ledger={}
    if not preview:
        m.check(json.loads((o.OUT/"status.json").read_text())["state"]=="done","Outcomes pending")
        meta=json.loads((o.OUT/"outcomes.json").read_text())
        m.check(meta["sources"]==sources and meta["manifest"]==m.digest(manifest) and
                meta["ledger"]==m.digest(o.OUT/"ledger.csv"),"Stale outcome ledger")
        with (o.OUT/"ledger.csv").open(newline="") as src:
            for row in csv.DictReader(src):
                key=row["day"],row["asset"]
                m.check(key not in ledger,"Duplicate outcome block")
                ledger[key]=row
    days=[d for d in m.DAYS[1:] if not preview or
          all(o.shard(d,a).with_suffix(".json").exists() for a in m.ASSETS)]
    stats=np.zeros(3,dtype=np.int64)
    profile={}
    rows=[]
    for month in sorted({d[:7] for d in days}):
        for asset in m.ASSETS:
            file=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(files[file.name]==m.digest(file),"Changed minute data")
            with np.load(file,allow_pickle=False) as z:
                minutes=z["values"]
                names=z["days"].tolist()
                m.check(z["asset"].item()==asset and tuple(z["columns"])==m.COLUMNS,"Changed inputs")
            for day in days:
                if day[:7]!=month:
                    continue
                ref=(json.loads(o.shard(day,asset).with_suffix(".json").read_text())
                     if preview else ledger.pop((day,asset)))
                job=(day,asset,records[day,asset],sources)
                key=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
                m.check(key==ref["key"],"Wrong outcome sources")
                arrays=o.read(day,asset,ref)
                try:
                    count=check_day(minutes[names.index(day)],arrays)
                except (ValueError,AssertionError) as exc:
                    raise ValueError(f"{day} {asset}: {exc}") from exc
                rows.append([day,asset,ref["digest"],*count])
                residual_profile(arrays,asset,profile)
                stats+=count
        print(month,len(rows),flush=True)
    m.check(not ledger and rows and len(rows)==len(days)*len(m.ASSETS) and
            sum(stats)==len(rows)*len(o.SCENARIOS)*len(o.I) and sources==o.sources(),"Outcome grid mismatch")
    name="preview" if preview else "audit"
    p=o.OUT/f"{name}.csv"
    m.save_csv(p,"day asset digest settled no_entry residual",rows)
    fields="bought requests entries_affected earliest_request_failed distinct_exits at_deadline last_half_hour"
    q=o.OUT/f"{name}-residual.csv"
    m.check(sum(v["requests"] for v in profile.values())==stats[2],"Residual count mismatch")
    m.save_csv(q,"asset scenario "+fields,[[asset,scenario,*[v[k] for k in fields.split()]]
               for (asset,scenario),v in sorted(profile.items())])
    result=dict(mode=name,days=len(days),blocks=len(rows),settled=int(stats[0]),no_entry=int(stats[1]),
                residual=int(stats[2]),digest=m.digest(p),profile=m.digest(q),
                script=m.digest(m.BASE/"audit_outcomes93.py"))
    if not preview:
        result["outcomes"]=m.digest(o.OUT/"outcomes.json")
    m.atomic(o.OUT/f"{name}.json",json.dumps(result,indent=2))
    print(result)


def follow():
    status=o.OUT/"verification.json"
    def publish(state,issue=""):
        m.atomic(status,json.dumps(dict(state=state,issue=issue,updated=time.time()),indent=2))
    publish("waiting")
    try:
        started=time.time()
        while True:
            src=json.loads((o.OUT/"status.json").read_text())
            if src["state"]=="done":
                break
            m.check(src["state"]=="running" and time.time()-src["updated"]<1800 and
                    time.time()-started<6*3600,"Outcome generation stopped or timed out")
            time.sleep(30)
        publish("checking")
        audit()
        publish("checked")
    except Exception as exc:
        publish("error",str(exc)[:400])
        raise


if __name__=="__main__":
    args=argparse.ArgumentParser()
    mode=args.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--wait",action="store_true")
    m.lower_priority()
    flags=args.parse_args()
    if flags.preview:
        audit(True)
    else:
        with m.single_instance(o.ROOT/"audit.lock") as locked:
            if locked:
                if flags.wait:
                    follow()
                else:
                    audit()
