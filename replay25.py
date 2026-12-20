"""Replay the entry filters separately, jointly and under a longer trade-feed lag."""
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
import csv
import io
import math
import sqlite3
from zipfile import ZipFile

import numpy as np

from archive25 import checked,JOBS
from market import stamp
from paper25 import FlowAccount,market,OUT
from report import save_csv
from ws_basket_replay import merged,packets
from ws_paper import Trial,DAY,MIN,ASSETS
from ws_replay import ledger

DEST=OUT/'replay'


def seconds(asset,day):
    p=checked(asset,day)
    with ZipFile(p) as arc:
        rows=np.loadtxt(io.BytesIO(arc.read(p.stem+'.csv')),delimiter=',',usecols=(0,4,6))
    ts,price,end=rows.T
    expected=stamp(day)*1000+np.arange(86400,dtype=np.int64)*1000000
    if not (np.array_equal(ts,expected) and np.array_equal(end,expected+999999)
            and np.isfinite(price).all() and (price>0).all()):
        raise ValueError(f'Bad second bars {p}')
    return price.tolist()


def trades(asset,day,minutes,*,with_price=False):
    p=checked(asset,day)
    begin=stamp(day)*1000
    stop=begin+minutes*MIN*1000
    prev=None
    last=begin
    with ZipFile(p) as arc,arc.open(p.stem+'.csv') as stream:
        for row in csv.reader(io.TextIOWrapper(stream,encoding='ascii')):
            seq,price,qty,t=int(row[0]),float(row[1]),float(row[2]),int(row[5])
            if t>=stop:
                break
            if (t<last or (prev is not None and seq!=prev+1) or row[6] not in ('False','True')
                    or not (price>0 and qty>0 and math.isfinite(price*qty))):
                raise ValueError(f'Invalid trade {p} {seq}')
            event=t,price*qty,row[6]=='False'
            yield (*event,price) if with_price else event
            prev,last=seq,t
    if last<stop-5*MIN*1000:
        raise ValueError(f'Insufficient coverage {p}')


class Rolling:
    """Only orders that would already have arrived, aged by actual trade time."""
    def __init__(self,source,lag_ms):
        self.source=iter(source)
        self.head=next(self.source,None)
        self.start=self.head[0] if self.head else None
        self.lag=lag_ms
        self.rows=deque()
        self.amount=[0.,0.]
        self.last=0

    def read(self,t):
        if t<self.last:
            raise ValueError('Reversed exchange time')
        self.last=t
        while self.head and self.head[0]<=(t-self.lag)*1000:
            at,value,buy=self.head
            self.rows.append(self.head)
            self.amount[buy]+=value
            self.head=next(self.source,None)
        while self.rows and self.rows[0][0]<=(t-MIN)*1000:
            _,value,buy=self.rows.popleft()
            self.amount[buy]-=value
        if not self.rows:
            self.amount=[0.,0.]
        last=self.rows[-1][0]//1000 if self.rows else 0
        return dict(buy=max(0.,self.amount[1]),sell=max(0.,self.amount[0]),last=last,count=len(self.rows),
                    ready=len(self.rows)>=3 and t-last<=15000 and (t-MIN)*1000>=self.start)


def context(history,t,start,prices):
    # For symbols without L2 use the last closed one-second candle, available
    # one second after close. Neither its high nor its low enters the decision.
    h=dict(history)
    i=(t-start)//1000-2
    if i>=300:
        end=start+(i+1)*1000
        for a,p in prices.items():
            h[a]=[(end-5*MIN,p[i-300],0.),(end,p[i],0.)]
    return market(h,t)


class Variant(Trial):
    def __init__(self,db,rule):
        self.rule=rule
        self.interruptions=[]
        super().__init__(db,paired=True,local_wait=True)

    def request(self,r,current,reason,**kwargs):
        if self.rule in ('flow','both_late'):
            f=r['flow']
            if not f['ready'] or f['buy']<=f['sell']:
                return
        if self.rule in ('breadth','both_late'):
            c=self.market(r['t'])
            if not c['ready'] or (c['btc']<=-.004 and c['down']>=.75 and c['median']<=-.003):
                return
        super().request(r,current,reason)


