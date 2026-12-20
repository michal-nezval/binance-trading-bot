"""Replay the same market events with and without a predeclared down-market veto."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
import sqlite3
import sys

from archive25 import MARKETS,MINUTES,REGIME_CHECK
from exit25_replay import BASE,NEW,Replay,Timed
from market import stamp
from paper25 import OUT
from regime25 import asof,day_states
from regime25_archive import lower_priority
from report import save_csv
from ws_basket_replay import merged,packets
from ws_paper import CAPITAL,MIN
from ws_replay import ledger

KNOWN=tuple(sorted(BASE+NEW))
DEST=OUT/'regime'
ARMS=('control','flow60','veto60','flow30','veto30')


class Trend(Timed):
    def __init__(self,db,arm,states):
        self.arm=arm
        self.states=states
        self.blocks=set()
        super().__init__(db,'control' if arm=='control' else '30m' if arm.endswith('30') else 'flow')

    def request(self,r,current,reason,**context):
        if self.arm.startswith('veto') and asof(self.states,r['t']).regime=='down':
            f=r['flow']
            if f['ready'] and f['buy']>f['sell']:
                self.blocks.add((r['asset'],r['t']//MIN))
            return
        super().request(r,current,reason,**context)


def run(day):
    states=day_states(day)
    last=stamp_start=stamp(day)
    seen=set()
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(':memory:')))
        variants={k:Trend(db(),k,states) for k in ARMS}
        feed=Replay(db(),day,variants)
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            now=r.get('received',r['t'])
            if not last<=now<stamp_start+MINUTES*MIN:
                raise ValueError('Invalid receipt time')
            last=now
            if r['type']=='gap':
                feed.gap(r['asset'],now,r.get('reason','Snapshot reset'))
            else:
                feed.tick(r,now)
                seen.add(r['asset'])
        if seen!=set(MARKETS):
            raise ValueError('Incomplete basket')
        summary,orders=[],[]
        for arm,trial in variants.items():
            rows=ledger(trial)
            summary.append([day,arm,feed.updates,feed.gaps,len(rows),trial.state['wins'],
                            len(trial.interruptions),trial.state['cash']-CAPITAL,len(trial.blocks)])
            for r in rows:
                s=asof(states,r[1])
                if arm.startswith('veto') and s.regime=='down':
                    raise ValueError('Unexpected trade in downtrend')
                orders.append([day,arm,*r,int(r[2] in trial.interruptions),s.boundary,s.btc,s.rising,s.falling,s.regime])
        return summary,orders,[[day,s.boundary,s.btc,s.rising,s.falling,s.regime] for s in states.values()]


if __name__=='__main__':
    dates={'known':KNOWN,'check':REGIME_CHECK}[sys.argv[1]]
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2,initializer=lower_priority) as pool:
        for data in pool.map(run,dates):
            day=data[0][0][0]
            for rows,name,fields in zip(data,('daily','orders','states'),(
                    'day rule books gaps trades wins interrupted net blocked_asset_minutes',
                    'day rule asset signal entry decision exit reason cost proceeds gross net gap boundary btc rising falling regime',
                    'day boundary btc rising falling regime')):
                save_csv(DEST/f'{day}-{name}.csv',fields,rows)
            print(day,[(r[1],r[4],round(r[7],3)) for r in data[0]],flush=True)
