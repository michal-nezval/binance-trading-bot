"""Historical exposure diagnostics only. No path from this module to the observer."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from analog82 import parent,BASE
from prints81 import (PLAN,DATES,ASSETS,TICKET,MIN,TRADE,inventory,execute,compress,bars,tape,
                      save_csv,read,utc,stamp,digest,atomic,lower_priority,check,compare,rates)

OUT = Path("reports/capacity87")
SPEC = json.loads(Path("plan87.json").read_text())
TICKETS = np.array(SPEC["tickets"],dtype=float)
CASH = SPEC["capital"]
RECENT = DATES>=stamp("2026-01-01")


def load():
    check(digest(BASE/"result.json")==SPEC["parent"],"Changed model 81")
    check(0<TICKETS.min()==TICKET and TICKETS.max()<=CASH==PLAN["initial_cash"],"Invalid limits")
    scores = parent()
    slots = defaultdict(set)
    for d,i,a in np.argwhere(scores["single"]>0):
        slots[int(DATES[d]),int(a)].add(int(i))
    cache = {}
    for row in inventory(scores):
        k = stamp(row["day"]),ASSETS.index(row["asset"])
        if k not in slots:
            continue
        _,raw = bars(row["asset"],row["day"])
        x = tape(row,raw)
        cache[k] = raw[:,3].copy(),compress(x,slots[k])
        del x
        if len(cache)%20==0:
            print(len(cache),"/",len(slots),flush=True)
    check(set(slots)==set(cache),"Incomplete calendar")
    return scores["single"],cache


def window(net):
    if len(net)<365:
        raise ValueError("Short calendar")
    values = np.convolve(net,np.ones(365),"valid")
    best = int(values.argmax())
    return [values.min(),values[best],utc(int(DATES[best]))[:10],utc(int(DATES[best+364]))[:10]]


def budget(cash,ticket):
    if not (0<ticket<=CASH and cash>=0):
        raise ValueError("Invalid cash or ticket")
    return min(ticket,cash*(ticket/CASH))


def replay(p,cache,s,ticket,stop,exclude=()):
    cash = peak = float(CASH)
    dd = gross = fees = slippage = paid = submitted = 0.
    missed = partial = 0
    halt = ""
    net = np.zeros(len(DATES))
    trades = []
    delay,share,bc,sc = rates(s)
    slip = PLAN["scenarios"][s][2]
    for d in np.flatnonzero(p.max((1,2))>0):
        if halt:
            break
        if d in exclude:
            continue
        now = int(DATES[d])
        previous = -1
        start = cash
        for i in np.flatnonzero(p[d].max(1)>0):
            i = int(i)
            if previous>=i*15:
                continue
            a = int(p[d,i].argmax())
            limit = budget(cash,ticket)
            if limit<PLAN["minimum_submitted"]:
                halt = "minimum "+utc(now+i*900000)
                break
            submitted += limit
            result = execute(cache[now,a],i,limit,s)
            if result is None:
                missed += 1
                continue
            (first,last,why,cost,qty,left,value,pnl,marks),detail = result
            check(previous<first<last<1440 and 0<cost<=limit<=cash and 0<=left<=qty,"Bad order")
            previous = last
            partial += int(cost<limit-1e-8)
            paid += cost
            spent = cost/bc
            gross += value-spent
            fees += PLAN["fee"]*(spent*(1+slip)+value*(1-slip))
            slippage += slip*(spent+value)
            trades.append(["USDC",s,utc(now+i*900000),utc(now+first*60000),utc(now+last*60000),ASSETS[a],
                           p[d,i,a],why,limit,cost,qty,left,value,pnl,*detail])
            equity = cash+np.asarray(marks)
            peaks = np.maximum.accumulate(np.r_[peak,equity])[1:]
            dd = max(dd,float((1-equity/peaks).max()))
            peak = float(peaks[-1])
            cash += pnl
            if left>0 or (stop and dd>=.02):
                halt = ("inventory" if left else "drawdown")+" "+utc(now+last*60000)
                break
        net[d] = cash-start
    compare(gross-fees-slippage,net.sum())
    return net,trades,[len({r[2][:10] for r in trades}),len(trades),missed,partial,submitted,paid,gross,fees,
                       slippage,net.sum(),net[~RECENT].sum(),net[RECENT].sum(),100*dd,int(dd>=.2),halt]


def evaluate(p,cache):
    rows,trades,ledger = [],[],[]
    ref = read("days.csv",BASE)
    realized = {}
    for s in PLAN["scenarios"]:
        parent_rows = [r for r in ref if r["arm"]=="single" and r["scenario"]==s]
        np.testing.assert_array_equal([stamp(r["day"]) for r in parent_rows],DATES)
        for stop in (True,False):
            for ticket in SPEC["tickets"]:
                key = "guard" if stop else "stress",ticket
                net,orders,summary = replay(p,cache,s,ticket,stop)
                top = np.argsort(-net,kind="stable")[:3]
                reduced,_,again = replay(p,cache,s,ticket,stop,set(top))
                if ticket==TICKET:
                    np.testing.assert_array_equal(net,[float(r["net"]) for r in parent_rows])
                    np.testing.assert_array_equal(reduced,[float(r["replay_ex3"]) for r in parent_rows])
                if s=="normal":
                    realized[stop,ticket] = net
                rows.append([*key,s,*summary,reduced.sum(),again[-1],*window(net)])
                trades.extend([*key,*r] for r in orders)
                ledger.extend([*key,s,utc(int(d))[:10],v,w] for d,v,w in zip(DATES,net,reduced))
                if s=="normal":
                    print(*key,summary[9:15],reduced.sum(),flush=True)
    save_csv(OUT/"simulation.csv","mode ticket scenario days trades missed partial submitted paid gross fees slippage net net_2025 net_2026 dd_pct dd20 halt ex3 reduced_halt min365 max365 best_start best_end",rows)
    save_csv(OUT/"trades.csv","mode ticket "+TRADE+" entry_px buy_first_us buy_last_us sale_minute sell_first_us sell_last_us",trades)
    save_csv(OUT/"days.csv","mode ticket scenario day net ex3",ledger)
    return realized


if __name__=="__main__":
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    panel,cache = load()
    realized = evaluate(panel,cache)
    from bound87 import bounds
    bounds(panel,cache,realized)
    files = ("days.csv","simulation.csv","trades.csv","bound.csv","rolling.csv")
    code = ("sizing87.py","plan87.json","bound87.py","prints81.py","sequence67.py","tape71.py","stop79.py")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,files={f:digest(OUT/f) for f in files},
        sources={p:digest(Path(p)) for p in code}),indent=2))
