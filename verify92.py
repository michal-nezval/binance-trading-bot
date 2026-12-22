"""Reopen minute shards. Cross-check fixed 15-minute samples with a Decimal reader."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from zipfile import ZipFile

import numpy as np

import market92 as m


def decode_window(stream,start,prior):
    """Recompute the columns directly from raw CSV with decimal arithmetic."""
    data=[[Decimal(0)]*18 for _ in range(15)]
    for line in stream:
        _,price,qty,quote,ts,maker,_=line.strip().split(b",")
        t=int(ts)
        i,offset=divmod(t-start,60_000_000)
        if i<0:
            prior=Decimal(price.decode())
            continue
        if i>=15:
            break
        row=data[i]
        price,qty,quote=(Decimal(x.decode()) for x in (price,qty,quote))
        if not row[6]:
            row[:3]=[price]*3
        row[1]=max(row[1],price)
        row[2]=min(row[2],price)
        row[3]=price
        row[4]+=qty
        row[5]+=quote
        row[6]+=1
        sell={b"false":0,b"true":1}[maker.lower()]
        if not sell:
            row[7]+=quote
            row[8]+=1
            row[9]+=qty
        row[10+sell]=max(row[10+sell],quote)
        row[12]+=quote**2
        if offset>=30_000_000:
            row[13+sell]+=quote
        if offset>=55_000_000:
            row[15+sell]+=quote
        row[17]=t
    for row in data:
        if not row[6]:
            row[:4]=[prior]*4
        prior=row[3]
    return np.array(data,dtype=np.float64)


def check_sample(asset,day,minute,values,meta):
    path=m.target(day,0,asset,"raw",quote="USDC")
    m.check(m.digest(path)==meta["raw"],"Changed sample source")
    prev=(m.date.fromisoformat(day)-m.timedelta(days=1)).isoformat()
    prior=m.candles(prev,asset)[0][-1,3]
    with ZipFile(path) as z, z.open(path.stem+".csv") as stream:
        exact=decode_window(stream,m.stamp(day)*1000+minute*m.MINUTE,prior)
    sample=values[minute:minute+15]
    np.testing.assert_array_equal(sample[:,[0,1,2,3,6,8,17]],exact[:,[0,1,2,3,6,8,17]])
    np.testing.assert_allclose(sample,exact,rtol=1e-11,atol=1e-12)
    return int(exact[:,6].sum())


def inspect_day(values,day,meta):
    m.check(values.shape==(1440,18) and np.isfinite(values).all() and (values>=0).all(),"Bad minute data")
    _,_,_,_,base,q,n,b,nb,bb,pb,ps,q2,b30,s30,b5,s5,t=values.T
    start=m.stamp(day)*1000+np.arange(1440,dtype=np.int64)*m.MINUTE
    m.check(np.where(n>0,(t>=start)&(t<start+m.MINUTE),t==0).all(),"Trade in wrong minute")
    m.check(((n==n.astype(int))&(nb==nb.astype(int))&(nb<=n)).all(),"Invalid counts")
    m.check(int(n.sum())==meta["trades"]==meta["last"]-meta["first"]+1 and
            (n==0).sum()==meta["empty"] and (values[n==0,4:]==0).all(),"Unreconciled minutes")
    eps=1e-10*q+1e-10
    m.check(((bb<=base+1e-10*(base+1))&(pb<=b+eps)&(ps<=q-b+eps)&
             (b5<=b30+eps)&(b30<=b+eps)&(s5<=s30+eps)&(s30<=q-b+eps)).all(),"Inconsistent flow")
    m.check(((q2*n>=q*q*(1-1e-10))&(q2<=q*np.maximum(pb,ps)*(1+1e-10))).all(),"Invalid concentration")


def audit(preview=False):
    version=m.sources()
    index=m.inventory()
    manifest=None
    if not preview:
        status=json.loads((m.OUT/"status.json").read_text())
        m.check(status["state"]=="verified","Reconciliation still pending")
        manifest=json.loads((m.OUT/"verified.json").read_text())
        m.check(manifest["sources"]==version and manifest["ledger"]==m.digest(m.OUT/"minutes.csv"),
                "Changed reconciliation")
    records={}
    files={}
    samples=[]
    for month in sorted({d[:7] for d in m.DAYS}):
        days=[d for d in m.DAYS if d[:7]==month]
        for asset in m.ASSETS:
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            meta=path.with_suffix(".json")
            if preview and not meta.exists():
                continue
            old=json.loads(meta.read_text())
            entries=[(d,*index[d,asset]) for d in days]
            key=sha256(json.dumps([entries,version],sort_keys=True).encode()).hexdigest()
            m.check(old["key"]==key and list(old["days"])==days and old["digest"]==m.digest(path),
                    f"Invalid cache {path.name}")
            with np.load(path,allow_pickle=False) as z:
                values=z["values"]
                m.check(z["days"].tolist()==days and tuple(z["columns"])==m.COLUMNS and
                        z["asset"].item()==asset and values.shape==(len(days),1440,18),"Wrong axes")
            for d,x in zip(days,values,strict=True):
                stats=old["days"][d]
                m.check((stats["raw"],stats["trades"])==index[d,asset] and
                        stats["candles"]==m.candles(d,asset)[1],"Changed inputs")
                try:
                    inspect_day(x,d,stats)
                except ValueError as exc:
                    raise ValueError(f"{asset} {d}: {exc}") from exc
                records[d,asset]=stats
            # Fixed in advance from the name, independent of price, volume and results.
            k=int(sha256(path.name.encode()).hexdigest(),16)
            j=k%len(days)
            minute=(k//len(days)%96)*15
            n=check_sample(asset,days[j],minute,values[j],records[days[j],asset])
            samples.append([days[j],asset,minute,n])
            files[path.name]=old["digest"]
    m.check(bool(files) and version==m.sources(),"Empty or unstable audit")
    name="preview" if preview else "audit"
    if manifest:
        m.check(files==manifest["files"] and m.reconcile(records)==manifest["summary"],"Manifest mismatch")
    report=dict(mode=name,files=len(files),day_pairs=len(records),trades=sum(r["trades"] for r in records.values()),
                empty_minutes=sum(r["empty"] for r in records.values()),sample_minutes=15*len(samples),
                sample_trades=sum(r[-1] for r in samples),script=m.digest(m.BASE/"verify92.py"))
    if manifest:
        report["manifest"]=m.digest(m.OUT/"verified.json")
    m.save_csv(m.OUT/f"{name}.csv","day asset first_minute trades",samples)
    m.atomic(m.OUT/f"{name}.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    m.lower_priority()
    audit(parser.parse_args().preview)
