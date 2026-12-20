"""Causal feature construction and versioned nightly selection for paper account 24."""
import json
import math
import sqlite3
import numpy as np

from market import STEP
from spot_archive import DAY

MIN=60000
FEATURES=("fall","bounce","change","sustained","book","spread","depth","rsi","volatility",
          "return15","turnover","aggressive","trades","book_change","flow_book","drop_book")
MARGIN=.001
MIN_TRAIN=32
TEST_DAYS=7
MIN_TEST=5


def dump(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"))


def volume(db,asset,t):
    """Use only previously witnessed volume of an already closed 15m candle."""
    row=db.execute("SELECT t,turnover,buy_ratio,trades FROM tape WHERE asset=? AND t<=? "
                   "ORDER BY t DESC LIMIT 1",(asset,t)).fetchone()
    if not row or t-row[0]>120000 or row[1]<=0 or not 0<=row[2]<=1 or row[3]<=0:
        return None
    return row


def vector(history,metrics,r,flow):
    """One-minute bid observations. Fixed scaling is independent of future data."""
    t=r["t"]
    if history[-1][0]!=t or not t-120000<=flow[0]<=t:
        raise ValueError("Invalid feature time")
    points=[]
    idx=0
    for boundary in range(t-14*MIN,t+1,MIN):
        while idx+1<len(history) and history[idx+1][0]<=boundary:
            idx+=1
        if not boundary-15000<=history[idx][0]<=boundary:
            raise ValueError("Incomplete RSI history")
        points.append(history[idx][1])
    moves=np.diff(points)
    total=np.abs(moves).sum()
    rsi=float(moves.clip(0).sum()/total) if total else .5
    depth=r["buyers"]+r["sellers"]
    book=history[-1][2]-.5
    prior=next(v for at,_,v in reversed(history) if at<=t-MIN)
    flow_share=flow[2]-.5
    values=[metrics["fall"]*100,metrics["bounce"]*200,metrics["change"]*500,
            metrics["sustained"]*2-1,book*4,(r["ask"]/r["bid"]-1)*10000,
            math.log1p(depth)-12,(rsi-.5)*4,float(np.std(np.diff(np.log(points))))*500,
            (points[-1]/history[0][1]-1)*100,math.log1p(flow[1])-14,flow_share*5,
            math.log1p(flow[3])-8,(history[-1][2]-prior)*4,flow_share*book*16,
            metrics["fall"]*book*400]
    if len(values)!=len(FEATURES) or not np.isfinite(values).all():
        raise ValueError("Invalid observation")
    return np.clip(values,-5,5).tolist()


def fit(examples,cutoff,*,days=90,half_life=30):
    """Regularized expected net return. Newer closed labels get more weight."""
    if days<=0 or half_life<=0 or cutoff%DAY or any(not cutoff-days*DAY<=end<cutoff for end,_,_ in examples):
        raise ValueError("Label outside training window")
    if len(examples)<MIN_TRAIN:
        return None
    times,x,y=zip(*examples)
    x,y=np.array(x),np.array(y)
    if x.shape!=(len(y),len(FEATURES)) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Malformed label")
    w=.5**((cutoff-np.array(times))/DAY/half_life)
    w/=w.sum()
    center=w@x
    mean=w@y
    z=x-center
    coef=np.linalg.solve(z.T@(w[:,None]*z)+.1*np.eye(x.shape[1]),z.T@(w*(y-mean)))
    return [float(mean-center@coef),*coef.tolist()]


def predict(model,x):
    return model[0]+math.fsum(a*b for a,b in zip(model[1:],x,strict=True))


def evaluate_path(rows,field):
    """Replay a non-overlapping virtual portfolio on the same recorded opportunities."""
    busy=0
    count=0
    value=10000.
    daily={}
    for row in rows:
        t,end,pnl,planned=row[:4]
        day=t//DAY
        if not row[field] or t<busy or daily.get(day,0)>=3:
            continue
        value+=pnl*min(1.,value*.0125/planned)
        busy=end+30*MIN
        daily[day]=daily.get(day,0)+1
        count+=1
    return count,value-10000.


class Models:
    def __init__(self,db):
        self.db=db
        db.execute("""CREATE TABLE IF NOT EXISTS models(day INTEGER PRIMARY KEY, created INTEGER,
                   n INTEGER,weights TEXT, reference INTEGER, verdict TEXT,review TEXT)""")
        self.last=db.execute("SELECT MAX(day) FROM models").fetchone()[0]
        self.reload()

    def reload(self):
        self.active=self.db.execute("SELECT COALESCE(MAX(day),0) FROM models WHERE verdict='active'").fetchone()[0]
        self.weights={day:json.loads(w) for day,w in self.db.execute(
            "SELECT day,weights FROM models WHERE verdict='testing' OR day=?",(self.active,))}

    def review(self,version,reference,day):
        trials=[]
        for t,end,pnl,cost,baseline,predictions in self.db.execute(
                """SELECT decision,closed,pnl,cost,allowed,predictions FROM opportunities
                WHERE decision>=? AND decision<? AND closed<? AND status='done' ORDER BY id""",
                (version+DAY,version+(TEST_DAYS+1)*DAY,day)):
            scores=json.loads(predictions)
            if str(version) in scores:
                trials.append((t,end,pnl,cost,bool(baseline),scores[str(version)]>MARGIN))
        prior,base=evaluate_path(trials,4)
        n,pnl=evaluate_path(trials,5)
        dates=len({r[0]//DAY for r in trials})
        report=dict(days=dates,samples=len(trials),reference_trades=prior,reference_net=base,trades=n,net=pnl)
        if reference!=self.active:
            return "superseded",report
        if dates<TEST_DAYS or n<MIN_TEST:
            return "insufficient",report
        return ("active" if pnl>max(0.,base) else "rejected"),report

    def nightly(self,now):
        day=now//DAY*DAY
        if self.last is not None and day<=self.last:
            return False
        due=self.db.execute("SELECT day,reference FROM models WHERE verdict='testing' AND day<=? ORDER BY day",
                            (day-(TEST_DAYS+1)*DAY,)).fetchall()
        for version,reference in due:
            status,detail=self.review(version,reference,day)
            if status=="active":
                self.db.execute("UPDATE models SET verdict='retired' WHERE verdict='active'")
                self.active=version
            self.db.execute("UPDATE models SET verdict=?,review=? WHERE day=?",(status,dump(detail),version))
        samples=[(end,json.loads(x),net/cost) for end,x,net,cost in self.db.execute(
            "SELECT closed,features,pnl,cost FROM opportunities WHERE status='done' AND closed>=? AND closed<? ORDER BY id",
            (day-90*DAY,day))]
        weights=fit(samples,day)
        self.db.execute("INSERT INTO models VALUES(?,?,?,?,?,?,NULL)",
                        (day,now,len(samples),dump(weights),self.active,"testing" if weights else "warmup"))
        self.last=day
        self.reload()
        return True

    def forecast(self,x,base):
        forecasts={day:predict(w,x) for day,w in self.weights.items()}
        allowed=forecasts[self.active]>MARGIN if self.active else base
        return forecasts,allowed
