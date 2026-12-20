"""Account 24. A private local ledger of virtual positions plus independent outcome labels."""
from contextlib import closing
import sqlite3
import sys

from learner24 import Models,dump,vector,volume
from ws_paper import Trial,BASE,RUN,CAPITAL,MIN,STEP,DAY,monitor,evaluate,qualifies

DB=BASE/"data/learning24.sqlite3"
TAPE=BASE/"data/reversal-v2.sqlite3"
OUT=BASE/"reports/learning24"
STOP="paper24.stop"


class Observation(Trial):
    """Same fills as the paper account, with an independent notional and no account writes."""
    def __init__(self,uid,r,now):
        self.uid=uid
        self.local_wait=True
        self.state=dict(cash=CAPITAL,pos=None,buys=0,wins=0,exits=0,
                        pending=dict(t=r["t"],asset=r["asset"],id=r["id"],received=r["received"],processed=now))
        self.events=[]
        self.cost=None
        self.status="pending"

    def log(self,t,a,action,reason,detail,qty=0.,amount=0.,pnl=None):
        self.events.append(dict(t=t,action=action,reason=reason,qty=qty,amount=amount,pnl=pnl,
                                processed=self.processed,detail=detail))
        if action=="SKIP":
            self.status="skip"
        elif action=="BUY":
            self.cost=amount
            self.status="holding"
        elif action=="SELL" and self.state["pos"] is None:
            self.status="done"

    def advance(self,r,now):
        self.processed=now
        before=len(self.events)
        super().decide(r)
        return len(self.events)!=before


class LearningAccount(Trial):
    number=24

    def __init__(self,db,tape):
        self.tape=tape
        self.open_labels={}
        self.recent={}
        self.flow_status={}
        db.execute("""CREATE TABLE IF NOT EXISTS opportunities(
          id INTEGER PRIMARY KEY,asset TEXT,decision INTEGER,processed INTEGER,kind TEXT,
          features TEXT,context TEXT,champion INTEGER,predictions TEXT,allowed INTEGER,requested INTEGER,
          status TEXT,closed INTEGER,cost REAL,pnl REAL,events TEXT,
          UNIQUE(asset,decision))""")
        db.execute("CREATE INDEX IF NOT EXISTS opportunity_status_end ON opportunities(status,closed)")
        db.execute("CREATE INDEX IF NOT EXISTS opportunity_start ON opportunities(decision)")
        # A missing segment cannot prove a stop or target was never reached.
        db.execute("UPDATE opportunities SET status='restart' WHERE status IN ('pending','holding')")
        for a,k,t in db.execute("SELECT asset,kind,MAX(decision) FROM opportunities GROUP BY asset,kind"):
            self.recent[a,k]=max(self.recent.get((a,k),0),t)
            if k=="pressure":
                self.recent[a,"bounce"]=max(self.recent.get((a,"bounce"),0),t)
            self.recent[a,"sample"]=max(self.recent.get((a,"sample"),0),t)
        self.models=Models(db)
        super().__init__(db,paired=True,local_wait=True)
        self.save()

    def gap(self,a,t,reason):
        for key in list(self.open_labels):
            if a is None or a==key:
                for obs in self.open_labels.pop(key):
                    self.db.execute("UPDATE opportunities SET status='gap' WHERE id=?",(obs.uid,))
        super().gap(a,t,reason)

    def update_labels(self,r):
        active=self.open_labels.get(r["asset"],[])
        for obs in list(active):
            if not obs.advance(r,self.processed):
                continue
            settled=obs.status=="done"
            self.db.execute("UPDATE opportunities SET status=?,closed=?,cost=?,pnl=?,events=? WHERE id=?",
                (obs.status,self.processed if settled else None,obs.cost,
                 obs.state["cash"]-CAPITAL if settled else None,dump(obs.events),obs.uid))
            if obs.status in ("skip","done"):
                active.remove(obs)
            self.save()

    def decide(self,r):
        a,t=r["asset"],r["t"]
        if self.models.nightly(self.processed):
            self.save()
        self.update_labels(r)
        s=self.state
        busy=bool(s["pos"] or s["pending"])
        if busy:
            super().decide(r)
        m=self.metrics.get(a)
        if not m or t%DAY>=DAY-65*MIN or t//DAY!=s["day"]:
            return
        price=qualifies(m,False)
        scheduled=self.recent.get((a,"sample"),-STEP)//STEP<t//STEP
        if not scheduled and not price:
            return
        if t-self.flow_status.get(a,0)<5000:
            return
        current=evaluate(self.history[a])
        if not current:
            return
        bounce=price and qualifies(current,False)
        basic=bounce and qualifies(m) and qualifies(current)
        # Sample each quarter, plus one distinct rebound. Keep the unfiltered
        # price candidates even if order-book pressure prevents a purchase.
        if basic and t-self.recent.get((a,"pressure"),-STEP)>=STEP:
            kind="pressure"
        elif bounce and t-self.recent.get((a,"bounce"),-STEP)>=STEP:
            kind="bounce"
        elif scheduled:
            kind="sample"
        else:
            return
        try:
            flow=volume(self.tape,a,t)
        except sqlite3.OperationalError:
            flow=None
        if flow is None:
            self.flow_status[a]=t
            return
        self.flow_status.pop(a,None)
        x=vector(self.history[a],current,r,flow)
        forecasts,allowed=self.models.forecast(x,basic)
        enter=allowed and not busy and s["buys"]<3 and t>=s["next_buy"]
        context=dict(book=r,flow=flow,metrics=current,gate=m,reference=basic)
        uid=self.db.execute("""INSERT INTO opportunities
          (asset,decision,processed,kind,features,context,champion,predictions,allowed,requested,status)
          VALUES(?,?,?,?,?,?,?,?,?,?,'pending')""",
          (a,t,self.processed,kind,dump(x),dump(context),self.models.active,dump(forecasts),int(allowed),int(enter))).lastrowid
        self.recent[a,kind]=t
        if kind=="pressure":
            self.recent[a,"bounce"]=t
        if kind in ("bounce","pressure"):
            self.recent[a,"sample"]=t
        self.open_labels.setdefault(a,[]).append(Observation(uid,r,self.processed))
        self.save()
        if enter:
            why="Model 24" if self.models.active else "Odraz a převaha kupujících"
            self.request(r,current,why,observation=uid,version=self.models.active)


class Service:
    def __init__(self,db,tape):
        self.db=db
        self.main=LearningAccount(db,tape)
        self.save()

    def save(self):
        self.main.write_state()
        self.db.commit()

    def apply(self,msg,now):
        try:
            if msg["type"]=="gap":
                self.main.gap(msg.get("asset"),now,msg["reason"])
            elif msg["type"]=="book":
                self.main.tick(msg,now)
            else:
                raise ValueError("Invalid event")
            if self.main.dirty:
                self.save()
        except Exception:
            self.db.rollback()
            raise


def main():
    if sys.argv[1:]==["stop"]:
        RUN.mkdir(exist_ok=True,parents=True)
        (RUN/STOP).touch()
        return
    if sys.argv[1:]!=["run"]:
        raise SystemExit("Spouštějte přes paper_runner.py paper24")
    from paper24_view import publish
    DB.parent.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(DB)) as db,closing(sqlite3.connect(TAPE.as_uri()+"?mode=ro",uri=True,timeout=.25)) as tape:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        service=Service(db,tape)
        monitor(service,stop_file=STOP,report=lambda now:publish(service.main,now,OUT))


if __name__=="__main__":
    main()
