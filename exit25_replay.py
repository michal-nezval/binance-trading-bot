"""Reprice identical buys and replay complete portfolios with alternate exit rules."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
from copy import deepcopy
from itertools import tee
import sqlite3
import sys

from archive25 import FRESH,DAYS,MARKETS,MINUTES
from exit25_archive import NEW
from market import stamp
from paper25 import FlowOnly,OUT
from replay25 import Rolling,trades
from report import save_csv
from ws_basket_replay import packets,merged
from ws_paper import Trial,MIN,qualifies,CAPITAL
from ws_replay import ledger

BASE=FRESH+DAYS
DEST=OUT/'exit-check'
RULES=('5m','15m','30m','weak15')


def exit_check(trial,r,rule):
    """A single checkpoint. Standard protective exits have priority."""
    pos=trial.state['pos']
    if not pos or pos.get('exit') or pos.get('checked') or pos['asset']!=r['asset']:
        return
    delay=15 if rule=='weak15' else int(rule[:-1])
    elapsed=r['t']-pos['entry']
    if elapsed<delay*MIN:
        return
    pos['checked']=True
    if elapsed>delay*MIN+15000:
        return
    f=r['flow']
    if rule=='weak15' and not (r['bid']<pos['price'] and f['ready'] and f['sell']>f['buy']):
        return
    pos.update(exit=r['t'],sell_after=trial.processed+1000,reason=rule,last_id=r['id'])
    trial.log(r['t'],r['asset'],'EXIT',rule,dict(r,processed=trial.processed))


class Timed(FlowOnly):
    def __init__(self,db,rule):
        self.rule=rule
        self.interruptions=set()
        super().__init__(db,paired=True,local_wait=True)

    def request(self,r,current,reason,**context):
        if self.rule=='control':
            return Trial.request(self,r,current,reason,**context)
        super().request(r,current,reason,**context)

    def decide(self,r):
        super().decide(r)
        if self.rule in RULES:
            exit_check(self,r,self.rule)


class Shadow(Trial):
    """Copy the exact original filled quantity. A shadow never opens another position."""
    def __init__(self,rule,state):
        self.rule=rule
        self.state=deepcopy(state)
        self.local_wait=True
        self.net=0.
        self.gap_seen=False
        self.sale=None
        self.original=state['pos']['entry']

    def log(self,t,a,action,reason,detail,qty=0.,amount=0.,pnl=None):
        if action=='SELL':
            self.net+=pnl
            if not self.state['pos']:
                self.sale=(t,reason)

    def advance(self,r,now):
        if self.sale:
            return
        self.processed=now
        super().decide(r)
        exit_check(self,r,self.rule)


class Replay(Trial):
    def __init__(self,db,day,variants):
        self.variants=variants
        self.shadows=[]
        self.volumes={}
        for a in MARKETS:
            one,three=tee(trades(a,day,MINUTES))
            self.volumes[a]=(Rolling(one,1000),Rolling(three,3000))
        super().__init__(db,paired=True,local_wait=True)

    def gap(self,a,t,reason):
        for trial in self.variants.values():
            pos=trial.state['pos']
            if pos and a in (None,pos['asset']):
                trial.interruptions.add(pos['entry'])
            trial.gap(a,t,reason)
        for sh in self.shadows:
            if not sh.sale and a in (None,sh.state['pos']['asset']):
                sh.gap_seen=True
        super().gap(a,t,reason)

    def decide(self,r):
        a,t=r['asset'],r['t']
        one,three=self.volumes[a]
        r['flow']=one.read(t)
        late=three.read(t)
        for sh in self.shadows:
            if not sh.sale and sh.state['pos']['asset']==a:
                sh.advance(r,self.processed)
        candidate=qualifies(self.metrics.get(a))
        for name,trial in self.variants.items():
            s=trial.state
            if not (candidate or s['pending'] or s['pos']):
                continue
            s['day']=self.state['day']
            trial.history=self.history
            trial.metrics=self.metrics
            trial.processed=self.processed
            pending=s['pending']
            trial.decide(dict(r,flow=late) if name=='late' else r)
            if name=='flow' and pending and s['pos']:
                self.shadows.extend(Shadow(k,s) for k in RULES)


def run(day):
    last=stamp(day)
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(':memory:')))
        variants={k:Timed(db(),k) for k in ('control','flow','late',*RULES)}
        feed=Replay(db(),day,variants)
        seen=set()
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            now=r.get('received',r['t'])
            if now<last:
                raise ValueError('Reversed receipt time')
            last=now
            if r['type']=='gap':
                feed.gap(r['asset'],now,r.get('reason','Snapshot reset'))
            else:
                feed.tick(r,now)
                seen.add(r['asset'])
        if seen!=set(MARKETS):
            raise ValueError('Incomplete basket')
        summary,orders,pairs=[],[],[]
        for name,trial in variants.items():
            rows=ledger(trial)
            summary.append([day,name,feed.updates,feed.gaps,len(rows),trial.state['wins'],
                            len(trial.interruptions),trial.state['cash']-CAPITAL])
            orders.extend([day,name,*r,int(r[2] in trial.interruptions)] for r in rows)
        originals={r[2]:r for r in ledger(variants['flow'])}
        if len(feed.shadows)!=len(originals)*len(RULES):
            raise ValueError('Missing paired exits')
        for sh in feed.shadows:
            a,signal,buy,decision,end,reason,cost,_,_,net=originals[sh.original]
            if not sh.sale or sh.sale[0]>end or sh.sale[0]<=buy:
                raise ValueError('Invalid alternate sale')
            interrupted=sh.gap_seen or buy in variants['flow'].interruptions
            pairs.append([day,sh.rule,a,buy,end,sh.sale[0],reason,sh.sale[1],cost,net,sh.net,
                          sh.net-net,int(interrupted)])
        return summary,orders,pairs


if __name__=='__main__':
    dates={'base':BASE,'new':NEW}[sys.argv[1]]
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        for data in pool.map(run,dates):
            d=data[0][0][0]
            for rows,name,fields in zip(data,('daily','orders','matched'),(
                    'day rule books gaps trades wins interrupted net',
                    'day rule asset signal entry decision exit reason cost proceeds gross net gap',
                    'day rule asset entry normal_exit other_exit normal_reason other_reason cost normal alternate delta gap')):
                save_csv(DEST/f'{d}-{name}.csv',fields,rows)
            print(d,[(r[1],r[4],round(r[-1],3)) for r in data[0]],flush=True)
