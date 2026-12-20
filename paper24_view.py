"""Publish an offline status page from the same commit as the learning ledger."""
import json
import sqlite3
from learner24 import MIN_TRAIN,volume,dump
from report import atomic,save_csv
from ws_paper import BASE,ASSETS,DAY,valuation,export


def publish(account,now,folder):
    folder.mkdir(exist_ok=True,parents=True)
    db=account.db
    counts=dict(db.execute("SELECT status,count(*) FROM opportunities GROUP BY status"))
    n=db.execute("SELECT count(*) FROM opportunities WHERE status='done' AND closed>=? AND closed<?",
                 ((now//DAY-89)*DAY,now)).fetchone()[0]
    models=db.execute("SELECT day,n,verdict,reference,review FROM models ORDER BY day DESC LIMIT 20").fetchall()
    latest=[]
    for a in ASSETS:
        history=account.history.get(a)
        t=history[-1][0] if history else None
        try:
            flow=volume(account.tape,a,now)
        except sqlite3.OperationalError:
            flow=None
        latest.append([a,t,t-history[0][0] if t else 0,history[-1][1] if t else None,
                       history[-1][2] if t else None,flow[1] if flow else None,account.metrics.get(a)])
    rows=[]
    for t,a,k,model,pred,want,request,status,cost,net in db.execute(
            """SELECT decision,asset,kind,champion,predictions,allowed,requested,status,cost,pnl
               FROM opportunities ORDER BY id DESC LIMIT 32"""):
        scores=json.loads(pred)
        rows.append([t,a,k,scores.get(str(model)),want,request,status,cost,net])
    trades=db.execute("SELECT t,asset,action,reason,amount,pnl FROM journal WHERE action!='GAP' ORDER BY id DESC LIMIT 20").fetchall()
    data=dict(now=now,market=latest,counts=counts,models=models,examples=n,minimum=MIN_TRAIN,
              selected=account.models.active,orders=trades,rows=rows,state=account.state,
              updates=account.updates,gaps=account.gaps,equity=valuation(account,now))
    template=(BASE/"paper24_view.html").read_text(encoding="utf-8")
    atomic(folder/"paper.html",template.replace("__DATA__",dump(data).replace("<",r"\u003c")))
    export(account,folder/"trades.csv")
    # Each observation advances in one direction. Avoid rewriting the same
    # 2,000 rows on every heartbeat when no observation changed state.
    path=folder/"opportunities.csv"
    if counts!=getattr(account,"export_counts",None) or not path.exists():
        save_csv(path,"decision_ms asset kind model_day_ms forecasts allowed requested state closed_ms cost net",
                 db.execute("""SELECT decision,asset,kind,champion,predictions,allowed,requested,status,closed,cost,pnl
                            FROM opportunities ORDER BY id DESC LIMIT 2000"""))
        account.export_counts=counts
    return data["equity"]
