"""Temporal folds and probability calibration for the isolated historical experiment."""
from dataclasses import dataclass
import json

import numpy as np

import ready94
from ready94 import m,book,panel,o


PLAN=m.BASE/"plan95.json"
SPEC=json.loads(PLAN.read_text())
OUT=m.BASE/"reports/decision95"
CACHE=m.BASE/"data/decision95"
DAYS=m.DAYS[1:]
DATE=np.array([m.stamp(day) for day in DAYS],dtype=np.int64)
DAY=book.DAY
ARMS=("price","book")
PRICE=panel.s.FIELDS
BOOK=book.FIELDS
BIN_EDGES=np.array([0,.1,.2,.3,.4,.5,.6,.7,.75,.8,.9,1.])


def verified():
    """Keep actual fitting inaccessible before all matching data audits finish."""
    m.check(ready94.load(book.OUT/"status.json")["state"]=="ready","Await complete audited inputs")
    path=book.OUT/"ready.json"
    info=ready94.load(path)
    m.check(info["days"]==len(DAYS) and info["attempts"]==len(DAYS)*o.N*len(m.ASSETS) and
            info["price_features"]==len(PRICE) and info["book_features"]==len(BOOK),"Changed data grid")
    for file,h in info["inputs"].items():
        m.check(m.digest(m.BASE/file)==h,f"Changed evidence {file}")
    return m.digest(path)


@dataclass(frozen=True)
class Split:
    start: str
    fit: slice
    calibration: slice
    test: slice


def folds(task):
    m.check(task in ("buy","sell") and np.all(np.diff(DATE)==DAY),"Invalid timeline")
    starts=SPEC[task+"_folds"]
    first=0 if task=="sell" else DAYS.index(SPEC["sell_folds"][0])
    m.check(m.stamp(SPEC["end"])==DATE[-1]+DAY,"Wrong experiment end")
    result=[]
    for begin,end in zip(starts,starts[1:]+[SPEC["end"]],strict=True):
        test=DAYS.index(begin)
        stop=DAYS.index(end) if end!=SPEC["end"] else len(DAYS)
        cal_end=test-1
        cal_start=cal_end-SPEC["calibration_days"]
        fit_end=cal_start-1
        m.check(first+60<=fit_end<cal_start<cal_end<test<stop,"Insufficient history")
        result.append(Split(begin,slice(first,fit_end),slice(cal_start,cal_end),slice(test,stop)))
    return result


def logit(p):
    x=np.clip(np.asarray(p,dtype=float),1e-6,1-1e-6)
    return np.log(x)-np.log1p(-x)


def sigmoid(x):
    return 1/(1+np.exp(-np.clip(x,-40.,40.)))


@dataclass(frozen=True)
class Calibration:
    intercept: float
    slope: float
    prior: float
    support: int

    def apply(self,raw):
        p=np.asarray(raw,dtype=float)
        m.check(np.isfinite(p).all() and ((0<=p)&(p<=1)).all(),"Invalid binary prediction")
        if self.slope==0:
            return np.full_like(p,self.prior)
        return sigmoid(self.intercept+self.slope*logit(p))


def calibrate(raw,labels):
    """Monotone two-parameter logistic recalibration. Only call on the earlier calibration block."""
    raw=np.asarray(raw,dtype=float)
    y=np.asarray(labels,dtype=float)
    m.check(raw.ndim==1 and raw.shape==y.shape and len(y)>0 and
            ((raw>=0)&(raw<=1)).all() and np.isin(y,[0.,1.]).all(),"Bad calibration data")
    prior=float(y.mean())
    constant=Calibration(float(logit(prior)),0.,prior,len(y))
    x=logit(raw)
    center=x.mean()
    x-=center
    if prior in (0,1) or np.mean(x*(y-prior))<=1e-12:
        return constant
    a,b=constant.intercept,0.
    # Damped Newton steps with a small fixed slope penalty bound separated samples.
    def loss(i,j):
        z=i+j*x
        return np.sum(np.logaddexp(0,z)-y*z)+.5*j*j
    for _ in range(40):
        p=sigmoid(a+b*x)
        w=p*(1-p)
        wx=np.sum(w*x)
        mat=np.array([[w.sum(),wx],[wx,(w*x*x).sum()+1.]])
        grad=np.array([(p-y).sum(),((p-y)*x).sum()+b])
        if np.max(abs(grad))<1e-7:
            break
        delta=np.linalg.solve(mat,grad)
        previous=loss(a,b)
        for level in range(25):
            da,db=delta*2.**(-level)
            if b-db>0 and loss(a-da,b-db)<previous:
                a,b=a-da,b-db
                break
        else:
            break
    return Calibration(float(a-center*b),float(b),prior,len(y)) if b>0 else constant


def reliability(probability,won,baseline,day):
    """Observation counts and distinct day counts. Do not treat repeated slots as independent."""
    p,y,base,t=(np.asarray(a).ravel() for a in (probability,won,baseline,day))
    m.check(p.shape==y.shape==base.shape==t.shape and len(p)>0 and
            np.isin(y,[0,1]).all() and ((p>=0)&(p<=1)&(base>=0)&(base<=1)).all(),
            "Invalid reliability inputs")
    group=np.searchsorted(BIN_EDGES[1:-1],p,side="right")
    bands=[]
    for i,(lo,hi) in enumerate(zip(BIN_EDGES,BIN_EDGES[1:])):
        hit=group==i
        n=int(hit.sum())
        bands.append([float(lo),float(hi),n,len(np.unique(t[hit])),
                      float(p[hit].mean()) if n else None,float(y[hit].mean()) if n else None])
    return dict(observations=len(p),days=len(np.unique(t)),brier=float(np.mean((p-y)**2)),
                base_brier=float(np.mean((base-y)**2)),bands=bands)


if __name__=="__main__":
    for stage in ("sell","buy"):
        for s in folds(stage):
            print(stage,s.start,*[(DAYS[k.start],DAYS[k.stop-1],k.stop-k.start)
                  for k in (s.fit,s.calibration,s.test)])
