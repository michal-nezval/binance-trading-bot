"""Historical entry tests for same-price bid support at the original 60-minute horizon."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
from itertools import tee
import sqlite3

from archive25 import MARKETS,MINUTES
from exit25_replay import Timed
from market import stamp
from paper25 import OUT,veto
from regime25_archive import lower_priority
from replay25 import Rolling,trades
from report import save_csv
from sizing25_replay import DATES
from support25 import ARMS,FIELDS,History,allowed
from ws_basket_replay import merged,packets
from ws_paper import Trial,MIN,CAPITAL,qualifies
from ws_replay import ledger

DEST=OUT/"support"


class Filter(Timed):
    def __init__(self,db,arm,feed):
        self.arm=arm
        self.feed=feed
        self.ready={}
        self.checks=[]
        super().__init__(db,"flow")

    def request(self,r,current,reason,**context):
        a,t=r["asset"],r["t"]
        if t<self.ready.get(a,0) or veto(r,None,check_market=False):
            return
        stats=self.feed.inspect(a,t)
        accept=allowed(self.arm,stats["state"])
        self.checks.append([self.arm,a,t,int(accept),*(stats[f] for f in FIELDS)])
        if not accept:
            self.ready[a]=t+MIN
            return
        super().request(r,current,reason,**context)


class Feed(Trial):
    def __init__(self,db,day):
        self.windows={a:History() for a in MARKETS}
        self.tapes={}
        self.flows={}
        self.current={}
        self.levels=[]
        self.variants={}
        for a in MARKETS:
            one,three=tee(trades(a,day,MINUTES,with_price=True))
            self.flows[a]=Rolling((r[:3] for r in one),1000)
            self.tapes[a]=(three,next(three,None))
        super().__init__(db,paired=True,local_wait=True)

    def gap(self,a,t,reason):
        self.windows[a]=History()
        for trial in self.variants.values():
            pos=trial.state["pos"]
            if pos and a==pos["asset"]:
                trial.interruptions.add(pos["entry"])
            trial.gap(a,t,reason)
        super().gap(a,t,reason)

    def inspect(self,a,t):
        if (a,t) not in self.current:
            stats,rows=self.windows[a].inspect(t)
            self.current[a,t]=stats
            self.levels.extend([[a,t,*r] for r in rows])
        return self.current[a,t]

    def decide(self,r):
        a,t=r["asset"],r["t"]
        window=self.windows[a]
        tape,head=self.tapes[a]
        while head and head[0]<=(t-3000)*1000:
            at,value,buy,p=head
            if not buy:
                window.sales.append((at,value,p))
            head=next(tape,None)
        self.tapes[a]=tape,head
        window.book(t,r.pop("support_bids"))
        r["flow"]=self.flows[a].read(t)
        candidate=qualifies(self.metrics.get(a))
        for trial in self.variants.values():
            s=trial.state
            if candidate or s["pending"] or s["pos"]:
                s["day"]=self.state["day"]
                trial.history=self.history
                trial.metrics=self.metrics
                trial.processed=self.processed
                trial.decide(r)


def replay(day):
    last=start=stamp(day)
    seen=set()
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        feed=Feed(db(),day)
        feed.variants={k:Filter(db(),k,feed) for k in ARMS}
        for r in merged([packets(day,a,MINUTES,support=True) for a in MARKETS]):
            now=r.get("received",r["t"])
            if not last<=now<start+MINUTES*MIN:
                raise ValueError("Invalid archive clock")
            last=now
            if r["type"]=="gap":
                feed.gap(r["asset"],now,r.get("reason","Snapshot reset"))
            else:
                feed.tick(r,now)
                seen.add(r["asset"])
        if seen!=set(MARKETS):
            raise ValueError("Incomplete markets")
        summary,orders,checks=[],[],[]
        for arm,trial in feed.variants.items():
            rows=ledger(trial)
            checks.extend([[day,*r] for r in trial.checks])
            summary.append([day,arm,feed.updates,feed.gaps,len(trial.checks),sum(1-r[3] for r in trial.checks),
                            len(rows),trial.state["wins"],trial.state["cash"]-CAPITAL])
            orders.extend([[day,arm,*r,int(r[2] in trial.interruptions),feed.current[r[0],r[1]]["state"]] for r in rows])
        save_csv(DEST/f"{day}-orders.csv","day arm asset signal entry decision exit reason cost proceeds gross net gap state",orders)
        save_csv(DEST/f"{day}-checks.csv","day arm asset signal accept "+" ".join(FIELDS),checks)
        save_csv(DEST/f"{day}-levels.csv","asset signal price initial final kept sold padded covered lost unseen",feed.levels)
        save_csv(DEST/f"{day}-daily.csv","day arm books gaps checks rejected trades wins net",summary)
        return day,[(r[1],r[5],r[6],round(r[8],3)) for r in summary]


if __name__=="__main__":
    lower_priority()
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2,initializer=lower_priority) as pool:
        for result in pool.map(replay,DATES):
            print(result,flush=True)
