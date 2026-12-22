"""Merge causal L2 replacements into five-minute, pre-decision predictors."""
import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import json

import numpy as np

import overlay94 as overlay
from availability92 import decode,b,m
from signals93 import DAY


ROOT=m.BASE/"data/book94"
OUT=m.BASE/"reports/book94"
STEP=300000
BASE=("spread_bp","imbalance1","imbalance5","log_bid_depth","log_ask_depth",
      "bid_width_bp","ask_width_bp","bid_front","ask_front")
CHANGES=("mid_move_bp","spread_delta","imbalance_delta","bid_growth","ask_growth")
WINDOWS=(1,3,12)
FIELDS=BASE+tuple(f"{k}_{n*5}m" for n in WINDOWS for k in CHANGES)


def predictors(t,levels):
    """No filling of absent observations. Changes require an uninterrupted grid."""
    m.check(t.ndim==1 and t.dtype==np.int64 and len(t)>0 and (t%STEP==0).all() and
            (np.diff(t)>0).all() and levels.shape==(len(t),20),"Bad observation clock")
    valid=np.isfinite(levels).all(1)
    m.check((valid|np.isnan(levels).all(1)).all() and (levels[valid]>0).all(),
            "Incomplete L2 quote")
    asks,aq,bids,bq=levels.reshape(-1,5,4).transpose(2,0,1)
    m.check((np.diff(asks[valid],axis=1)>0).all() and (np.diff(bids[valid],axis=1)<0).all()
            and (asks[valid,0]>bids[valid,0]).all(),"Crossed or unordered book")
    mid=(asks[:,0]+bids[:,0])/2
    spread=10000*(asks[:,0]-bids[:,0])/mid
    av=(asks*aq).sum(1)
    bv=(bids*bq).sum(1)
    top=(bq[:,0]-aq[:,0])/(bq[:,0]+aq[:,0])
    total=(bv-av)/(bv+av)
    logb,loga=np.log1p(bv),np.log1p(av)
    result=np.full((len(t),len(FIELDS)),np.nan,dtype=np.float32)
    result[:,:len(BASE)]=np.column_stack([spread,top,total,logb,loga,
          (bids[:,0]-bids[:,-1])*10000/mid,(asks[:,-1]-asks[:,0])*10000/mid,
          bids[:,0]*bq[:,0]/bv,asks[:,0]*aq[:,0]/av])
    gaps=np.r_[0,np.cumsum(~valid)]
    for k,n in enumerate(WINDOWS):
        if n>=len(t):
            continue
        ok=(gaps[n+1:]==gaps[:len(t)-n])&((t[n:]-t[:-n])==n*STEP)
        change=np.column_stack([np.log(mid[n:]/mid[:-n])*10000,spread[n:]-spread[:-n],
                 total[n:]-total[:-n],logb[n:]-logb[:-n],loga[n:]-loga[:-n]])
        start=len(BASE)+len(CHANGES)*k
        result[n:,start:start+len(CHANGES)]=np.where(ok[:,None],change,np.nan)
    m.check(np.array_equal(np.isfinite(result[:,0]),valid) and
            np.isnan(result[~valid]).all() and not np.isinf(result).any(),"Invalid book features")
    return result


def read(path,start,n,digest):
    m.check(m.digest(path)==digest,"Book digest changed")
    with gzip.open(path,"rt",encoding="ascii",newline="") as src:
        rows=csv.reader(src)
        m.check(next(rows)==b.HEADER,"Wrong book columns")
        data=list(rows)
    m.check(len(data)==n,"Partial book day")
    levels=np.full((n,20),np.nan)
    for i,row in enumerate(data):
        if decode(row,start+(i+1)*STEP) in ("updates","snapshot"):
            levels[i]=row[5:]
    return levels


def merge(day,asset,digest,edits):
    start=m.stamp(day)
    data=read(b.ROOT/f"{day}-{asset}USDC.csv.gz",start,288,digest)
    covered=np.zeros(288,dtype=bool)
    gains=losses=0
    for hour,n,path,sha in edits:
        sl=slice(hour*12,hour*12+n)
        m.check(0<=hour<24 and n%12==0 and 0<n<=288-hour*12 and not covered[sl].any(),
                "Overlapping or misaligned edit")
        replacement=read(path,start+hour*3600000,n,sha)
        original=np.isfinite(data[sl,0])
        present=np.isfinite(replacement[:,0])
        gains+=int((~original&present).sum())
        losses+=int((original&~present).sum())
        covered[sl]=True
        data[sl]=replacement
    return data,gains,losses


