"""Price recorded signals against the settled public tape. Never backfill an entry screen."""
import json
import observe160 as o
from observe160 import base,m,w,START,DAY,MINUTE,utc,digest

LABELS=("all","timely","filtered")
CASES={f"{k}_{sc}":(k,sc) for k in LABELS for sc in base.e.RULES}


def simulate(prior,key,book,x,models,item):
    m.check(item is None or (key is not None and item["asset"]==key[2] and
        item["at"]==m.stamp(key[0])+key[1]*MINUTE),"Wrong recorded clock")
    out={}
    for name,(screen,sc) in CASES.items():
        enter=screen=="all" or (item is not None and (screen=="timely" or item["take"]))
        out[name]=base.step(prior.get(name),2000,"learned",sc,key if enter else None,book,x,models)
    return out


def settle(source,db,model,version_id,frozen,now):
    models=o.LOAD(base.FIT)["models"]
    past=db.execute("select day,payload,sha from results order by day").fetchall()
    archived=base.upstream.history(source,frozen)
    m.check(len(past)<=len(archived)<=max(0,(now-START)//DAY),"Unexpected upstream settlement count")
    candidates={r[0]//DAY*DAY:r for r in source.execute(
        "select * from observations where candidate!='' and at<? order by at",(START+len(archived)*DAY,))}
    saved={at//DAY*DAY:(at,sha) for at,sha in db.execute(
        "select at,sha from screen where at<?",(START+len(archived)*DAY,))}
    history=[]
    previous=version_id
    for i,src in enumerate(archived):
        day=src["day"]
        row=candidates.get(day)
        proposal=src["selected"]
        m.check(bool(proposal)==bool(row),"Missing original proposal")
        if row:
            at,asset=o.validate(row,frozen)
            m.check((at,asset,row[2])==(day+proposal["minute"]*MINUTE,proposal["asset"],proposal["saved"]),
                    "Proposal changed")
        if day in saved:
            m.check(row is not None and saved[day][0]==row[0],"Unmatched entry")
        header=dict(day=day,previous=previous,source=digest([src,row,saved.get(day)]))
        if i<len(past):
            when,text,sha=past[i]
            rec=json.loads(text)
            m.check(when==day and digest(rec)==sha and all(rec[k]==v for k,v in header.items()),"History changed")
        else:
            rows=source.execute("select * from observations where at>=? and at<? order by at",(day,day+DAY)).fetchall()
            key,book,x=base.inputs(src,rows,frozen)
            item=o.check(db,row,model,version_id,frozen) if row else None
            prior=history[-1]["accounts"] if history else {}
            accounts=simulate(prior,key,book,x,models,item)
            clean=bool(item and not src["gaps"] and not src["changes"] and accounts["all_normal"]["trade"])
            rec=dict(**header,accounts=accounts,proposal=proposal,screen=item,clean=clean,
                     gaps=len(src["gaps"]),changes=len(src["changes"]))
            sha=digest(rec)
            with db:
                db.execute("insert into results values(?,?,?)",(day,json.dumps(rec,allow_nan=False),sha))
        history.append(rec)
        previous=sha
    return history


def export(history):
    daily=[]
    orders=[]
    for r in history:
        date=utc(r["day"])[:10]
        for name,state in r["accounts"].items():
            daily.append((date,name,int(bool(r["proposal"])),int(bool(r["screen"])),int(r["clean"]),
                          r["gaps"],r["changes"],state["submitted"],int(bool(state["trade"])),state["net"],
                          state["cash"],state["drawdown"]*100,state["halt"]))
            if state["trade"]:
                orders.append((date,name,*(state["trade"][k] for k in base.FIELDS)))
    m.save_csv(o.OUT/"days.csv","date account proposed timely clean gaps changes submitted filled net cash dd_pct halt",daily)
    m.save_csv(o.OUT/"trades.csv","date account "+" ".join(base.FIELDS),orders)


def summary(history):
    result={}
    for name in CASES:
        values=[row["accounts"][name] for row in history]
        last=values[-1] if values else dict(cash=10000.,drawdown=0.,halt="")
        result[name]=dict(net=last["cash"]-10000.,dd=last["drawdown"]*100,halt=last["halt"],
                          fills=sum(int(bool(v["trade"])) for v in values))
    return dict(settled=len(history),clean=sum(int(v["clean"]) for v in history),accounts=result)
