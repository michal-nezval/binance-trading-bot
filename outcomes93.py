"""Private historical labels only. No training, ranking, orders or inference inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
import os
import shutil
import time

import market92 as m
import numpy as np

import fills93 as f
from liquidity93 import capacity
from tape71 import tape


ROOT=m.BASE/"data/outcomes93"
OUT=m.BASE/"reports/outcomes93"
SCENARIOS=tuple(f.PLAN["scenarios"])
N=len(f.DECISIONS)
I,J=np.triu_indices(N)
MISSING=-1
RESIDUAL=-2
CODE=("outcomes93.py","fills93.py","plan40.json","intraday40.py","liquidity93.py",
      "tape71.py","prints65.py","sequence67.py",*m.FILES)


def sources():
    return {k:m.digest(m.BASE/k) for k in CODE}


def inventory():
    # Outcomes use only the reconciled trade tape. Book quality never selects examples.
    minutes=json.loads((m.OUT/"checks.json").read_text())["results"].get("minutes",{})
    p=m.OUT/"audit.json"
    m.check(minutes.get("state")=="checked" and minutes["sha256"]==m.digest(p),"Await minute audit")
    manifest=m.OUT/"verified.json"
    m.check(json.loads(p.read_text())["manifest"]==m.digest(manifest),"Changed minute audit")
    info=json.loads(manifest.read_text())
    ledger=m.OUT/"minutes.csv"
    m.check(info["sources"]==m.sources() and info["ledger"]==m.digest(ledger),"Changed tape ledger")
    with ledger.open(newline="") as src:
        rows={(r["day"],r["asset"]):(r["raw"],r["candles"],int(r["trades"])) for r in csv.DictReader(src)}
    m.check({k:(v[0],v[2]) for k,v in rows.items()}==m.inventory(),"Changed tape index")
    return rows


def pack(market,quotes):
    """Keep only feasible entry-time < exit-request-time cells, including failed attempts."""
    data={k:[] for k in ("paid","qty","price","deadline","net","finish")}
    for name in SCENARIOS:
        out=market.alternatives(name)
        entry=out.entry
        np.testing.assert_allclose(entry.paid,capacity(quotes[None,:],name)[0],atol=1e-8,rtol=1e-10)
        for key in ("paid","qty","price","deadline"):
            data[key].append(getattr(entry,key))
        # A nonnegative finish is the last minute of sale, not the decision time.
        valid=entry.qty[I]>0
        finish=np.where(valid,np.where(out.left[I,J]>0,RESIDUAL,
                       out.sale.last_us[I,J]//f.MINUTE),MISSING).astype(np.int16)
        net=out.net[I,J]
        delay=f.rates(name)[0]
        m.check(np.array_equal(valid,np.isfinite(net)) and
                np.all((finish==MISSING)==~valid) and
                np.all((finish<0)|((finish>=out.decision[I,J]+delay)&(finish<1440))) and
                np.all(net[valid]>=-entry.paid[I[valid]]),"Incorrect settlement")
        data["net"].append(net)
        data["finish"].append(finish)
    return {k:np.stack(v) for k,v in data.items()}


def position(buy,request):
    """Map entry slot and later decision slot to a packed row. No negative indexing."""
    buy,request=np.broadcast_arrays(buy,request)
    m.check(np.issubdtype(buy.dtype,np.integer) and np.issubdtype(request.dtype,np.integer)
            and ((0<=buy)&(buy<request)&(request<=N)).all(),"Invalid sale selection")
    buy=buy.astype(np.int64)
    return buy*N-buy*(buy-1)//2+request.astype(np.int64)-1-buy


def tally(arrays):
    counts=[]
    for paid,finish in zip(arrays["paid"],arrays["finish"],strict=True):
        counts.append([int((paid>=f.TICKET-1e-8).sum()),int((paid==0).sum()),
                       int((finish==RESIDUAL).sum()),int((finish!=MISSING).sum())])
    return counts


def calculate(day,asset,record):
    raw,sha,n=record
    ref,expected=m.candles(day,asset)
    m.check(expected==sha and ref[:,6].sum()==n,"Changed candles")
    path=m.target(day,0,asset,"raw",quote="USDC")
    prints=tape(dict(path=path,sha=raw,asset=asset,day=day),ref)
    market=f.Market(prints,ref[:,3])
    del prints
    return pack(market,ref[:,7])


def shard(day,asset):
    return ROOT/f"{day}-{asset}USDC.npz"


def build(job):
    day,asset,record,version=job
    path=shard(day,asset)
    meta=path.with_suffix(".json")
    key=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
    if path.exists() and meta.exists():
        old=json.loads(meta.read_text())
        if old.get("key")==key and old["digest"]==m.digest(path):
            return old
    arrays=calculate(day,asset,record)
    tmp=path.with_suffix(".part")
    with tmp.open("wb") as stream:
        np.savez(stream,day=day,asset=asset,scenarios=SCENARIOS,key=key,**arrays)
    tmp.replace(path)
    result=dict(key=key,digest=m.digest(path),size=path.stat().st_size,counts=tally(arrays))
    m.atomic(meta,json.dumps(result))
    return result


def read(day,asset,meta):
    path=shard(day,asset)
    m.check(m.digest(path)==meta["digest"],"Changed outcomes")
    with np.load(path,allow_pickle=False) as z:
        m.check(z["key"].item()==meta["key"] and z["asset"].item()==asset and
                z["day"].item()==day and tuple(z["scenarios"])==SCENARIOS,"Wrong outcome order")
        arrays={k:z[k] for k in ("paid","price","qty","deadline","net","finish")}
    for name,value in arrays.items():
        width=len(I) if name in ("net","finish") else N
        m.check(value.shape==(len(SCENARIOS),width),"Wrong outcome axes")
    return arrays


def reconcile(counts):
    root=m.BASE/"reports/signals93"
    meta=json.loads((root/"capacity.json").read_text())
    path=root/"capacity.csv"
    m.check(meta["report"]==m.digest(path) and meta["manifest"]==m.digest(m.OUT/"verified.json") and
            all(m.digest(m.BASE/k)==h for k,h in meta["sources"].items()),"Stale capacity audit")
    with path.open(newline="") as src:
        total={r["scenario"]:r for r in csv.DictReader(src) if r["group"]=="all"}
    for name,row in zip(SCENARIOS,counts,strict=True):
        ref=total[name]
        m.check(tuple(row[:2])==(int(ref["full"]),int(ref["missed"])) and
                int(ref["attempts"])==N*(len(m.DAYS)-1)*len(m.ASSETS),"Entry capacity mismatch")


def run():
    records=inventory()
    version=sources()
    jobs=[(d,a,records[d,a],version) for d in m.DAYS[1:] for a in m.ASSETS]
    status=dict(start=time.time(),pid=os.getpid(),total=len(jobs),completed=0,bytes=0)
    counts=np.zeros((len(SCENARIOS),4),dtype=np.int64)
    rows=[]
    def publish(state):
        status.update(state=state,updated=time.time())
        m.atomic(OUT/"status.json",json.dumps(status,indent=2))
    day,asset="",""
    publish("running")
    try:
        with ProcessPoolExecutor(max_workers=2,initializer=m.lower_priority) as pool:
            for start in range(0,len(jobs),8):
                group=jobs[start:start+8]
                if (ROOT/"pause").exists() or shutil.disk_usage(ROOT).free<m.FLOOR+1_000_000_000:
                    publish("paused")
                    return
                m.check(sources()==version,"Changed outcome code")
                pending=[(job,pool.submit(build,job)) for job in group]
                for (day,asset,_,_),future in pending:
                    r=future.result()
                    counts+=r["counts"]
                    rows.append([day,asset,r["key"],r["digest"]])
                    status["completed"]+=1
                    status["bytes"]+=r["size"]
                publish("running")
        reconcile(counts)
        m.check(inventory()==records and version==sources(),"Inputs changed during computation")
        ledger=OUT/"ledger.csv"
        m.save_csv(ledger,"day asset key digest",rows)
        result=dict(sources=version,ledger=m.digest(ledger),scenarios=SCENARIOS,
                    manifest=m.digest(m.OUT/"verified.json"),pairs=len(rows),ticket=f.TICKET,
                    counts=dict(zip(SCENARIOS,counts.tolist())),
                    fields=["full_buys","missed_buys","requests_with_residual","requests_with_purchase"])
        m.atomic(OUT/"outcomes.json",json.dumps(result,indent=2))
        publish("done")
    except Exception as exc:
        status["issue"]=f"{day} {asset}: {exc}"[:360]
        publish("failed")
        raise


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--pilot",action="store_true")
    m.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(ROOT/"labels.lock") as locked:
        if locked:
            if args.parse_args().pilot:
                available=inventory()
                for d,a in (("2026-11-01","ADA"),("2025-06-29","BTC"),("2026-12-02","SOL")):
                    result=build((d,a,available[d,a],sources()))
                    m.check(tally(read(d,a,result))==result["counts"],"Corrupt pilot")
                    print(d,a,result["size"],result["counts"],flush=True)
            else:
                run()
