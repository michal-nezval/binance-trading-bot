"""Evaluate USDT-screened entry proposals against exact USDC trade prints."""
from functools import lru_cache
import json
import numpy as np
import fit157 as f
from fit157 import g,m,ROOT,LOAD,MODELS
from regime157 import e,ref

ARMS=("all",*MODELS)
EXITS=("learned","hour")


def version():
    return dict(f.version(),**{k:m.digest(m.BASE/k) for k in ("score157.py","reports/regime157/model.json")})


def read():
    saved=LOAD(ROOT/"model.json")
    m.check(saved["code"]==f.version() and saved["decisions"]==m.digest(ROOT/"decisions.csv"),"Changed screen")
    rows=f.read("decisions.csv")
    idx={(r["day"],r["model"]):r for r in rows}
    m.check(len(rows)==len(idx)==110,"Duplicate clock")
    for r in rows:
        m.check(r["model"] in MODELS and 0<=float(r["probability"])<=1 and
                (float(r["value"])>0)==int(r["take"]),"Invalid proposal")
    return idx


def screened(days,decisions,name):
    out={}
    for d,entry in days.items():
        signal=entry["signal"]
        if signal and name!="all":
            r=decisions[d,name]
            m.check((r["asset"],int(r["minute"]))==(signal["asset"],signal["immediate"]),"Wrong pairing")
            if r["take"]=="0":
                signal=None
        out[d]=dict(signal=signal)
    return out


def evaluate(groups,bounds):
    errors=[]
    for w,period in groups.items():
        for sc,arms in period["learned"].items():
            for kind,stats in arms["regime"].items():
                if stats["net"]<=0 or stats["net"]<arms["all"][kind]["net"] or stats["halt"] or stats["residual"]:
                    errors.append("/".join((w,sc,kind)))
    if groups["combined"]["learned"]["normal"]["regime"]["standard"]["filled"]<30:
        errors.append("sample")
    for name,row in bounds.items():
        if row["low"]<=0:
            errors.append(name)
    return errors


def run():
    code=version()
    decisions=read()
    prior=LOAD(ref.ROOT/"result.json")
    m.check(prior["code"]==ref.version() and LOAD(ref.ROOT/"audit.json")["source"]==m.digest(ref.ROOT/"result.json"),
            "Unverified baseline")
    blocks,books,x,models=e.inputs()
    @lru_cache(None)
    def trade(exit_name,day,at,cap,sc):
        book,key=books[day]
        m.check(at==key[1],"Changed clock")
        return e.checked(book,cap,e.RULES[sc],exit_name,key,x,models)
    daily=[]
    orders=[]
    groups={}
    pnl={}
    checked=0
    for w,days in blocks.items():
        groups[w]={}
        for sale in EXITS:
            def fetch(*args):
                return trade(sale,*args)
            period=groups[w][sale]={}
            for sc in e.RULES:
                arms=period[sc]={}
                for name in ARMS:
                    events=screened(days,decisions,name)
                    main=e.z.replay(events,fetch,500,sc)
                    omit=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
                    alt=e.z.replay(events,fetch,500,sc,omit)
                    checked+=e.capacity.verify(events,{("500",sc,"standard"):main,("500",sc,"ex3"):alt})
                    arms[name]={}
                    for kind,acc in (("standard",main),("ex3",alt)):
                        stats=e.z.describe(acc)
                        if name=="all":
                            baseline=prior["groups"][w][sc]["arms"][sale]["500"][kind]
                            m.check(all(baseline[k]==v for k,v in stats.items()),"Different baseline")
                        arms[name][kind]=stats
                        key=(w,sale,sc,name,kind)
                        daily.extend((*key,d,v) for d,v in acc.daily.items())
                        orders.extend((*key,d,at,k,cap,int(filled),net) for d,at,k,_,_,_,cap,filled,net in acc.orders)
                    if (w,sale,sc)==("combined","learned","normal"):
                        pnl[name]=list(main.daily.values())
                if w=="combined":
                    print(sale,sc,[(k,round(v["standard"]["net"],2),v["standard"]["filled"],
                                     round(v["ex3"]["net"],2)) for k,v in arms.items()],flush=True)
    bounds={k:e.r.perf.bootstrap(pnl["regime"],pnl[k])["vs_price"] for k in ("all","depth")}
    bounds["cash"]=e.r.perf.bootstrap(pnl["regime"],pnl["all"])["vs_cash"]
    # Probability is conditional on a purchase. Use identical fills for both time assumptions.
    pairs={}
    for day,(_,(_,at,k)) in books.items():
        tx=[trade("hour",day,at,500,sc) for sc in ("normal","late")]
        if all(tx):
            pairs[day]=[v.net/v.paid for v in tx]
    y=np.array(list(pairs.values()))
    diagnostics={}
    for name in MODELS:
        rows=[decisions[d,name] for d in pairs]
        pred={"win":f.column(rows,"probability"),"value":f.column(rows,"value")}
        diagnostics[name]=f.metrics(pred,y[:,0],y[:,1],np.ones(len(y)))
    errors=evaluate(groups,bounds)
    m.check(code==version(),"Changed evidence")
    header="window sale cost model kind day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"minute asset cap filled net",orders)
    files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")}
    info=dict(code=code,groups=groups,bounds=bounds,errors=errors,diagnostics=diagnostics,checked=checked,files=files)
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(bounds,diagnostics,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