class Replay(FlowAccount):
    def __init__(self,db,day,assets,minutes,variants):
        self.start=stamp(day)
        self.stop=self.start+min(DAY,minutes*MIN)-65*MIN if minutes<1439 else self.start+DAY-65*MIN
        self.prices={a:seconds(a,day) for a in ASSETS if a not in assets}
        self.flow={}
        self.late={}
        from itertools import tee
        for a in assets:
            one,three=tee(trades(a,day,minutes))
            self.flow[a]=Rolling(one,1000)
            self.late[a]=Rolling(three,3000)
        self.interruptions=[]
        self.variants=variants
        super().__init__(db)

    def market(self,t):
        return context(self.history,t,self.start,self.prices)

    def gap(self,a,t,reason):
        for trial in [self,*self.variants.values()]:
            pos=trial.state['pos']
            if pos and a in (None,pos['asset']):
                trial.interruptions.append(pos['entry'])
            if trial is not self:
                trial.gap(a,t,reason)
        super().gap(a,t,reason)

    def decide(self,r):
        a,t=r['asset'],r['t']
        r['flow']=self.flow[a].read(t)
        delayed=self.late[a].read(t)
        if t<self.stop:
            super().decide(r)
        else:
            self.study.advance(r,self.processed,self.market)
            if self.state['pos'] or self.state['pending']:
                Trial.decide(self,r)
        for name,trial in self.variants.items():
            s=trial.state
            if t>=self.stop and not (s['pos'] or s['pending']):
                continue
            trial.metrics=self.metrics
            trial.history=self.history
            trial.market=self.market
            trial.processed=self.processed
            s['day']=self.state['day']
            trial.decide(dict(r,flow=delayed) if name=='both_late' else r)


def run(job):
    day,assets,minutes=job
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(':memory:')))
        variants={k:Variant(db(),k) for k in ('control','flow','breadth','both_late')}
        main=Replay(db(),day,assets,minutes,variants)
        last=stamp(day)
        seen=set()
        for r in merged([packets(day,a,minutes) for a in assets]):
            now=r.get('received',r['t'])
            if now<last or now>=main.start+minutes*MIN:
                raise ValueError('Receipt time out of order')
            last=now
            if r['type']=='gap':
                main.gap(r['asset'],now,r.get('reason','Snapshot reset'))
            else:
                main.tick(r,now)
                seen.add(r['asset'])
        if seen!=set(assets):
            raise ValueError('Incomplete session')
        stats=[]
        orders=[]
        for key,trial in {**variants,'both':main}.items():
            rows=ledger(trial)
            gross=math.fsum(r[-2] for r in rows)
            net=math.fsum(r[-1] for r in rows)
            stats.append([day,key,len(assets),minutes,main.updates,main.gaps,len(rows),trial.state['wins'],
                          len(trial.interruptions),gross,gross-net,net])
            orders.extend([day,key,*row,int(row[2] in trial.interruptions)] for row in rows)
        exits=main.db.execute("""SELECT asset,t,kind,checkpoint,features,early,standard,cost,closed
                    FROM exits WHERE status='done' ORDER BY checkpoint""").fetchall()
        return stats,orders,[[day,*row] for row in exits]


if __name__=='__main__':
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        results=[]
        for result in pool.map(run,JOBS):
            results.append(result)
            print(result[0][0][0],[(s[1],s[6],round(s[-1],4)) for s in result[0]],len(result[2]),flush=True)
    for i,(name,columns) in enumerate([
        ('summary','day rule assets minutes books gaps trades wins interruptions gross costs net'),
        ('orders','day rule asset signal entry decision exit reason cost proceeds gross net gap'),
        ('pairs','day asset t kind checkpoint features early standard cost closed')]):
        save_csv(DEST/(name+'.csv'),columns,[r for result in results for r in result[i]])
