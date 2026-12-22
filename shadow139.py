"""Compare exits on the same recorded proposals. All settlements are simulations."""
import json
from hashlib import sha256
from zipfile import ZipFile
import numpy as np
import execution135 as e
import paths134 as p
import observe105 as w
import settle105 as upstream
from observe105 import m, ASSETS, DAY, START
from market import utc

ROOT=m.BASE/"data/forward139"
OUT=m.BASE/"reports/forward139"
FIT=p.ROOT/"fit.json"
INITIAL=e.q.INITIAL
ARMS=((500,"learned"),(500,"hour"),(500,"ten"),(125,"hour"),(125,"learned"))
CASES={f"{size}_{name}_{sc}":(size,name,sc) for size,name in ARMS for sc in e.RULES}
MAIN="500_learned_normal"
FIELDS="asset minute budget first trigger sale last paid qty left gross fees slip net reason".split()


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":")).encode()).hexdigest()


def version(create=False):
    files=("shadow139.py","forward139.py","plan139.json","execution135.py","size111.py",
           "execution108.py","check108.py","liquidate134.py","paths134.py","replay134.py",
           "plan111.json","plan134.json","plan135.json","reports/paths134/fit.json",
           "reports/size135/result.json","reports/size135/audit.json")
    hashes={k:m.digest(m.BASE/k) for k in files}
    m.check(json.loads((e.ROOT/"audit.json").read_text())["source"]==hashes["reports/size135/result.json"],
            "Unverified historical account")
    m.check(m.stamp(json.loads((m.BASE/"plan139.json").read_text())["start"])==START,"Start changed")
    current=dict(source=w.version(),files=hashes,begin=START)
    pin=OUT/"frozen.json"
    if create and not pin.exists():
        m.check(w.millis()<START,"Observation has started")
        OUT.mkdir(exist_ok=True,parents=True)
        with pin.open("x",encoding="utf-8") as file:
            json.dump(current,file,indent=2)
    m.check(json.loads(pin.read_text())==current,"Inputs changed")
    return m.digest(pin),current["source"]


def step(prior,size,name,sc,key,book,x,models):
    res=dict(cash=INITIAL,peak=INITIAL,drawdown=0.,halt="")
    if prior:
        res.update({k:prior[k] for k in res})
    res.update(submitted=0,net=0.,trade=None)
    if not key or res["halt"]:
        return res
    day,t,asset=key
    cap=min(size,res["cash"]*(size/INITIAL))
    res["submitted"]=1
    tx=e.checked(book,cap,e.RULES[sc],name,key,x,models)
    if not tx:
        return res
    m.check(tx.paid<=cap<=res["cash"],"Overspent")
    equity=res["cash"]+tx.marks
    peak=np.maximum.accumulate(np.r_[res["peak"],equity])[1:]
    res["drawdown"]=max(res["drawdown"],float((1-equity/peak).max()))
    res["peak"]=float(peak[-1])
    res["cash"]+=tx.net
    res["net"]=tx.net
    res["trade"]=dict(asset=asset,minute=t,budget=cap,**{k:getattr(tx,k) for k in FIELDS[3:]})
    if tx.left or res["drawdown"]>=e.q.HALT:
        res["halt"]=("inventory" if tx.left else "drawdown")+" "+day
    return res


def compare(actual,expected):
    for k in ("submitted","halt"):
        m.check(actual[k]==expected[k],"Different control "+k)
    for k in ("cash","net","peak","drawdown"):
        e.match(actual[k],expected[k])
    a,b=actual["trade"],expected["trade"]
    m.check(bool(a)==bool(b),"Different control fill")
    if a:
        for k in FIELDS:
            if k in ("asset","reason","minute","first","trigger","sale","last"):
                m.check(a[k]==b[k],"Different control "+k)
            else:
                e.match(a[k],b[k])


def features(raw,key):
    date,t,asset=key
    k=ASSETS.index(asset)
    return {(*key,age):p.features(raw[:t+age],t,k) for age in p.AGES}


def inputs(source,rows,frozen):
    day=source["day"]
    date=utc(day)[:10]
    def local(asset,kind):
        path=upstream.ARCHIVE/f"{asset}USDC-{kind}-{date}.zip"
        m.check(asset in ASSETS and path.resolve().parent==upstream.ARCHIVE.resolve()
                and str(path) in source["inputs"] and m.digest(path)==source["inputs"][str(path)],
                "Unverified archive "+path.name)
        return path
    bars=[]
    for asset in ASSETS:
        path=local(asset,"1m")
        with ZipFile(path) as z:
            bars.append(w.feed.parse(z.read(path.stem+".csv"),day,day+DAY))
    raw=np.stack(bars,axis=1)
    result=upstream.reconcile(day,rows,raw,frozen)
    m.check(all(source[k]==v for k,v in result.items()),"Different recorded entry or gaps")
    prop=result["selected"]
    if not prop:
        return None,None,{}
    asset=prop["asset"]
    path=local(asset,"trades")
    ref=dict(path=str(path),sha=source["inputs"][str(path)],day=date,asset=asset)
    candles=raw[:,ASSETS.index(asset)]
    book=w.o.f.Market(upstream.tape(ref,candles),candles[:,3])
    key=date,prop["minute"],asset
    return key,book,features(raw,key)


def settle(source,rows,frozen,prior,models):
    key,book,x=inputs(source,rows,frozen)
    states={label:step(prior.get(label),*case,key,book,x,models) for label,case in CASES.items()}
    for sc in w.o.SCENARIOS:
        compare(states["125_hour_"+sc],source["accounts"][sc])
    return states
