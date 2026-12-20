"""Paper-only experiment on realized taker flow and market breadth."""
from contextlib import closing
from statistics import median
import sqlite3
import sys

from exit25 import PairedExits
from ws_paper import ASSETS,BASE,RUN,DAY,STEP,MIN,Trial,Forward,monitor

DB=BASE/"data/flow25.sqlite3"
OUT=BASE/"reports/flow25"
STOP="paper25.stop"


def market(history,t):
    """Five-minute returns aligned to this exchange event, using received data only."""
    moves={}
    for asset,h in history.items():
        if not h or h[0][0]>t-5*MIN:
            continue
        end=next((p for at,p,_ in reversed(h) if t-5000<=at<=t),None)
        if end is None:
            continue
        start=next((p for at,p,_ in reversed(h) if at<=t-5*MIN),None)
        if start:
            moves[asset]=end/start-1
    ready='BTC' in moves and len(moves)>=6
    return dict(ready=ready,btc=moves.get('BTC'),median=median(moves.values()) if moves else None,
                down=sum(v<0 for v in moves.values())/len(moves) if moves else None,moves=moves)


def veto(r,context,*,check_market=True,check_flow=True):
    flow=r['flow']
    if check_market and not context['ready']:
        return 'Chybí přehled trhu'
    if check_flow and (not flow['ready'] or flow['buy']+flow['sell']<=0):
        return 'Neúplný tok obchodů'
    if check_market and context['btc']<=-.004 and context['down']>=.75 and context['median']<=-.003:
        return 'Společný pokles trhu'
    if check_flow and flow['buy']<=flow['sell']:
        return 'Převaha agresivních prodejů'
    return None


class Reference(Trial):
    number=25


class SingleFilter(Reference):
    """Independent paper portfolio for attributing the effect of one filter."""
    def request(self,r,current,reason,**context):
        breadth=market(self.history,r['t']) if self.check_market else None
        if veto(r,breadth,check_market=self.check_market,check_flow=not self.check_market):
            return
        why='Odraz bez společného poklesu' if self.check_market else 'Odraz potvrzený obchody'
        super().request(r,current,why,market=breadth)


class FlowOnly(SingleFilter):
    control_prefix="flow_"
    check_market=False


class BreadthOnly(SingleFilter):
    control_prefix="breadth_"
    check_market=True


class FlowAccount(Trial):
    number=25

    def __init__(self,db):
        self.study=PairedExits(db)
        self.last_veto={}
        super().__init__(db,paired=True,local_wait=True)

    def gap(self,a,t,reason):
        self.study.gap(a)
        super().gap(a,t,reason)

    def market(self,t):
        return market(self.history,t)

    def request(self,r,current,reason,**context):
        a,t=r['asset'],r['t']
        breadth=self.market(t)
        block=veto(r,breadth)
        if block:
            if self.last_veto.get(a)!=(t//MIN,block):
                self.log(t,a,'VETO',block,dict(book=r,market=breadth,metrics=current))
                self.last_veto[a]=(t//MIN,block)
            return
        super().request(r,current,'Odraz potvrzený obchody',market=breadth)
        self.study.start(r,self.processed,'entry',breadth)

    def decide(self,r):
        a,t=r['asset'],r['t']
        if self.study.nightly(self.processed):
            self.save()
        if self.study.advance(r,self.processed,self.market):
            self.save()
        super().decide(r)
        if (self.metrics.get(a) and t%DAY<DAY-65*MIN and t//DAY==self.state['day']
                and self.study.seen.get(a,-STEP)//STEP<t//STEP and r['flow']['ready']):
            ctx=self.market(t)
            if ctx['ready']:
                self.study.start(r,self.processed,'sample',ctx)
                self.save()


class Service(Forward):
    def __init__(self,db):
        self.db=db
        self.main=FlowAccount(db)
        self.control=Reference(db,paired=True,local_wait=True,control=True)
        self.flow=FlowOnly(db,paired=True,local_wait=True,control=True)
        self.breadth=BreadthOnly(db,paired=True,local_wait=True,control=True)
        self.save()

    @property
    def ledgers(self):
        return (self.main,self.control,self.flow,self.breadth)


def main():
    if sys.argv[1:]==["stop"]:
        RUN.mkdir(exist_ok=True,parents=True)
        (RUN/STOP).touch()
        return
    if sys.argv[1:]!=["run"]:
        raise SystemExit("Spouštějte přes paper_runner.py paper25")
    from paper25_view import publish
    DB.parent.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(DB)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        service=Service(db)
        monitor(service,stop_file=STOP,flow=True,report=lambda now:publish(service,now,OUT))


if __name__=="__main__":
    main()
