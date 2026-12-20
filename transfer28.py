"""Rebuild account 11 signals from each quote's own history. Independent paper replay."""
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import numpy as np

from btc_strength import strength
from engine import CAPITAL
from exits import Exit,MARKETS
from market import STEP,utc,stamp
from minute_spot import read as tether, MINUTE
from regime_test import entries
from regime25_archive import lower_priority
from report import save_csv,atomic
from risk_replay import replay
from spot_archive import ASSETS,DAY,months
from strength_plan import assemble,sized,leaders
import usdc28

PLAN = json.loads(Path("plan28.json").read_text())
ORIGIN,LEFT,RIGHT = [stamp(PLAN[k]) for k in ("development_start","start","end_exclusive")]
OUT = Path("reports/transfer28")
CAP = PLAN["batch_cap"]
QUOTES = (PLAN["reference"],PLAN["primary"])


def quarters(raw):
    """Reconstruct OHLC only from traded minutes, carry the close for empty intervals."""
    m = raw.reshape(-1,15,8)
    if not np.isfinite(m).all():
        raise ValueError("Non-finite quarter")
    active = m[:,:,5]>0
    valid = active.any(1)
    i = np.arange(len(m))
    o = m[i,active.argmax(1),0]
    h = np.where(active,m[:,:,1],-np.inf).max(1)
    l = np.where(active,m[:,:,2],np.inf).min(1)
    c = m[i,14-active[:,::-1].argmax(1),3]
    for data in (o,h,l,c):
        data[~valid] = m[~valid,-1,3]
    return np.stack((o,h,l,c,m[:,:,5].sum(1),m[:,:,7].sum(1),m[:,:,6].sum(1)))


@lru_cache(maxsize=12)
def source(quote,asset,month):
    if quote not in QUOTES or asset not in ASSETS:
        raise ValueError("Unregistered market")
    return (tether if quote=="USDT" else usdc28.read)(asset,month)


def build_month(job):
    quote,month = job
    return np.stack([quarters(source(quote,a,month)) for a in ASSETS],axis=1)


