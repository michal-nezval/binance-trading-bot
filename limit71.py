"""Chronological paper comparison of market entry and a price-constrained order."""
from pathlib import Path
import json
import numpy as np
from source71 import OUT,SPEC,ASSETS,LAST,DATES,original,utc,digest,check,save_csv,atomic,lower_priority
from tape71 import prepare,PLAN,MIN,stamp
from replay70 import SUMMARY,TRADE,Account,compare,read
from sequence67 import consume,rates,sell_time
from attribution44 import intervals

CONTROL = Path("reports/tails68")
METHODS = ("market","limit")


def bid(stream,first,stop,price,budget,share,buy):
    # A print at the threshold is not sufficient evidence of a trade-through.
    times,qty,_,px = stream
    lo,hi = np.searchsorted(times,[first*MIN,stop*MIN])
    below = px[lo:hi]<price-1e-12*price
    if not below.any():
        return None
    ts = times[lo:hi][below]
    available = share*np.cumsum(qty[lo:hi][below])
    cap = budget/(price*buy)
    ends = np.arange(first+1,stop+1,dtype=np.int64)*MIN
    cumulative = np.minimum(cap,np.r_[0.,available][np.searchsorted(ts,ends)])
    last = min(len(ts)-1,int(np.searchsorted(available,cap)))
    return cumulative,int(ts[0]),int(ts[last])


def execute(info,i,budget,scenario,method):
    if method not in METHODS or not 0<=i<LAST or budget<PLAN["minimum_submitted"]:
        raise ValueError("Invalid request")
    prior,raw,(buys,sells) = info
    delay,share,buy,sell = rates(scenario)
    start = i*15
    first,stop = start+delay,start+15
    close = raw[:,3]
    limit = (close[start-1] if start else prior)*(1-SPEC["discount"])
    if method=="market":
        entry = consume(buys[:3],first,first+1,budget/buy,share,True)
        if entry is None:
            return None
        spent,qty,begin,done = entry
        price = spent/qty
        cumulative = np.full(stop-first,qty)
    else:
        entry = bid(sells,first,stop,limit,budget,share,buy)
        if entry is None:
            return None
        cumulative,begin,done = entry
        qty = cumulative[-1]
        price = limit
        spent = qty*price
    paid = min(budget,spent*buy)
    when,reason = sell_time(close,start,price)
    sale = when+delay
    path = list(cumulative*(close[first:stop]*sell-price*buy))
    path.extend(qty*close[stop:sale]*sell-paid)
    left,received = qty,0.
    for j in range(sale,1440):
        leg = consume(sells[:3],j,j+1,left,share,False)
        if leg is not None:
            sold,value,_,_ = leg
            left -= sold
            received += value
        path.append((received+left*close[j])*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    net = received*sell-paid
    path[-1] = net
    check(len(path)==j-first+1 and first<=begin//MIN<=done//MIN<stop<=when,"Invalid clocks")
    # For delayed partial orders the mark series begins only when inventory exists.
    fill = begin//MIN
    return (fill,j,reason,paid,qty,left,received,net,path[fill-first:]),(limit,price,begin,done,sale)


def run(p,cache,method,s,excluded=()):
    a = Account("USDC",s,excluded)
    a.details = []
    for d,day in enumerate(DATES):
        day = int(day)
        def place(_,asset,i,budget,scenario,mark):
            output = execute(cache[day,asset],i,budget,scenario,method)
            if output is None:
                return None
            result,details = output
            a.details.append(details)
            return result
        a.day(day,p[d],None,order=place)
    return a


def fixed(cache):
    rows = []
    for r in read("trades.csv",CONTROL):
        if (r["quote"],r["scenario"])!=("USDC","normal"):
            continue
        when = r["decision"]
        i = int(when[11:13])*4+int(when[14:])//15
        info = cache[stamp(when[:10]),ASSETS.index(r["asset"])]
        market,limit = [execute(info,i,float(r["budget"]),"normal",m) for m in METHODS]
        check(market is not None,"Lost market fill")
        compare(market[0][3],r["cost"])
        net = limit[0][7] if limit else 0.
        rows.append([when,r["asset"],r["budget"],r["net"],market[0][7],net,net-market[0][7],
                     market[0][3],limit[0][3] if limit else 0.,market[0][2],limit[0][2] if limit else "miss"])
    save_csv(OUT/"fixed.csv","decision asset budget minute market limit delta market_paid limit_paid market_exit limit_exit",rows)


def main():
    lower_priority()
    p = original()
    cache,facts = prepare(p)
    save_csv(OUT/"coverage.csv","day asset candidates trades retained",facts)
    fixed(cache)
    summaries,orders,ledger,stats = [],[],[],[]
    for s in PLAN["scenarios"]:
        values = {}
        for m in METHODS:
            a = run(p,cache,m,s)
            reduced = run(p,cache,m,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
            row = a.summary(reduced)
            print(m,*row,flush=True)
            summaries.append([m,*row])
            orders.extend([m,*r,*detail] for r,detail in zip(a.trades,a.details,strict=True))
            ledger.extend([m,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items())
            values[m] = np.array(list(a.days.values()))
        cols = [values["market"],values["limit"],values["limit"]-values["market"]]
        _,ci,n = intervals(np.column_stack([np.ones(len(DATES)),*cols]))
        for j,label in enumerate(("market","limit","difference")):
            stats.append([s,label,cols[j].sum(),*(len(DATES)*ci[:,j]),n])
    save_csv(OUT/"simulation.csv","method "+SUMMARY,summaries)
    save_csv(OUT/"trades.csv","method "+TRADE+" threshold entry_px first_us last_us sale_minute",orders)
    save_csv(OUT/"days.csv","method scenario day net replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","scenario metric total lo hi draws",stats)
    passed = all(r[-1] for r in summaries if r[0]=="limit") and all(r[3]>0 for r in stats if r[0]=="normal" and r[1]!="market")
    paths = ["tape71.py","limit71.py","sequence67.py","minute61.py","replay40.py","plan71.json"]
    files = ("simulation.csv","trades.csv","days.csv","intervals.csv","coverage.csv","fixed.csv","sources.json")
    atomic(OUT/"result.json",json.dumps(dict(usdc_stage=bool(passed),sources={p:digest(Path(p)) for p in paths},
           files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
