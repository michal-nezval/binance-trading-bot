"""Expand day-continuation labels with historical, strictly out-of-time proposal forecasts."""
from pathlib import Path
import json
import numpy as np
from history75 import (OUT,RULES,source_files,corpus,NAMES,ASSETS,DAY,stamp,months,LEFT,DATES,utc,
                       digest,check,save_csv,lower_priority,atomic,read,original)
from branches74 import OUT as BRANCHES,INDEX,Account,compare,PLAN,rates,barrier
from examples51 import CACHE,SWITCH,raw_month,digest_raw,TICKET
from minute61 import sell_time
from audit62 import minute

FEATURES = tuple(RULES["features"])


def context(p,x,i,a,when):
    seen = p[max(0,i-4):i].max(1)>0
    inputs = [p[i,a],*[x[i,a,NAMES.index(f)] for f in FEATURES[1:-2]],int(seen.sum()),when-15*i]
    check(0<=inputs[-1]<15 and np.isfinite(inputs).all(),"Invalid inputs")
    return inputs


def execute_old(day,a,i,budget,s,mark,*,when):
    delay,share,buy,sell = rates(s)
    first = when+delay
    check(i*15<=when<first<i*15+15,"Late confirmation")
    px,vol = day[first,a,:2]
    paid = min(budget,vol*share*buy)
    if paid<=0 or budget<PLAN["minimum_submitted"]:
        return None
    qty = paid/(px*buy)
    close = day[:,a,3]
    trigger,reason = sell_time(close,15*i,px)
    sale = trigger+delay
    marks = list(qty*close[first:sale]*sell-paid)
    left,received = qty,0.
    for j in range(sale,1440):
        price,_,turnover,c = day[j,a]
        size = min(left,share*turnover/price)
        received += size*price
        left -= size
        marks.append((received+left*c)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    marks[-1] = received*sell-paid
    return first,j,reason,paid,qty,left,received,marks[-1],marks


def earlier(day,prior,now,p,x,y,method):
    accepted = np.zeros_like(p)
    observed = {}
    for i in np.flatnonzero(p.max(1)>0):
        i = int(i)
        a = int(p[i].argmax())
        when = 15*i
        if method=="up":
            raw = np.zeros((1440,7))
            raw[:,3] = day[:,a,3]
            raw[:,6] = day[:,a,1]+day[:,a,2]
            side,when = barrier(prior[a],raw,15*i,1)
            if side!="up":
                continue
        accepted[i,a] = p[i,a]
        observed[i] = when
    def place(panel,a,i,budget,s,mark):
        return execute_old(panel,a,i,budget,s,mark,when=observed[i])
    def suffix(i):
        scores = accepted.copy()
        scores[:i] = 0.
        account = Account("USDT" if now<stamp(SWITCH+"-01") else "USDC","normal")
        account.day(now,scores,day,order=place)
        return account
    for i,when in observed.items():
        decision = utc(now+900000*i)
        a = int(accepted[i].argmax())
        take,wait = suffix(i),suffix(i+1)
        filled = bool(take.trades and take.trades[0][2]==decision)
        single = take.trades[0][-1] if filled else 0.
        if not filled:
            compare(take.cash,wait.cash)
        if method=="market":
            compare(single*10000/TICKET,y[i,a])
        yield [method,decision,ASSETS[a],take.q,"minute",*context(p,x,i,a,when),int(filled),
               single,take.days[now],wait.days[now],take.cash-wait.cash,int(bool(take.halt or wait.halt))]


def sources():
    return {f:digest(Path(f)) for f in ("dataset75.py","minute61.py","branches74.py",
            "confirm72.py","plan75.json","plan40.json",str(OUT/"earlier.json"),str(BRANCHES/"result.json"))}


def main():
    lower_priority()
    before = sources()
    meta = json.loads((OUT/"earlier.json").read_text())
    check(meta["sources"]==source_files() and meta["scores"]==digest(OUT/"earlier.npz"),"Changed proposals")
    record = json.loads((BRANCHES/"result.json").read_text())
    check(record["branches"]==digest(BRANCHES/"branches.csv") and record["code"]==digest(Path("branches74.py"))
          and record["manifest"]==digest(INDEX),"Stale continuation labels")
    with np.load(OUT/"earlier.npz",allow_pickle=False) as history:
        dates,p = history["t"],history["scores"]
    with corpus() as data:
        t,x,y = (data[k] for k in ("t","x","y"))
    np.testing.assert_array_equal(t[(t>=dates[0])&(t<LEFT)],dates)
    manifest = json.loads((CACHE/"manifest.json").read_text())["files"]
    rows = []
    prev = None
    for m in months("2022-12","2025-01"):
        raw = raw_month(m)[0]
        check(digest_raw(raw)==manifest[m]["source"],"Changed candles")
        start = stamp(m+"-01")
        for d in np.flatnonzero((dates>=start)&(dates<start+len(raw)*DAY)&(p.max((1,2))>0)):
            now = int(dates[d])
            j = (now-start)//DAY
            k = int(np.searchsorted(t,now))
            prior = raw[j-1,-1,:,3] if j else prev
            check(prior is not None and np.isfinite(prior).all(),"Missing prior close")
            for method in ("market","up"):
                rows.extend(earlier(raw[j],prior,now,p[d],x[k],y[k],method))
        prev = raw[-1,-1,:,3].copy()
    check(sum(r[0]=="market" for r in rows)==(p.max(2)>0).sum(),"Lost historical opportunities")
    later = original()
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    for r in read("branches.csv",BRANCHES):
        if r["mode"]!="flat" or r["scenario"]!="normal":
            continue
        day = stamp(r["decision"][:10])
        d,i = (day-LEFT)//DAY,minute(r["decision"])//15
        a = ASSETS.index(r["asset"])
        features = context(later[d],x[np.searchsorted(t,day)],i,a,minute(r["observed"]))
        compare(features[0],r["forecast_bp"])
        rows.append([r["method"],r["decision"],r["asset"],"USDC","prints",*features,int(r["filled"]),
                    *[float(r[k]) for k in ("single","take_net","wait_net","advantage")],
                    int(bool(r["take_halt"] or r["wait_halt"]))])
    rows.sort(key=lambda r:(r[1],r[0]))
    check(before==sources(),"Sources changed")
    file = OUT/"examples.csv"
    save_csv(file,"method decision asset quote execution "+" ".join(FEATURES)+" filled single take_net wait_net advantage halted",rows)
    atomic(OUT/"examples.json",json.dumps(dict(data=digest(file),sources=before),indent=2))
    for name in ("market","up"):
        for yr in range(2023,2027):
            part = [r for r in rows if r[0]==name and r[1].startswith(str(yr))]
            print(name,yr,len(part),len(set(r[1][:10] for r in part)),sum(r[-1] for r in part))


if __name__=="__main__":
    main()
