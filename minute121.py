"""Independent reconstruction of the extra 30 fields from eight past minute columns."""
import json
import numpy as np
from sources121 import ROOT,MINUTE,CLASSIC,h,m,a,d,t,ids,version

FIELDS=MINUTE[len(CLASSIC):]
CACHE=m.BASE/"data/minute121"


def ratio(x,y):
    return np.divide(x,y,out=np.zeros_like(x),where=y>0)


def extra(previous,day):
    m.check(day.shape==previous.shape==(1440,d.W,8),"Only minute sources allowed")
    x=np.concatenate((previous[-60:],day))
    stop=60+np.arange(t.K)*5
    current=x[stop-1]
    result=[]
    for minutes in (1,5,15,60):
        window=x[stop[:,None]+np.arange(-minutes,0)]
        close=current[...,3]
        ret=np.log(close/window[:,0,:,0])
        span=np.log(window[...,1].max(1)/window[...,2].min(1))
        base,volume,count,bought=window[...,4:8].sum(1).transpose(2,0,1)
        pressure=ratio(2*bought-volume,volume)
        result.extend((ret,span,ratio(close*base-volume,volume),np.log1p(volume),pressure,
                       (window[...,6]>0).mean(1),ret-np.median(ret,axis=1,keepdims=True)))
        if minutes==5:
            tail=(ratio(5*current[...,5],volume),pressure-np.median(pressure,axis=1,keepdims=True))
    out=np.stack(result+list(tail),axis=-1).astype(np.float32)
    m.check(out.shape==(t.K,d.W,len(FIELDS)) and np.isfinite(out).all(),"Missing minute fields")
    return out


def run():
    code=version()
    CACHE.mkdir(exist_ok=True,parents=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    dirs=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    out=np.empty((len(h.DAYS)-1,t.K,d.W,len(FIELDS)),np.float32)
    previous=None
    for month in sorted({day[:7] for day in h.DAYS}):
        days=[day for day in h.DAYS if day[:7]==month]
        panel=h.load_month(month,days,dirs,verified)
        for day,current in zip(days,panel,strict=True):
            if previous is not None:
                out[h.DAYS.index(day)-1]=extra(previous,current)
            previous=current
        if month.endswith(("01","07")):
            print(month,flush=True)
    cols=ids("minute62")[len(CLASSIC):]
    m.check(tuple(d.LOCAL[j] for j in cols)==FIELDS and h.DAYS[-len(a.DAYS):]==a.DAYS,"Clock or columns")
    expected=d.predictors()[:,:t.K]
    np.testing.assert_array_equal(out[-len(a.DAYS):],np.take(expected,cols,axis=-1))
    m.check(version()==code,"Sources changed")
    sha=d.train95.save(CACHE/"extra.npz",days=h.DAYS[1:],assets=m.ASSETS,fields=FIELDS,values=out)
    m.atomic(ROOT/"minutes.json",json.dumps(dict(code=code,sha=sha,script=m.digest(m.BASE/"minute121.py"),
        shape=out.shape,verified=len(a.DAYS)*t.K*d.W*len(FIELDS)),indent=2))
    print(out.shape,flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
