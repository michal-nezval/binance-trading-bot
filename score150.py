"""Forward-only USDC timing comparison, with matched clocks and matched execution costs."""
from functools import lru_cache
import json
import train150 as u
from train150 import c,ROOT,LOAD,m,CAP,DAYS
from corpus150 import s,tr,e,f,prior

CLOCKS=("standard","early")
ARMS=(*CLOCKS,*u.METHODS)


def version():
    return dict(u.version(),**{k:m.digest(m.BASE/k) for k in ("score150.py","reports/prints150/fit.json")})


def choose(arm,row):
    m.check(arm in ARMS,"Bad policy")
    return arm if arm in CLOCKS else "early" if float(row[arm])>0 else "standard"


def read():
    fit=LOAD(ROOT/"fit.json")
    m.check(fit["code"]==u.version() and fit["sha"]==m.digest(ROOT/"predictions.csv"),"Changed forecasts")
    rows=u.read("predictions.csv")
    preds={(r["day"],int(r["minute"]),r["asset"]):r for r in rows}
    m.check(len(preds)==len(rows) and u.evaluate(rows)==fit["accuracy"],"Invalid predictions")
    return preds,fit["accuracy"]


def failures(stats,primary):
    errors=[]
    for metric,ref in (("mse","zero"),("brier","base")):
        if stats["flow"][metric]>=min(stats[ref],stats["approx"][metric]):
            errors.append(metric)
    for sc in prior.COSTS:
        result=primary[sc]["model"]
        for kind,stats in result["arms"]["flow"].items():
            if stats["net"]<=0 or stats["halt"] or stats["residual"]:
                errors.append(sc+"/"+kind+"/stability")
            for arm in CLOCKS:
                if stats["net"]<=result["arms"][arm][kind]["net"]:
                    errors.append(sc+"/"+kind+"/"+arm)
        if sc=="normal":
            for arm in CLOCKS:
                if result["vs"][arm]["low"]<=0:
                    errors.append(sc+"/interval/"+arm)
    return errors


def accounts(events,offers,trade,sc):
    paths={}
    entries={}
    count=0
    for arm in ARMS:
        def execute(day,t,cap,cost):
            return trade(day,t,cap,cost,choose(arm,offers[day]))
        main=paths[arm]=e.z.replay(events,execute,CAP,sc)
        omitted=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
        alt=e.z.replay(events,execute,CAP,sc,omitted)
        count+=e.capacity.verify(events,{(str(CAP),sc,"standard"):main,(str(CAP),sc,"ex3"):alt})
        entries[arm]=dict(full=e.z.describe(main),ex3=e.z.describe(alt))
    bounds={arm:s.base.bounds(paths["flow"],paths[arm]) for arm in ARMS if arm!="flow"}
    return paths,dict(arms=entries,vs=bounds),count


def run():
    code=version()
    preds,stats=read()
    schedule,x,models,_,files=e.prior.r.inputs()
    old=LOAD(s.ROOT/"result.json")
    initial,_=s.read()
    groups={}
    rows=[]
    choices=[]
    checked=ref=0
    @lru_cache(None)
    def market(day,k):
        return e.r.tape.read(day,k,files)
    @lru_cache(None)
    def order(key,cap,sc,seller,clock):
        return f.checked(market(key[0],key[2]),key,cap,e.RULES[sc],seller,x,models,f.CLOCKS[clock])
    for level in tr.LEVELS:
        blocks,keys=s.design(initial[level],schedule,level)
        events=blocks["prints"]
        offers={day:preds[keys[day]] for day in DAYS if day in keys}
        m.check(len(offers)==(20 if level=="broad3" else 59),"Changed event sample")
        for day,row in offers.items():
            choices.append((level,*keys[day],row["origin"],*(choose(arm,row) for arm in u.METHODS)))
        outputs=groups[level]={"fast":{arm:sum(choose(arm,r)=="early" for r in offers.values()) for arm in ARMS}}
        for sc in prior.COSTS:
            items=outputs[sc]={}
            for label,name in s.SELLERS.items():
                def trade(day,t,cap,cost,clock):
                    m.check(t==keys[day][1],"Clock drift")
                    return order(keys[day],cap,cost,name,clock)
                paths,result,n=accounts(events,offers,trade,sc)
                items[label]=result
                checked+=n
                for arm in CLOCKS:
                    for kind,v in result["arms"][arm].items():
                        expected=old["groups"][level]["prints"][sc][label]["arms"][arm][kind]
                        m.check(expected==v,"Changed 149 control")
                        ref+=1
                for arm,acc in paths.items():
                    for day,t,k,_,_,_,cap,filled,net in acc.orders:
                        rows.append((level,sc,label,arm,day,t,k,choose(arm,offers[day]),cap,int(filled),net))
                print(level,sc,label,[(k,round(v["full"]["net"],2),round(v["ex3"]["net"],2))
                                     for k,v in result["arms"].items()],flush=True)
        print(outputs["fast"])
    m.check(code==version() and ref==32,"Unverified control")
    m.save_csv(ROOT/"orders.csv","level cost seller arm day minute asset clock budget filled net",rows)
    m.save_csv(ROOT/"choices.csv","level day minute asset origin "+" ".join(u.METHODS),choices)
    errors=failures(stats,groups["broad3"])
    files={k:m.digest(ROOT/k) for k in ("orders.csv","choices.csv")}
    result=dict(code=code,files=files,groups=groups,checked=checked,references=ref,passed=not errors,errors=errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(errors)


if __name__=="__main__":
    m.lower_priority()
    run()
