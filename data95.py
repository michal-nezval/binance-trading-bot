"""Audited market observations and seller examples. Future outcomes stay outside X."""
import csv
import json

import numpy as np

import model95 as a
import positions95 as p
from model95 import m,o,panel,book


WIDTH=len(m.ASSETS)
SLOTS=288
PER_DAY=WIDTH*SLOTS


def index(day,slot,asset):
    day,slot,asset=np.broadcast_arrays(day,slot,asset)
    m.check(all(np.issubdtype(x.dtype,np.integer) for x in (day,slot,asset)) and
            ((day>=0)&(day<len(a.DAYS))&(slot>=0)&(slot<SLOTS)&(asset>=0)&(asset<WIDTH)).all(),
            "Invalid observation index")
    return (day.astype(np.int64)*SLOTS+slot)*WIDTH+asset


def load_inputs():
    info=a.ready94.load(panel.OUT/"inputs.json")
    price=np.empty((PER_DAY*len(a.DAYS),len(a.PRICE)),np.float32)
    for month in sorted({d[:7] for d in a.DAYS}):
        days=[d for d in a.DAYS if d[:7]==month]
        start=a.DAYS.index(days[0])*PER_DAY
        path=panel.CACHE/(month+".npz")
        m.check(info["outputs"][path.name]==m.digest(path),"Changed price panel")
        with np.load(path,allow_pickle=False) as src:
            a.ready94.clock(src["t"],days)
            m.check(tuple(src["fields"])==a.PRICE and tuple(src["assets"])==m.ASSETS,"Bad price schema")
            price[start:start+PER_DAY*len(days)]=src["x"].reshape(-1,len(a.PRICE))
    path=book.ROOT/"book.npz"
    m.check(m.digest(path)==a.ready94.load(book.OUT/"inputs.json")["digest"],"Changed L2 panel")
    with np.load(path,allow_pickle=False) as src:
        a.ready94.clock(src["t"].reshape(-1,SLOTS),a.DAYS)
        m.check(tuple(src["fields"])==a.BOOK and tuple(src["assets"])==m.ASSETS,"Bad L2 schema")
        levels=src["x"].reshape(len(price),len(a.BOOK))
    m.check(np.isfinite(price).all() and not np.isinf(levels).any(),"Corrupt observations")
    np.testing.assert_array_equal(price[:,a.PRICE.index("asset")].reshape(-1,WIDTH),
                                  np.broadcast_to(np.arange(WIDTH),(len(price)//WIDTH,WIDTH)))
    return price,levels


class Archive:
    def __init__(self):
        self.ready=a.verified()
        self.price,self.levels=load_inputs()
        self.available=np.isfinite(self.levels[:,0])
        self.risk=np.maximum(self.price[:,a.PRICE.index("atr14")].astype(float),a.SPEC["risk_floor"])
        self.marks=np.empty((len(a.DAYS),WIDTH,o.N))
        hashes=a.ready94.load(m.OUT/"verified.json")["files"]
        for month in sorted({d[:7] for d in a.DAYS}):
            days=[d for d in m.DAYS if d[:7]==month]
            skip=int(days[0]==m.DAYS[0])
            start=a.DAYS.index(days[skip])
            for k,asset in enumerate(m.ASSETS):
                path=m.CACHE/f"{asset}USDC-{month}.npz"
                m.check(m.digest(path)==hashes[path.name],"Changed close history")
                self.marks[start:start+len(days)-skip,k]=p.market_data(path,days)[skip:]
        a.ready94.labels()
        with (o.OUT/"ledger.csv").open(newline="") as src:
            self.ledger={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
        m.check(self.ready==a.verified(),"Input binding changed")

    def outcome(self,d,k):
        day,asset=a.DAYS[d],m.ASSETS[k]
        return o.read(day,asset,self.ledger[day,asset])

    def x(self,indices,arm,state=None):
        m.check(arm in a.ARMS and indices.ndim==1 and
                ((indices>=0)&(indices<len(self.price))).all(),"Invalid observation rows")
        parts=[self.price[indices]]
        if arm=="book":
            m.check(self.available[indices].all(),"Missing book must use price forecast")
            parts.append(self.levels[indices])
        if state is not None:
            m.check(state.shape==(len(indices),len(p.STATE)) and np.isfinite(state).all(),"Bad state")
            parts.append(state)
        return np.ascontiguousarray(np.concatenate(parts,axis=1),dtype=np.float32)


def seller_examples(archive):
    """Two predetermined ages at most. Only inventory still held at the cutoff can be sampled."""
    ids,states,values=[],[],[]
    for d,day in enumerate(a.DAYS):
        for k,asset in enumerate(m.ASSETS):
            data=archive.outcome(d,k)
            _,t,x,y=p.seller_samples(day,asset,archive.marks[d,k],data)
            ids.append(index(d,t,k))
            states.append(x)
            values.append(y)
    return np.concatenate(ids),np.concatenate(states),np.concatenate(values)


def buyer_examples(net):
    """Map past out-of-time seller paths to the buy clock, retaining zero for misses."""
    start=a.folds("sell")[0].test.start
    expected=(len(a.DAYS)-start,WIDTH,o.N)
    m.check(net.shape==expected and np.isfinite(net).all(),"Unresolved buyer labels")
    day,asset,t=np.ogrid[start:len(a.DAYS),:WIDTH,:o.N]
    return index(day,t,asset).ravel(),None,net.ravel()/o.f.TICKET


def sample(archive,examples,period,arm):
    ids,state,values=examples
    days=ids//PER_DAY
    take=(days>=period.start)&(days<period.stop)
    if arm=="book":
        take&=archive.available[ids]
    use=ids[take]
    m.check(len(use)>0 and np.isfinite(values[take]).all(),"No complete labels in fold")
    x=archive.x(use,arm,None if state is None else state[take])
    return x,values[take]/archive.risk[use],days[take]
