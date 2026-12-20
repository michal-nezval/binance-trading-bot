"""Paired counterfactual exits. Predictions are prospective and shadow-only."""
from collections import Counter
from copy import deepcopy
import json

import numpy as np

from learner24 import dump,predict
from paper24 import Observation
from ws_paper import DAY,MIN,CAPITAL,SELL

CHECK=5*MIN
MIN_GROUPS=24
MARGIN=.001


def fit(rows,cutoff):
    """Each UTC hour of resolved outcomes carries one vote across all symbols."""
    if cutoff%DAY or any(not cutoff-60*DAY<=end<cutoff for end,_,_ in rows):
        raise ValueError("Invalid training window")
    groups=Counter(end//3600000 for end,_,_ in rows)
    if len(groups)<MIN_GROUPS:
        return len(groups),None
    x=np.array([v for _,v,_ in rows],dtype=float)
    y=np.array([delta for _,_,delta in rows],dtype=float)
    if x.shape!=(len(y),7) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Invalid exit features")
    w=np.array([1/groups[end//3600000] for end,_,_ in rows])
    w/=w.sum()
    center=w@x
    z=x-center
    beta=np.linalg.solve(z.T@(w[:,None]*z)+.1*np.eye(x.shape[1]),z.T@(w*(y-w@y)))
    return len(groups),[float(w@y-center@beta),*beta.tolist()]


def features(r,context,pos):
    flow=r['flow']
    if not flow['ready'] or not context['ready']:
        return None
    total=r['buyers']+r['sellers']
    if total<=0 or flow['buy']+flow['sell']<=0:
        return None
    return np.clip([(r['bid']*SELL/pos['unit']-1)*100,
                    (flow['buy']/(flow['buy']+flow['sell'])-.5)*4,
                    (r['buyers']/total-.5)*4,(r['ask']/r['bid']-1)*10000,
                    context['btc']*100,context['median']*100,context['down']*2-1],-5,5).tolist()


class PairedExits:
    def __init__(self,db):
        self.db=db
        self.open={}
        db.execute("""CREATE TABLE IF NOT EXISTS exits(
            id INTEGER PRIMARY KEY,asset TEXT,t INTEGER,kind TEXT,initial TEXT,status TEXT,
            checkpoint INTEGER,features TEXT,model INTEGER,prediction REAL,early REAL,
            standard REAL,cost REAL,closed INTEGER,details TEXT,UNIQUE(asset,t))""")
        db.execute("CREATE INDEX IF NOT EXISTS exit_closed ON exits(closed)")
        db.execute("""CREATE TABLE IF NOT EXISTS versions(
            day INTEGER PRIMARY KEY,n INTEGER,hours INTEGER,weights TEXT)""")
        db.execute("UPDATE exits SET status='restart' WHERE status='tracking'")
        row=db.execute("SELECT day,weights FROM versions ORDER BY day DESC LIMIT 1").fetchone()
        self.day,self.weights=(row[0],json.loads(row[1])) if row else (0,None)
        self.seen=dict(db.execute("SELECT asset,max(t) FROM exits GROUP BY asset"))

    def nightly(self,now):
        day=now//DAY*DAY
        if day<=self.day:
            return False
        rows=[(end,json.loads(x),(early-standard)/cost) for end,x,early,standard,cost in
              self.db.execute("""SELECT closed,features,early,standard,cost FROM exits
               WHERE status='done' AND closed>=? AND closed<? ORDER BY id""",(day-60*DAY,day))]
        hours,weights=fit(rows,day)
        self.db.execute("INSERT INTO versions VALUES(?,?,?,?)",(day,len(rows),hours,dump(weights)))
        self.day,self.weights=day,weights
        return True

    def start(self,r,now,kind,context):
        a,t=r['asset'],r['t']
        uid=self.db.execute("""INSERT INTO exits(asset,t,kind,initial,status)
            VALUES(?,?,?,?,'tracking')""",(a,t,kind,dump(dict(book=r,market=context)))).lastrowid
        obs=Observation(uid,r,now)
        obs.early=None
        self.open.setdefault(a,[]).append(obs)
        self.seen[a]=t

    def gap(self,a):
        for key in list(self.open):
            if a is None or a==key:
                for obs in self.open.pop(key):
                    self.db.execute("UPDATE exits SET status='gap' WHERE id=?",(obs.uid,))

    def advance(self,r,now,market):
        active=self.open.get(r['asset'],[])
        changed=False
        for obs in list(active):
            if obs.status!='done':
                obs.advance(r,now)
            if obs.early and obs.early.status!='done':
                obs.early.advance(r,now)
            pos=obs.state['pos']
            if not obs.early:
                if obs.status=='skip' or (pos and pos.get('exit')) or obs.status=='done':
                    status='skip' if obs.status=='skip' else 'prior_exit'
                elif not pos or r['t']-pos['entry']<CHECK:
                    continue
                else:
                    context=market(r['t'])
                    x=features(r,context,pos)
                    if x is None or r['t']-pos['entry']>CHECK+15000:
                        status='missing'
                    else:
                        forecast=predict(self.weights,x) if self.weights else None
                        early=obs.early=deepcopy(obs)
                        early.state['pos'].update(exit=r['t'],sell_after=now+1000,
                                                  reason='Kontrola po 5 min',last_id=r['id'])
                        self.db.execute("""UPDATE exits SET checkpoint=?,features=?,model=?,
                            prediction=?,details=? WHERE id=?""",(r['t'],dump(x),self.day,forecast,
                            dump(dict(book=r,market=context,processed=now)),obs.uid))
                        changed=True
                        continue
                self.db.execute("UPDATE exits SET status=? WHERE id=?",(status,obs.uid))
            elif obs.status=='done' and obs.early.status=='done':
                early=obs.early.state['cash']-CAPITAL
                standard=obs.state['cash']-CAPITAL
                self.db.execute("""UPDATE exits SET status='done',early=?,standard=?,cost=?,closed=?,
                        details=json_set(details,'$.early',json(?),'$.standard',json(?)) WHERE id=?""",
                        (early,standard,obs.cost,now,dump(obs.early.events),dump(obs.events),obs.uid))
            else:
                continue
            active.remove(obs)
            changed=True
        return changed