def plans(data,quote):
    if (quote not in QUOTES or tuple(PLAN["assets"])!=ASSETS or
            data.shape!=(7,len(ASSETS),(RIGHT-ORIGIN)//STEP)):
        raise ValueError("Unexpected panel")
    btc = data[3,ASSETS.index("BTC")]
    calendar,rev,_ = entries(data[:6],ASSETS,btc,ORIGIN,LEFT,RIGHT)
    if len(calendar)!=(RIGHT-LEFT)//DAY:
        raise ValueError("Missing signal days")
    # Existing helpers carry a fixed four-character ticker suffix. All calculations
    # use the supplied panel and the suffix is rebound before loading any fills.
    rev = {d:sized(data,orders,False,ORIGIN,ASSETS) for d,orders in rev.items()}
    states,growth = {},{}
    for day in calendar:
        k = (day-ORIGIN)//STEP
        states[day] = strength(btc[k-1-30*96:k:96])
        if states[day].allow("either"):
            batch = leaders(data,ASSETS,day,ORIGIN,ASSETS)
            if batch:
                growth[day] = batch
    result = {}
    for rule in (PLAN["rule"],PLAN["control"]):
        orders,trend = assemble(states,rev,growth,rule)
        result[rule] = ({t:[replace(o,pair=o.pair[:-4]+quote) for o in group]
                         for t,group in orders.items()},trend)
    return result


def verify_reference(planned):
    with Path("reports/strength/orders.csv").open() as f:
        expected = [r for r in csv.DictReader(f) if r["basket"]=="main" and
                    r["rule"] in planned and utc(LEFT)<=r["planned_utc"]<utc(RIGHT)]
    for rule,(orders,trend) in planned.items():
        actual = [(utc(t),o.pair,int(t in trend),o) for t,batch in orders.items() for o in batch]
        reference = [r for r in expected if r["rule"]==rule]
        if len(actual)!=len(reference):
            raise ValueError(f"{rule} order mismatch {len(actual)} vs {len(reference)}")
        for (t,pair,is_trend,o),r in zip(actual,reference,strict=True):
            if (t,pair,is_trend)!=(r["planned_utc"],r["pair"],int(r["trend"])):
                raise ValueError(f"Different signal {t} {pair} vs {r}")
            np.testing.assert_allclose([o.open,o.capacity,o.weight],
                 [float(r[k]) for k in ("open","capacity","weight")],rtol=1e-8,atol=1e-8)
        print("Matched",rule,len(actual),flush=True)


def bars(o):
    quote = o.pair[-4:]
    month = utc(o.time)[:7]
    start = (o.time-stamp(month+"-01"))//MINUTE
    stop = start+(DAY-STEP-o.time%DAY)//MINUTE+1
    x = source(quote,o.pair[:-4],month)[start:stop]
    if len(x)!=stop-start or len(x)<45:
        raise ValueError("Insufficient minute coverage")
    active = x[:,5]>0
    if active[:15].any() and not math.isclose(x[active][0,0],o.open,rel_tol=1e-8):
        raise ValueError("Quote/price mismatch")
    avg = np.divide(x[:,5],x[:,4],out=x[:,0].copy(),where=x[:,4]>0)
    return np.column_stack((x[:,:4],x[:,5],avg,x[:,4],x[:,7]))


def capped(batch,cap):
    total = math.fsum(o.weight for o in batch)
    if not 0<total<=.60000001:
        raise ValueError("Bad allocation")
    scale = min(1.,cap/total) if cap else 1.
    return [replace(o,weight=o.weight*scale) for o in batch]


def evaluate(book,trend,market,second=False):
    def run(groups):
        if second:
            import second_replay
            trial = second_replay.Trial(**PLAN["second_entry"])
            s,d,trades = second_replay.simulate(groups,trend,trial,market,cooldown=True)
            return s[:5],d,trades
        s,d,_,trades = replay(groups,trend,"stopped",market,LEFT,RIGHT,reversal=Exit("time",lead=30))
        return [s[i] for i in (0,2,4,5,6)],d,trades
    stats,days,ledger = run(book)
    top = sorted(days,key=days.get,reverse=True)[:3]
    reduced,_,_ = run([(t,b) for t,b in book if utc(t)[:10] not in top])
    n,ret,dd,ex3,unfinished = stats
    net = math.fsum(r[-1] for r in ledger)
    if not math.isclose(net,ret*CAPITAL,abs_tol=1e-6):
        raise ValueError("Unbalanced trades")
    recent = math.prod(1+x for d,x in days.items() if d.startswith("2026"))-1
    funded = len({r[0][:10] if second else r[1][:10] for r in ledger if r[9 if second else 5]>0})
    passed = (funded>=PLAN["min_invested_days"] and dd<PLAN["drawdown_limit"] and
              min(ret,recent,reduced[1])>0 and not unfinished and not reduced[4])
    return [funded,n,net,dd,recent,reduced[1]*CAPITAL,unfinished," ".join(top),int(passed)],ledger


HEADER = "quote rule sizing market active_days trades net dd return_2026 net_replay_ex3 unfinished removed passed"


def process(quote):
    dates = list(months(usdc28.START,usdc28.END))
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        data = np.concatenate(list(pool.map(build_month,[(quote,m) for m in dates])),axis=2)
    planned = plans(data,quote)
    if quote=="USDT":
        verify_reference(planned)
    records,ledger,summary = [],[],[]
    for rule,(orders,trend) in planned.items():
        orders_log = [[rule,t,utc(t),o.pair,int(t in trend),o.open,o.capacity,o.weight]
                      for t,batch in orders.items() for o in batch]
        records.extend(orders_log)
        for size,cap in (("matched",CAP),("legacy",None)):
            if rule!=PLAN["rule"] and not cap:
                continue
            book = [(t,[(o,bars(o)) for o in capped(batch,cap)]) for t,batch in orders.items()]
            for market in MARKETS:
                row,log = evaluate(book,trend,market)
                key = [quote,rule,size,market.label]
                summary.append([*key,*row])
                ledger.extend([[*key,*r] for r in log])
                print(*key,*row[:3],round(row[5],3),flush=True)
    if quote=="USDT":
        for r in summary:
            if r[1:3]==["both","matched"]:
                expected = dict(normal=61.423,thin=45.492,late=54.090)
                if abs(r[6]-expected[r[3]])>.01:
                    raise ValueError("Reference P&L changed")
    save_csv(OUT/f"{quote}-orders.csv","rule ms planned_utc pair trend open capacity weight",records)
    save_csv(OUT/f"{quote}-minute.csv",HEADER,summary)
    save_csv(OUT/f"{quote}-trades.csv","quote rule sizing market pair entry exit qty vwap cost proceeds reason residual net",ledger)
    return sha256(data.tobytes()).hexdigest()


if __name__=="__main__":
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    which = QUOTES if len(sys.argv)==1 else (sys.argv[1],)
    for quote in which:
        h = process(quote)
        atomic(OUT/f"{quote}-inputs.json",json.dumps(dict(quote=quote,panel=h,plan=PLAN,
            sources={p:sha256(Path(p).read_bytes()).hexdigest() for p in
                     ("transfer28.py","usdc28.py","strength_plan.py","regime_test.py","risk_replay.py",
                      "walkforward.py","exits.py","shape_screen.py","btc_strength.py","technicals.py")}),indent=2))
