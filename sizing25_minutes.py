"""Longer sizing stress test with minute turnover and no historical order book."""
from lag25 import OUT as QA
from market import utc
from minute_spot import START,END,MINUTE
from review25 import load
from sizing25 import ARMS,volatility,fraction
from sizing25_replay import DEST,lower_priority
from spot_archive import ASSETS,DAY,months
from ws_minutes import FIRST,LAST,CAPITAL,Rule,simulate,panel

from report import save_csv

MODES=(Rule("normal",True),Rule("late",True,delay=3),Rule("stress",True,slip=.002))


def signal_vol(bars,i,a):
    if i<14:
        raise ValueError("Insufficient minute history")
    return volatility(bars[a][i-14:i+1,3])


def run():
    calendar=load(QA/"days.csv")
    if [r["date"] for r in calendar]!=[utc(t)[:10] for t in range(FIRST,LAST,DAY)]:
        raise ValueError("Incomplete integrity checks")
    wanted={r["date"] for r in calendar if r["used"]=="1"}
    seen=set()
    accounts={(mode.name,k):(CAPITAL,FIRST) for mode in MODES for k in ARMS}
    daily,orders=[],[]
    for month in months(START,END):
        for t,bars,opportunities in panel(month):
            day=utc(t)[:10]
            if day not in wanted:
                continue
            seen.add(day)
            events=opportunities[1]
            cache={}
            def vol(i,a):
                if (i,a) not in cache:
                    cache[i,a]=signal_vol(bars,i,a)
                return cache[i,a]
            for mode in MODES:
                for arm in ARMS:
                    cash,ready=accounts[mode.name,arm]
                    trades,end,until=simulate(bars,events,mode,cash,(ready-t)//MINUTE,
                                              sizing=lambda i,a:fraction(arm,vol(i,a)))
                    accounts[mode.name,arm]=end,t+until*MINUTE
                    daily.append([day,mode.name,arm,len(events),len(trades),cash,end,end-cash])
                    for r in trades:
                        v=vol(r[1]-1,ASSETS.index(r[0]))
                        orders.append([day,mode.name,arm,*r,v,fraction(arm,v)])
        if month.endswith(("01","07","11")):
            print(month,len(orders),flush=True)
    if wanted!=seen:
        raise ValueError("Missing or repeated sessions")
    DEST.mkdir(exist_ok=True,parents=True)
    save_csv(DEST/"minutes-days.csv","day mode arm signals trades start end net",daily)
    save_csv(DEST/"minutes-orders.csv","day mode arm asset signal entry decision exit reason cost proceeds gross net participation vol fraction",orders)
    print({k:round(v-CAPITAL,2) for k,(v,t) in accounts.items()})


if __name__=="__main__":
    lower_priority()
    run()
