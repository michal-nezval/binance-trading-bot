"""Full independent portfolios for account 25 flow entries with a 60-minute deadline."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
import sqlite3

from archive25 import MARKETS,MINUTES,REGIME_CHECK
from exit25_replay import Replay,Timed
from market import stamp
from paper25 import OUT
from regime25_archive import lower_priority
from regime25_replay import KNOWN
from report import save_csv
from sizing25 import ARMS,points,volatility,fraction
from ws_basket_replay import merged,packets
from ws_paper import CAPITAL,MIN
from ws_replay import ledger

DEST=OUT/"sizing"
DATES=tuple(sorted(REGIME_CHECK+KNOWN))


class Sized(Timed):
    def __init__(self,db,arm):
        self.arm=arm
        self.windows={}
        super().__init__(db,"flow")

    def request(self,r,current,reason,**context):
        super().request(r,current,reason,**context)
        if self.state["pending"]:
            key=r["asset"],r["t"]
            window=points(self.history[key[0]],key[1])
            self.vol=volatility([price for _,price in window])
            self.windows[key]=window

    def position_limit(self):
        return fraction(self.arm,self.vol)


def replay(day):
    last=start=stamp(day)
    seen=set()
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        trials={arm:Sized(db(),arm) for arm in ARMS}
        feed=Replay(db(),day,trials)
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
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
            raise ValueError("Incomplete market coverage")
        summary,orders,samples=[],[],[]
        for arm,trial in trials.items():
            rows=ledger(trial)
            summary.append([day,arm,feed.updates,feed.gaps,len(trial.windows),len(rows),
                            trial.state["wins"],trial.state["cash"]-CAPITAL])
            for row in rows:
                window=trial.windows[row[0],row[1]]
                vol=volatility([price for _,price in window])
                orders.append([day,arm,*row,int(row[2] in trial.interruptions),vol,fraction(arm,vol)])
                samples.extend([day,arm,row[0],row[1],t,p] for t,p in window)
        save_csv(DEST/f"{day}-daily.csv","day arm books gaps signals trades wins net",summary)
        save_csv(DEST/f"{day}-orders.csv","day arm asset signal entry decision exit reason cost proceeds gross net gap vol fraction",orders)
        save_csv(DEST/f"{day}-samples.csv","day arm asset signal time bid",samples)
        return day,[(r[1],r[5],round(r[7],3)) for r in summary]


if __name__=="__main__":
    lower_priority()
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2,initializer=lower_priority) as pool:
        for row in pool.map(replay,DATES):
            print(row,flush=True)
