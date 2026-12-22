"""Descriptive entry capacity, independent of buy signals. Never used to select trades."""
import json
from collections import defaultdict

import numpy as np

import fills93 as f
import market92 as m
from panel93 import OUT


def capacity(buy_quote,scenario):
    delay,share,buy,_=f.rates(scenario)
    m.check(buy_quote.ndim==2 and buy_quote.shape[1]==1440 and
            np.isfinite(buy_quote).all() and (buy_quote>=0).all(),"Invalid turnover")
    turnover=buy_quote[:,f.DECISIONS+delay]
    return np.minimum(f.TICKET,turnover*share*buy)


def run():
    manifest=m.OUT/"verified.json"
    identity=m.digest(manifest)
    files=json.loads(manifest.read_text())
    m.check(files["sources"]==m.sources() and files["columns"]==list(m.COLUMNS),"Unverified data")
    counts=defaultdict(lambda:np.zeros(5))
    for asset in m.ASSETS:
        for month in sorted({d[:7] for d in m.DAYS}):
            days=[d for d in m.DAYS if d[:7]==month]
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==files["files"][path.name],"Unexpected minute block")
            with np.load(path,allow_pickle=False) as z:
                m.check(tuple(z["columns"])==m.COLUMNS and z["asset"].item()==asset and
                        z["days"].tolist()==days,"Misaligned prices")
                x=z["values"][int(days[0]==m.DAYS[0]):,:,m.COLUMNS.index("buy_quote")]
            for name in f.PLAN["scenarios"]:
                paid=capacity(x,name)
                missed=np.count_nonzero(paid==0)
                full=np.count_nonzero(paid>=f.TICKET-1e-8)
                values=np.array([paid.size,full,paid.size-full-missed,missed,paid.sum()])
                for key in ("all",asset,month):
                    counts[name,key]+=values
    result=[]
    for (name,key),(n,full,partial,missed,paid) in sorted(counts.items()):
        m.check(n==full+partial+missed and n>0,"Unbalanced alternatives")
        if key=="all":
            m.check(n==len(m.ASSETS)*(len(m.DAYS)-1)*len(f.DECISIONS),"Incomplete dates")
        result.append([name,key,int(n),int(full),int(partial),int(missed),paid/n,full/n,missed/n])
        if key=="all" or (name=="normal" and key in m.ASSETS):
            print(*result[-1])
    m.check(identity==m.digest(manifest),"Inputs changed")
    OUT.mkdir(parents=True,exist_ok=True)
    path=OUT/"capacity.csv"
    m.save_csv(path,"scenario group attempts full partial missed average_usdc full_rate miss_rate",result)
    m.atomic(OUT/"capacity.json",json.dumps(dict(manifest=identity,report=m.digest(path),
             first=m.DAYS[1],last=m.DAYS[-1],ticket=f.TICKET,
             sources={k:m.digest(m.BASE/k) for k in ("fills93.py","liquidity93.py","plan40.json","intraday40.py")}),
             indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
