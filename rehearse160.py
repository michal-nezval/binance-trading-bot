"""Replay all 55 screens with their original closed-minute context. No prospective writes."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import settle160 as s
import score157 as ref
from observe160 import ctx,m,base,LOAD,MODEL,MINUTE,utc,w


def run():
    bins,books,x,models=base.e.inputs()
    targets=ref.read()
    known=LOAD(ref.ROOT/"input.json")["files"]
    info=LOAD(m.BASE/"reports/capacity158/result.json")
    screen=LOAD(MODEL)["models"]["regime"]
    prior=deque(maxlen=8)
    states={}
    fills=dict.fromkeys(s.CASES,0)
    count=accepted=0
    with ThreadPoolExecutor(4) as pool:
        for month in ref.g.t.g.spot.months("2024-03","2026-12"):
            for i,raw in enumerate(ref.g.panel(month,known,pool),1):
                day=f"{month}-{i:02d}"
                if day in books:
                    book,key=books[day]
                    _,minute,k=key
                    panel=np.concatenate([*prior,raw[:minute]])[-ctx.HISTORY:]
                    signal=ctx.predict(panel,m.ASSETS.index(k),screen)
                    target=targets[day,"regime"]
                    for field in ("probability","value"):
                        base.e.match(signal[field],float(target[field]))
                    m.check(int(signal["take"])==int(target["take"]),"Different decision")
                    count+=1
                    accepted+=int(signal["take"])
                    item=dict(**signal,asset=k,at=m.stamp(day)+minute*MINUTE)
                    states=s.simulate(states,key,book,x,models,item)
                    for name,v in states.items():
                        fills[name]+=int(bool(v["trade"]))
                prior.append(raw.copy())
    for name,(arm,sc) in s.CASES.items():
        expected=info["groups"]["combined"][sc]["2000"]["regime" if arm=="filtered" else "all"]["standard"]
        actual=states[name]
        base.e.match(actual["cash"]-10000,expected["net"])
        base.e.match(actual["drawdown"]*100,expected["drawdown_pct"])
        m.check(fills[name]==expected["filled"] and actual["halt"]==expected["halt"],"Account mismatch")
    m.check(count==55 and accepted==36,"Changed coverage")
    print(count,accepted,len(states),states["filtered_normal"]["cash"]-10000,flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
