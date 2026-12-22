"""Matched simulations on frozen broad2, broad3 and isolated calendars."""
from functools import lru_cache
import csv
import json
import numpy as np
import protect141 as p
from protect141 import e,m,ROOT,ARMS

WINDOWS=e.prior.WINDOWS
LOAD=e.a.ready94.load
PRIMARY="broad3_learned"


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan141.json","protect141.py","score141.py","fills141.py","capacity111.py",
        "execution135.py","check108.py","size111.py","fills93.py","account95.py","performance95.py",
        "reports/isolated140/signals.csv","reports/isolated140/result.json","reports/isolated140/audit.json",
        "reports/size135/result.json","reports/size135/audit.json","reports/paths134/fit.json",
        "reports/breadth132/tapes.json","reports/tape95/manifest.json","reports/tape100/manifest.json")}


def prepare():
    schedule,x,models,early,files=e.prior.r.inputs()
    groups={f"{kind}_{name}":{d:(d,t,m.ASSETS[k]) for d,g in schedule.items() if kind in g
                             for t,k in (g[kind],)} for kind in ("broad3","broad2") for name in ("learned","hour")}
    source=m.BASE/"reports/isolated140"
    m.check(LOAD(source/"audit.json")["source"]==m.digest(source/"result.json") and
            LOAD(source/"result.json")["files"]["signals.csv"]==m.digest(source/"signals.csv") and
            LOAD(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid controls")
    with (source/"signals.csv").open(newline="") as src:
        groups["isolated_hour"]={r["day"]:(r["day"],int(r["minute"]),r["asset"]) for r in csv.DictReader(src)
                                 if r["family"]=="isolated"}
    m.check([len(g) for g in groups.values()]==[55,55,144,144,17],"Incomplete data")
    books={}
    for g in groups.values():
        for d,t,asset in g.values():
            if (d,asset) in books:
                continue
            if d in WINDOWS["old_usdc"]:
                f=e.prior.r.f
                file=f.path(d,asset)
                book=f.tape.read(file,d,asset,early[file.name])
            else:
                book=e.r.tape.read(d,asset,files)
            books[d,asset]=book
    @lru_cache(None)
    def reference(key,cap,sc,name):
        book=books[key[0],key[2]]
        try:
            tx=p.check.checked(book,cap,e.RULES[sc],name,key,x,models)
        except ValueError as exc:
            raise ValueError((key,cap,sc,name)) from exc
        return tx,p.breach(book.sell,tx) if tx else None
    @lru_cache(None)
    def execute(key,cap,sc,name,arm):
        base,first=reference(key,cap,sc,name)
        return p.simulate(books[key[0],key[2]],base,e.RULES[sc],first,arm)
    return groups,execute


def account(events,keys,policy,arm,sc,execute,rows):
    def simulate(d,minute,cap,scenario):
        m.check(keys[d][1]==minute,"Selection changed")
        return execute(keys[d],cap,scenario,policy,arm)[0]
    acc=e.z.replay(events,simulate,500,sc)
    count=e.capacity.verify(events,{("500",sc,"standard"):acc})
    stats=acc.summary()
    changed=[]
    for d,t,asset,cap,tx in acc.ledger:
        cached,info=execute(keys[d],cap,sc,policy,arm)
        m.check(cached is tx,"Changed trade")
        rows.append((arm,d,t,asset,cap,tx.paid,tx.reason,tx.net,tx.sell_first,tx.sell_last,*info))
        if info[2]:
            changed.append(info)
    stats.update(worst_net=min(acc.daily.values()),worst5=sum(sorted(acc.daily.values())[:5]),
        stops=sum(tx.reason=="risk" for *_,tx in acc.ledger),changed=len(changed),
        tick=sum(v[-1] for v in changed),prevented_winners=sum(v[6]>0>=v[6]+v[7] for v in changed),
        earlier_than_nonrisk=sum(v[5]!="risk" for v in changed),benefit=sum(max(0.,v[7]) for v in changed),
        harm=sum(min(0.,v[7]) for v in changed),better=sum(v[7]>1e-8 for v in changed),
        worse=sum(v[7]<-1e-8 for v in changed))
    return stats,np.asarray(list(acc.daily.values())),count


def issues(groups):
    failures=[]
    for win,scenarios in groups[PRIMARY].items():
        for sc,section in scenarios.items():
            arms=section["arms"]
            fast,base=arms["tick5"],arms["base"]
            for k in ("net","worst_net","worst5","drawdown_pct"):
                sign=-1 if k=="drawdown_pct" else 1
                if sign*(fast[k]-base[k]) < -1e-8:
                    failures.append("/".join((win,sc,k)))
            if fast["halt"] or fast["residual"]:
                failures.append("/".join((win,sc,"halt")))
            if (win,sc)==("combined","normal"):
                if fast["changed"]<10:
                    failures.append("sample")
                if section["interval"]["low"]<=0:
                    failures.append("uncertain")
    return failures


def run():
    code=version()
    controls=LOAD(e.ROOT/"result.json")["groups"]
    isolated=LOAD(m.BASE/"reports/isolated140/result.json")["groups"]["combined"]
    cohorts,execute=prepare()
    data={}
    rows=[]
    daily=[]
    total=0
    for cohort,keys in cohorts.items():
        name=cohort.split("_")[-1]
        data[cohort]={}
        for win,days in WINDOWS.items():
            if cohort=="isolated_hour" and win!="prints":
                continue
            events={d:dict(signal=dict(immediate=keys[d][1],asset=keys[d][2]) if d in keys else None) for d in days}
            scenarios=data[cohort][win]={}
            for sc in e.RULES:
                arms={}
                series={}
                for arm in ARMS:
                    orders=[]
                    stats,pnl,n=account(events,keys,name,arm,sc,execute,orders)
                    rows.extend((cohort,win,sc,*r) for r in orders)
                    daily.extend((cohort,win,sc,arm,d,float(v)) for d,v in zip(days,pnl,strict=True))
                    total+=n
                    arms[arm]=stats
                    series[arm]=pnl
                ref=None
                if cohort.startswith("broad3"):
                    ref=controls[win][sc]["arms"][name]["500"]["standard"]
                if cohort=="isolated_hour":
                    ref=isolated[sc]["isolated"]["standard"]
                if ref:
                    m.check(all(arms["base"][k]==v for k,v in ref.items() if k in arms["base"]),"Control mismatch")
                interval=e.r.perf.bootstrap(series["tick5"],series["base"])["vs_price"]
                scenarios[sc]=dict(arms=arms,interval=interval)
                if sc=="normal":
                    print(cohort,win,arms["tick5"]["changed"],[round(arms[k]["net"],2) for k in ARMS],flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"trades.csv","cohort window scenario arm day minute asset budget paid reason net sell_first sell_last trigger_us sale_us changed original_trigger_us original_sale_us original_reason original_net difference tick",rows)
    m.save_csv(ROOT/"daily.csv","cohort window scenario arm day net",daily)
    errors=issues(data)
    m.check(code==version() and len(rows)==total,"Incomplete accounts")
    result=dict(code=code,groups=data,checked=total,distinct=execute.cache_info().currsize,errors=errors,
                passed=not errors,files={k:m.digest(ROOT/k) for k in ("trades.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(total,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
