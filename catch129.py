"""Learn the normal response to two market leaders, using completed historical days only."""
import json
import numpy as np
import breakout100 as bars
from breakout100 import a,m,o
from performance95 import bootstrap

ROOT=m.BASE/"reports/catch129"
DAYS=m.DAYS[28:]
SPLIT=DAYS.index("2026-04-01")
WINDOWS=dict(older=slice(0,SPLIT),recent=slice(SPLIT,len(DAYS)),all=slice(0,len(DAYS)))
SLOTS=np.arange(4,268)
GRID=np.arange(3,288,3)
COST=float(np.log(o.f.rates("normal")[2]/o.f.rates("normal")[3]))
ARMS=("lag","front","raw","btc","eth")
HORIZONS=(1,3,12)


def version():
    return dict(bars.version(),**{k:m.digest(m.BASE/k) for k in ("plan129.json","catch129.py",
            "performance95.py","reports/market92/verified.json")})


def betas(past):
    m.check(past.shape==(28,288,8,3),"28 complete days required")
    price=past[...,1]
    traded=past[...,2]>0
    moves=np.log(price[:,GRID]/price[:,GRID-3])
    clear=traded[:,GRID]&traded[:,GRID-3]
    valid=clear[...,2:]&clear[...,:2].all(-1,keepdims=True)
    leader=moves[...,:2].mean(-1,keepdims=True)
    denom=(valid*leader**2).sum((0,1))
    count=valid.sum((0,1))
    m.check((denom>0).all() and (count>=100).all(),"Not enough active price pairs")
    return (valid*leader*moves[...,2:]).sum((0,1))/denom,count


def detect(day,beta):
    # The last observation in slot t is at t*5 minutes exclusive.
    grid=SLOTS[SLOTS<=len(day)]
    now,base=day[grid-1],day[grid-4]
    traded=((now[...,2]>0)&(base[...,2]>0)).all(1)
    ratio=now[...,1]/base[...,1]
    joint=traded&(ratio[:,:2]>=1.01).all(1)
    moves=np.log(ratio)
    gap=moves[:,:2].mean(1,keepdims=True)*beta-moves[:,2:]
    found=joint&(gap.max(1)>=2*COST)
    result=[]
    for i in np.flatnonzero(found):
        roles=(2+int(gap[i].argmax()),2+int(gap[i].argmin()),2+int(moves[i,2:].argmin()),0,1)
        result.append((int(grid[i]),roles,moves[i],gap[i]))
    return int(joint.sum()),result


def run():
    code=version()
    m.check(m.ASSETS[:2]==("BTC","ETH") and len(m.ASSETS)==8 and o.f.STEP==5,"Wrong leader clock")
    panel=bars.bars().reshape(len(m.DAYS),288,8,3)
    weights=[]
    records=[]
    total=0
    for i,date in enumerate(DAYS,28):
        beta,support=betas(panel[i-28:i])
        weights.extend((date,m.ASSETS[j+2],beta[j],support[j],m.DAYS[i-28],m.DAYS[i-1]) for j in range(6))
        count,events=detect(panel[i],beta)
        total+=count
        for t,roles,moves,gap in events:
            k=roles[0]
            records.append((date,t*5,*(m.ASSETS[g] for g in roles),moves[0],moves[1],moves[k],beta[k-2],gap[k-2]))
    m.check(version()==code,"Changed files")
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"signals.csv","day minute lag front raw btc eth btc_log eth_log alt_log beta gap",records)
    m.save_csv(ROOT/"weights.csv","day asset beta pairs begin end",weights)
    info=dict(code=code,verified=a.verified(),files={k:m.digest(ROOT/k) for k in ("weights.csv","signals.csv")},
              days=len(DAYS),joint=total,events=len(records),active=len(set(row[0] for row in records)))
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    print(DAYS[0],DAYS[-1],len(DAYS),total,len(records),info["active"])


if __name__=="__main__":
    m.lower_priority()
    run()
