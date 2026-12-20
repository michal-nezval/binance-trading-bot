"""Form intraday orders at midnight using yesterday's BTC and asset closes."""
import csv
from dataclasses import replace
from pathlib import Path

from btc_strength import RULES,strength
from exits import Exit
from market import STEP,utc,parse
from regime_test import FIRST,LAST,ORIGIN,entries
from report import save_csv
from rotation_data import panel,POOL
from rsi_size import weights
from shape_screen import values_at,make_orders
from spot_archive import ASSETS,DAY,HALTS,checked_month
from staging_replay import ROTATION,read_orders
from technical_test import signal
from trend_shape import select,favor_weights

OUT=Path("reports/strength")
UNIVERSES=("main","rotation")


def btc_closes(series,origin):
    """Recover only verified final closes for volatility history, never allow trades on halt days."""
    result=series.copy()
    for day in HALTS:
        j=(day+DAY-origin)//STEP-1
        if 0<=j<len(series):
            start=day+DAY-STEP
            raw=checked_month("BTC",utc(day)[:7])[-1]
            close,=parse([r for r in raw if r[0]==start],start)
            result[j]=close.close
    return result


def monthly():
    pools={}
    with (ROTATION/"selection.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["rule"]=="trades":
                pools.setdefault(r["month"],[]).append(r["asset"])
    if not pools or any(len(p)!=8 or len(set(p))!=8 for p in pools.values()):
        raise ValueError("Invalid monthly selection")
    return pools


def sized(data,orders,up,origin=ORIGIN,names=POOL):
    return list(weights("guarded",[(o,up,signal(data,o,names,origin)) for o in orders]))


def leaders(data,pool,d,origin=ORIGIN,names=POOL):
    k=(d-origin)//STEP
    values=values_at(data,names,pool,k)
    if values is None:
        values={a:{"weekly":data[3,names.index(a),k-1]/data[3,names.index(a),k-1-96*7]-1}
                for a in pool}
        recent=()
    else:
        recent=select(values,"recent")
    chosen=select(values,"weekly")
    if not chosen:
        return None
    batch=sized(data,make_orders(data,names,chosen,d,k),True,origin,names)
    limits=favor_weights({o.pair[:-4]:o.weight for o in batch},recent)
    return [replace(o,weight=limits[o.pair[:-4]]) for o in batch]


def assemble(states,rev,growth,rule):
    orders,trend={},{}
    for day in sorted(rev.keys()|growth.keys()):
        up=day in growth and states[day].allow(rule)
        batch=growth[day] if up else rev.get(day)
        if batch:
            t=batch[0].time
            if any(o.time!=t for o in batch) or t//DAY!=day//DAY:
                raise ValueError("Unaligned order batch")
            orders[t]=batch
            if up:
                trend[t]=Exit("day",hold=1440,lead=30)
    return orders,trend


def generate(data):
    from rotation_run import split
    base=read_orders(ROTATION/"orders.csv","main")
    reference={"main":base,"rotation":split(read_orders(ROTATION/"orders.csv","trades"),base)}
    pools=monthly()
    btc=data[3,POOL.index("BTC")]
    calendar,rev,_=entries(data[:6,[POOL.index(a) for a in ASSETS]],ASSETS,btc)
    btc=btc_closes(btc,ORIGIN)
    rev={d:sized(data,orders,False) for d,orders in rev.items()}
    states={}
    growth={u:{} for u in UNIVERSES}
    audit=[]
    for day in calendar:
        k=(day-ORIGIN)//STEP
        state=states[day]=strength(btc[k-1-30*96:k:96])
        audit.append([utc(day)[:10],int(state.fixed),None if state.scaled is None else int(state.scaled),
                      state.week,state.month,int(day in rev)])
        if not state.allow("either"):
            continue
        for u,pool in (("main",ASSETS),("rotation",pools[utc(day)[:7]])):
            batch=leaders(data,pool,day)
            if batch is not None:
                growth[u][day]=batch
    books={}
    for u in UNIVERSES:
        for rule in RULES:
            orders,trend=books[u,rule]=assemble(states,rev,growth[u],rule)
            if rule=="fixed" and (orders!=reference[u][0] or set(trend)!=set(reference[u][1])):
                raise ValueError("Baseline order mismatch: "+u)
            print(u,rule,len(orders),len(trend),sum(map(len,orders.values())),flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"signals.csv","date fixed scaled weekly_score monthly_score reversal",audit)
    save_csv(OUT/"orders.csv","basket rule planned_utc pair trend open capacity weight",
             ([u,r,utc(t),o.pair,int(t in trend),o.open,o.capacity,o.weight]
              for (u,r),(book,trend) in books.items() for t,batch in book.items() for o in batch))
    return books


if __name__=="__main__":
    generate(panel())
