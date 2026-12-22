"""Rebuild one aligned USDC minute-only history, with exact comparisons on the tick-era overlap."""
import json
import numpy as np
import shocks103 as archive
import periodic27_data as classic
import mapping119 as mapping
from mapping119 import m,a,d,K,u

CACHE=m.BASE/"data/history119"
ROOT=mapping.ROOT
DAYS=archive.dates("2024-04-01",archive.END)
NAMES=classic.NAMES


def version():
    return dict(mapping.version(),**{k:m.digest(m.BASE/k) for k in ("history119.py","shocks103.py",
           "periodic27_data.py","usdc28.py","minute_spot.py","reports/shocks103/signals.json")})


def features(previous,current):
    m.check(previous.shape==current.shape==(1440,d.W,8) and np.isfinite([previous,current]).all(),
            "Invalid minute input")
    x=np.concatenate((previous,current))
    # Match the full daily feature calculation of 93 before selecting the four-hour clock.
    ends=1440+np.arange(288)*5
    output=np.empty((288,d.W,len(NAMES)),np.float32)
    for k in range(3):
        slots=ends[k::3]
        raw=x[slots[0]-1440:slots[-1]]
        closed,_=classic.aggregate(raw.transpose(1,0,2))
        output[k::3]=classic.indicators(closed)
    m.check(np.isfinite(output).all(),"Nonfinite features")
    return output[:K]


def reconcile(official,tape):
    m.check(official.shape==tape.shape and np.isfinite(tape).all(),"Wrong overlap")
    for k in (0,1,2,3,6):
        np.testing.assert_array_equal(official[...,k],tape[...,k])
    for k in (4,5,7):
        np.testing.assert_allclose(tape[...,k],official[...,k],rtol=1e-10,atol=1e-7)
    return tape


def load_month(month,days,files,verified):
    values=[]
    for asset in m.ASSETS:
        if month=="2026-12":
            parts=[]
            for day in days:
                x,sha=m.candles(day,asset)
                m.check(sha==files[day+"-"+asset],"Different daily candles")
                parts.append(x)
            data=np.concatenate(parts)
        else:
            name=archive.usdc28.name(asset,month)
            data=archive.usdc28.read(asset,month)
            m.check(m.digest(archive.usdc28.ROOT/name)==files[name],"Different monthly candles")
        values.append(data)
    result=np.stack(values,axis=1).reshape(len(days),1440,d.W,8)
    m.check(np.isfinite(result).all(),"Unusable USDC month")
    # 92 uses sums of individual prints. Match that convention wherever available,
    # including the previous day of the first shared feature row.
    overlap=[day for day in days if day>=m.DAYS[0]]
    if overlap:
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==verified[path.name],"Changed verified minute file")
            with np.load(path,allow_pickle=False) as z:
                m.check(z["days"].tolist()==overlap and tuple(z["columns"])==m.COLUMNS
                        and z["asset"].item()==asset,"Misaligned minute evidence")
                section=result[-len(overlap):,:,k]
                section[:]=reconcile(section,z["values"][:,:,:8])
    return result


def read():
    info=a.ready94.load(ROOT/"history.json")
    path=CACHE/"panel.npz"
    m.check(info["code"]==version() and m.digest(path)==info["sha"],"Changed historical data")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS[1:] and tuple(z["assets"])==m.ASSETS
                and tuple(z["names"])==NAMES,"Incorrect grid")
        return z["features"],z["targets"]


def run():
    code=version()
    CACHE.mkdir(exist_ok=True,parents=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    blocks=archive.load()
    m.check(tuple(blocks["old_usdc"])+tuple(blocks["prints"])==DAYS
            and not any(v["excluded"] for k in ("old_usdc","prints") for v in blocks[k].values())
            and NAMES==a.PRICE[:32] and classic.ASSETS==m.ASSETS,"Bad inventory")
    files=a.ready94.load(archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    x=np.empty((len(DAYS)-1,K,d.W,len(NAMES)),np.float32)
    y=np.empty((len(DAYS)-1,K,d.W,3))
    previous=None
    for month in sorted({day[:7] for day in DAYS}):
        days=[day for day in DAYS if day[:7]==month]
        panel=load_month(month,days,files,verified)
        for day,current in zip(days,panel,strict=True):
            if previous is not None:
                x[DAYS.index(day)-1]=features(previous,current)
            previous=current
        lo=int(days[0]==DAYS[0])
        part=slice(DAYS.index(days[lo])-1,DAYS.index(days[-1]))
        for k in range(d.W):
            raw=panel[lo:,:,k]
            gross,printed=u.check115.returns(raw)
            paid=u.liquidity93.capacity(raw[:,:,7],"normal")[:,:K]
            y[part,:,k,0]=gross/10000.
            y[part,:,k,1]=paid/u.o.f.TICKET
            y[part,:,k,2]=printed
        if month.endswith(("01","07")):
            print(month,flush=True)
    m.check(DAYS[-len(a.DAYS):]==a.DAYS and np.isfinite(y).all(),"Wrong overlap")
    expected=d.predictors()[:,:K,:,:32]
    actual=x[-len(a.DAYS):]
    mismatch=np.argwhere(actual!=expected)
    np.testing.assert_array_equal(actual,expected)
    differences=[dict(day=a.DAYS[i],minute=int(j)*5,asset=m.ASSETS[k],field=NAMES[l],
                      value=float(actual[i,j,k,l]),reference=float(expected[i,j,k,l]))
                 for i,j,k,l in mismatch]
    print("Rounding differences",len(differences),differences[:4],flush=True)
    del expected
    np.testing.assert_array_equal(y[-len(a.DAYS):],u.targets())
    m.check(version()==code,"Changed sources")
    sha=d.train95.save(CACHE/"panel.npz",days=DAYS[1:],assets=m.ASSETS,names=NAMES,features=x,targets=y)
    info=dict(code=code,sha=sha,days=len(x),cases=int(np.prod(x.shape[:-1])),
              overlap=len(a.DAYS)*K*d.W,features=len(NAMES),rounding=differences)
    m.atomic(ROOT/"history.json",json.dumps(info,indent=2))
    print(info["cases"],info["overlap"])


if __name__=="__main__":
    m.lower_priority()
    run()
