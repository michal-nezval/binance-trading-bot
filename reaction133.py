"""Count how much of the loss is reachable by a five-minute seller. Diagnostic only."""
import json
from audit133 import rows
from score133 import ROOT,m,a,f,ref,s,schedule
from score129 import o


def run():
    report=a.ready94.load(ROOT/"audit.json")
    m.check(report["source"]==m.digest(ROOT/"result.json") and report["code"]==m.digest(m.BASE/"audit133.py"),"Wrong report")
    _,pred,base=schedule()
    files=s.sim.tape.manifest()
    older=f.manifest()
    events={(r["day"],r["arm"]):r for r in rows("events.csv")}
    details=[]
    for day,fc in pred.items():
        event=events[day,"broad2"]
        asset=event["asset"]
        t=int(event["minute"])
        if day in ref.b.OLD:
            path=f.path(day,asset)
            book=f.tape.read(path,day,asset,older[path.name])
        else:
            book=s.sim.tape.read(day,asset,files)
        def execute(trigger):
            tx=s.q.order(book,t//5,o.f.TICKET,"normal",trigger,False)
            s.verify.verify(book,t,o.f.TICKET,"normal",tx,t+(60 if trigger is s.hold else 5))
            return tx
        full=execute(s.hold)
        quick=execute(lambda i,state:(1.,.5,.5))
        old=full.net if full else 0.
        new=quick.net if quick else 0.
        m.check(abs(old-float(event["net"]))<1e-8,"Outcome mismatch")
        locked=bool(full and full.trigger<=t+5)
        if locked:
            m.check(abs(new-old)<1e-9,"Stop ignored")
        details.append((day,t,asset,fc["target"],int(fc["risk"]>base),full is not None,locked,old,new))
    path=ROOT/"reaction.csv"
    m.save_csv(path,"day minute asset deep alert filled stopped_by_five hour five",details)
    groups={}
    for name,pairs in (("missed",[(1,0)]),("correct_clear",[(0,0)]),("no_alert",[(1,0),(0,0)]),
                       ("alert",[(1,1),(0,1)])):
        group=[r for r in details if r[3:5] in pairs]
        groups[name]=dict(n=len(group),filled=sum(r[5] for r in group),stops=sum(r[6] for r in group),
            hour=sum(r[7] for r in group),five=sum(r[8] for r in group),losses=sum(r[7]<0 for r in group))
    m.atomic(ROOT/"reaction.json",json.dumps(dict(groups=groups,sha=m.digest(path),source=m.digest(ROOT/"audit.json"),
             code=m.digest(m.BASE/"reaction133.py")),indent=2))
    print(groups)


if __name__=="__main__":
    m.lower_priority()
    run()