def plans(preview):
    clean,bad,extra=overlay.p.inventory()
    edits=defaultdict(list)
    expected={key:(12 if sha else 12*len(chain)) for key,sha,chain in overlay.jobs(clean,bad,extra)}
    original={}
    files={}
    if not preview:
        status=json.loads((m.OUT/"checks.json").read_text())
        m.check(status["state"]=="checked" and status["results"]["book"]["sha256"]==
                m.digest(m.OUT/"book-audit.json"),"Await L2 audit")
        m.check(json.loads((overlay.OUT/"status.json").read_text())["state"]=="done","Await changes")
        meta=json.loads((overlay.OUT/"manifest.json").read_text())
        m.check(meta["sources"]==overlay.sources() and meta["ledger"]==m.digest(overlay.OUT/"ledger.csv"),
                "Changed recovery inputs")
        with (overlay.OUT/"ledger.csv").open(newline="") as src:
            for row in csv.DictReader(src):
                key=row["day"],row["asset"],int(row["hour"])
                m.check(key not in files and int(row["rows"])==expected[key],"Incorrect replacement")
                files[key]=row["digest"]
        m.check(set(expected)==set(files),"Missing replacements")
        with (m.OUT/"minutes.csv").open(newline="") as src:
            candles={(row["day"],row["asset"]):row["candles"] for row in csv.DictReader(src)}
        binding={}
        with (b.OUT/"days.csv").open(newline="") as src:
            for row in csv.DictReader(src):
                key=row["day"],row["asset"]
                m.check(key not in original,"Repeated original")
                original[key]=row["digest"]
                binding["-".join(key)]=[row["digest"],row["key"],candles[key]]
        m.check(set(original)=={(d,a) for d in m.DAYS for a in m.ASSETS},"Missing original")
        audit=json.loads((m.OUT/"book-audit.json").read_text())
        m.check(hashlib.sha256(json.dumps(binding,sort_keys=True).encode()).hexdigest()==audit["inputs"],
                "Different L2 ledger after audit")
    excluded=set()
    for (d,a,h),n in expected.items():
        path=overlay.ROOT/f"{d}-{a}-{h:02d}.csv.gz"
        if preview and not path.exists():
            excluded.add(d)
            continue
        sha=m.digest(path) if preview else files[d,a,h]
        edits[d,a].append((h,n,path,sha))
    if preview:
        for d in m.DAYS:
            if d in excluded:
                continue
            for a in m.ASSETS:
                path=b.ROOT/f"{d}-{a}USDC.csv.json"
                if path.exists():
                    original[d,a]=json.loads(path.read_text())["digest"]
                else:
                    excluded.add(d)
                    break
    return [d for d in m.DAYS if d not in excluded],original,edits


def build(preview=False):
    version=overlay.sources()
    days,original,edits=plans(preview)
    m.check(bool(days),"No complete days to merge")
    t=(np.array([m.stamp(d) for d in days],dtype=np.int64)[:,None]+
       np.arange(1,289,dtype=np.int64)*STEP).ravel()
    inputs=hashlib.sha256()
    rows=[]
    x=np.full((len(t),len(m.ASSETS),len(FIELDS)),np.nan,np.float32)
    for i,a in enumerate(m.ASSETS):
        values=[]
        added=lost=0
        for d in days:
            sha=original[d,a]
            changes=edits[d,a]
            block,up,down=merge(d,a,sha,changes)
            inputs.update(json.dumps([d,a,sha,[(h,n,s) for h,n,_,s in changes]]).encode())
            added+=up
            lost+=down
            values.append(block)
        levels=np.concatenate(values)
        x[:,i]=predictors(t,levels)
        # A single observation recomputed with no future must match the batch.
        for j in range(287,len(t),288):
            start=max(0,j-max(WINDOWS))
            one=predictors(t[start:j+1],levels[start:j+1])
            np.testing.assert_array_equal(one[-1],x[j,i])
        valid=int(np.isfinite(x[:,i,0]).sum())
        rows.append([a,len(t),valid,added,lost,int(np.isfinite(x[:,i,-1]).sum())])
        print(*rows[-1],flush=True)
    m.check(version==overlay.sources(),"Changed recovery code")
    name="preview" if preview else "inputs"
    info=dict(mode=name,days=len(days),times=len(t),assets=m.ASSETS,fields=FIELDS,source=inputs.hexdigest(),
              first=days[0],last=days[-1],recovery=version,
              script=m.digest(m.BASE/"book94.py"),coverage=np.bincount(np.isfinite(x[:,:,0]).sum(1),
              minlength=9).tolist())
    if not preview:
        # A day's final L2 cut belongs to midnight of the following day.
        t,x=align(t,x,m.stamp(m.DAYS[1]),m.stamp(m.DAYS[-1])+DAY)
        ROOT.mkdir(parents=True,exist_ok=True)
        path=ROOT/"book.npz"
        tmp=path.with_suffix(".part")
        with tmp.open("wb") as stream:
            np.savez(stream,t=t,x=x,assets=m.ASSETS,fields=FIELDS)
        tmp.replace(path)
        info.update(digest=m.digest(path),aligned_times=len(t),usable=int(np.isfinite(x[:,:,0]).sum()),
                    overlay=m.digest(overlay.OUT/"manifest.json"),audit=m.digest(m.OUT/"book-audit.json"))
    OUT.mkdir(parents=True,exist_ok=True)
    m.save_csv(OUT/f"{name}.csv","asset cuts available added lost history_60m",rows)
    m.atomic(OUT/f"{name}.json",json.dumps(info,indent=2))


def align(t,x,start,end):
    expected=np.arange(start,end,STEP,dtype=np.int64)
    mask=(t>=start)&(t<end)
    m.check(len(x)==len(t) and np.array_equal(t[mask],expected),"Book and price clock mismatch")
    return t[mask],x[mask]


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--preview",action="store_true")
    m.lower_priority()
    build(args.parse_args().preview)
