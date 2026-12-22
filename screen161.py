"""Evaluate the frozen screen at both decision clocks before opening any print outcomes."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
import numpy as np
import tail161 as tail
import context160 as ctx
import capacity158 as prev
from capacity158 import m,e,LOAD

g=prev.s.g
ROOT=m.BASE/"reports/screen161"


def version():
    return dict(prev.version(),**{k:m.digest(m.BASE/k) for k in ("tail161.py","screen161.py","plan161.json",
        "context160.py","reports/capacity158/result.json","reports/capacity158/audit.json")})


def run():
    code=version()
    schedule=e.prior.r.inputs()[0]
    reference=prev.s.read()
    files=LOAD(g.ROOT/"input.json")["files"]
    model=LOAD(g.ROOT/"model.json")["models"]["regime"]
    extra,partial=tail.read()
    history=deque(maxlen=8)
    screens={}
    with ThreadPoolExecutor(4) as pool:
        for month in g.t.g.spot.months("2024-03","2027-01"):
            panel=partial if month=="2026-12" else g.panel(month,files,pool)
            for i,raw in enumerate(panel,1):
                day=f"{month}-{i:02d}"
                group=schedule.get(day,{})
                if "broad2" in group:
                    records=screens[day]={}
                    for arm in ("broad2","broad3"):
                        if arm not in group:
                            continue
                        at,k=group[arm]
                        prefix=np.concatenate([*history,raw[:at]])[-ctx.HISTORY:]
                        pred=ctx.predict(prefix,k,model)
                        records[arm]=dict(immediate=at,asset=m.ASSETS[k],**pred)
                        if arm=="broad3":
                            row=reference[day,"regime"]
                            m.check((at,m.ASSETS[k],pred["take"])==(int(row["minute"]),row["asset"],int(row["take"])),
                                    "Changed baseline")
                            for field in ("probability","value"):
                                e.match(pred[field],float(row[field]))
                history.append(raw.copy())
    m.check(len(screens)==144 and sum("broad3" in v for v in screens.values())==55 and code==version(),"Coverage")
    ROOT.mkdir(exist_ok=True,parents=True)
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,extra=extra,days=screens),indent=2,allow_nan=False))
    print(len(screens),sum(v["broad2"]["take"] for v in screens.values()))


if __name__=="__main__":
    m.lower_priority()
    run()
