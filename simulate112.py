"""BTCUSDC only. Exact trades for the main window, matched minute approximations for context."""
import json
import numpy as np
import pressure112 as p
from pressure112 import m,a,o,s,ROOT,TEST,OLDER,ARMS
import simulate100 as baseline
import audit100
import rebound103 as r
from rebound103 import q,tape,perf
from audit99 import match


def version():
    return {f:m.digest(m.BASE/f) for f in ("simulate112.py","reports/pressure112/signals.json",
            "plan100.json","audit100.py","audit99.py","simulate100.py","breakout100.py",
            "reports/market92/verified.json",*p.inputs(),*r.version(),*s.version())}


def verify(market,order,tx,sc):
    day,t,k,_,_,_,cap,filled,net=order
    m.check(k=="BTC" and filled==bool(tx),"Wrong fill")
    fields=dict(**vars(tx),budget=cap) if tx else None
    result,last=audit100.verify_trade(market,sc,t,cap,fields)
    match(net,result)
    if tx:
        m.check(last==tx.last and tx.trigger<=t+240,"Different exit")


def run_account(acc,day,at,book,verify_prints):
    if not acc.daily:
        m.check(acc.cash==q.INITIAL,"Nonempty account")
    blank=np.zeros((o.N,len(m.ASSETS)))
    scores=blank.copy()
    if at is not None:
        m.check(at in p.MINUTES,"Invalid purchase time")
        scores[at//5,m.ASSETS.index("BTC")]=1.
    start=acc.cash
    proposed=at is not None and not acc.halt and day not in acc.excluded
    before=len(acc.orders)
    acc.day(day,scores,blank,blank,lambda _:book,lambda k,t,st:baseline.hold(t,st))
    m.check(len(acc.orders)==before+int(proposed),"Wrong order count")
    if not proposed:
        match(acc.cash,start)
        return 0
    order=acc.orders[-1]
    m.check(order[:3]==(day,at,"BTC"),"Order alignment error")
    match(order[6],min(o.f.TICKET,start*o.f.PLAN["limit"]))
    tx=acc.ledger[-1][-1] if order[7] else None
    if verify_prints:
        verify(book,order,tx,acc.scenario)
    match(acc.cash-start,order[-1])
    return int(bool(tx))


def replay(days,signals,hashes,files,shocks):
    checked=0
    accounts={}
    release=tuple(day for day in days if day in shocks)
    for step in (0,1):
        active={}
        for arm in ARMS:
            for sc in o.SCENARIOS:
                if step:
                    scores=accounts[arm,sc,"standard"].daily
                    variants=dict(ex3=tuple(sorted(scores,key=scores.get,reverse=True)[:3]))
                else:
                    variants=dict(standard=(),no_shocks=release,diagnostic=())
                for kind,omit in variants.items():
                    active[arm,sc,kind]=q.Account(arm,sc,excluded=omit,
                        protected=kind!="diagnostic",diagnostics=False)
        for day in days:
            book=None
            if signals[day]:
                raw,h=m.candles(day,"BTC")
                m.check(h==hashes["BTCUSDC-1m-"+day[:7]+".zip"],"Changed USDC prices")
                if files:
                    book=tape.read(day,"BTC",files)
                    m.check(files[day+"-BTC.npz"][1]==h,"Changed tape")
                    np.testing.assert_array_equal(raw[:,3],book.close)
                else:
                    book=r.minutes(raw)
            for (arm,sc,kind),acc in active.items():
                checked+=run_account(acc,day,signals[day].get(arm),book,bool(files))
        accounts.update(active)
        print("replay",days[0],bool(files),step+1,checked,flush=True)
    return accounts,checked


def describe(accounts,days):
    groups={}
    for sc in o.SCENARIOS:
        arms={}
        for arm in ARMS:
            arms[arm]={}
            for (k,name,kind),acc in accounts.items():
                if name!=sc or arm!=k:
                    continue
                m.check(tuple(acc.daily)==days,"Day loss")
                stats=acc.summary()
                stats.update(early=sum(value for d,value in acc.daily.items() if d<"2026-04-01"),
                             recent=sum(value for d,value in acc.daily.items() if d>="2026-04-01"),
                             stops=sum(tx.reason=="risk" for *_,tx in acc.ledger),
                             paid=sum(tx.paid for *_,tx in acc.ledger))
                stats["omitted"]=list(acc.excluded)
                arms[arm][kind]=stats
        bounds=perf.bootstrap(*(list(accounts[k,sc,"standard"].daily.values()) for k in ("opposing","spot")))
        bounds["vs_spot"]=bounds.pop("vs_price")
        groups[sc]=dict(arms=arms,bounds=bounds)
    return groups


def failed(groups):
    errors=[]
    if groups["older_minutes"]["normal"]["arms"]["opposing"]["standard"]["net"]<=0:
        errors.append("older")
    for sc,entry in groups["prints"].items():
        arms=entry["arms"]
        main=arms["opposing"]["standard"]
        if main["active_days"]<30:
            errors.append(sc+"/sample")
        if min(main["early"],main["recent"])<=0:
            errors.append(sc+"/split")
        if main["net"]<=arms["spot"]["standard"]["net"]:
            errors.append(sc+"/control")
        for key in ("standard","ex3","no_shocks"):
            stats=arms["opposing"][key]
            if stats["halt"] or stats["residual"] or stats["net"]<=0:
                errors.append(sc+"/"+key)
        if sc=="normal":
            for key,metric in entry["bounds"].items():
                if metric["low"]<=0:
                    errors.append(sc+"/"+key)
    return errors


def save(ledgers):
    days,orders,trades=[],[],[]
    for name,group in ledgers.items():
        for key,acc in group.items():
            days.extend([name,*key,d,v] for d,v in acc.daily.items())
            orders.extend([name,*key,d,t,k,cap,filled,net] for d,t,k,_,_,_,cap,filled,net in acc.orders)
            trades.extend([name,*key,d,t,k,cap,tx.trigger,tx.last,tx.reason,tx.paid,tx.gross,tx.fees,tx.slip,tx.net,tx.left]
                          for d,t,k,cap,tx in acc.ledger)
    out={}
    for name,extra,rows in (("orders","minute asset cap filled net",orders),("days","net",days),
            ("trades","minute asset cap trigger last reason paid gross fees slip net left",trades)):
        path=ROOT/(name+".csv")
        m.save_csv(path,"block arm scenario variant day "+extra,rows)
        out[name]=m.digest(path)
    return out


def run():
    code=version()
    signals=p.load()
    data=s.load()
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    shocks={day for name in ("old_usdc","prints") for day,item in data[name].items() if item["signal"]}
    m.check(baseline.b.SPEC["hold"]==240 and len(shocks)==55,"Different reference")
    files=tape.manifest()
    ledgers={}
    groups={}
    checked={}
    for name,days,raw in (("prints",TEST,files),("older_minutes",OLDER,None),("later_minutes",TEST,None)):
        ledgers[name],checked[name]=replay(days,signals,hashes,raw,shocks)
        groups[name]=describe(ledgers[name],days)
        for sc,res in groups[name].items():
            print(name,sc,{arm:round(vals["standard"]["net"],3) for arm,vals in res["arms"].items()},flush=True)
    outputs=save(ledgers)
    errors=failed(groups)
    m.check(version()==code and files==tape.manifest(),"Inputs changed")
    result=dict(inputs=code,files=outputs,groups=groups,fills=checked,failed=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(errors)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"simulate112.lock") as locked:
        if locked:
            run()
