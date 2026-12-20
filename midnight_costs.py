"""Cost attribution and passive price experiments, confined to paper history."""
import csv
import math
from dataclasses import replace

from book_stress import profile,engine,crossed
from daily_switch import evaluate
from engine import Costs
from evening_bid import choose,DEADLINE
from exits import MARKETS,fill
from liquidity import MAX_SPREAD
from market import utc
from midnight_profit import cases
from midnight_choice import OUT as REF
from minute_spot import MINUTE
from prior_size import sizing
from report import save_csv
from resting import Limits,available
from weekly_policy import allowed
from weekly_session import attribution
from weekly_windows import gaps

OUT=REF.parent/"execution"
ROUTES={"original":("original",None),"delayed":("delayed",None),
        "near":("near",None),"far":("far",None),"strict":("far_strict",None),
        "offer":("original",False),"offer_strict":("original",True),
        "both":("far",False),"both_strict":("far_strict",True)}


def costs(paid,sold,passive_buy,passive_sale,c):
    """Same fills without fee and slip. Embedded spread and adverse stop gaps remain."""
    if not (0<=paid<math.inf and 0<=passive_sale<=sold+1e-8 and 0<=sold<math.inf):
        raise ValueError("Invalid cash flow")
    buy=paid/(1+c.fee) if passive_buy else paid/c.buy
    sale=passive_sale/(1-c.fee)+(sold-passive_sale)/c.sell
    fee=paid-paid/(1+c.fee)+sold/(1-c.fee)-sold
    slip=(0. if passive_buy else buy*c.slip)+(sold-passive_sale)/c.sell*c.slip
    gross=sale-buy
    if not math.isclose(gross-fee-slip,sold-paid,abs_tol=1e-8):
        raise ValueError("Cash flow mismatch")
    return buy,sale,gross,fee,slip,sold-paid


def sale_capacity(bars,mode,strict):
    rule=Limits(.0015,penetration=.0005 if strict else .0001,confirmation=strict)
    def at(i,target):
        return available(bars[i],target,False,rule,mode.participation)
    return at


def executor(key,params,stress,records):
    buy,sell=ROUTES[key]
    def execute(groups,policy,mode,*,budget,capital,record):
        (t,orders),=groups
        (o,raw),=orders
        if (len(raw)!=1411 or policy.hold!=1440 or policy.name!="extra" or
                policy.switch_signal is not None and policy.switch_signal<=DEADLINE):
            raise ValueError("Invalid midnight trading window")
        *_,depth,spread=params[o.pair[:-4]]
        if not stress:
            depth,spread=math.inf,0.
        c=Costs(slip=mode.slip)
        amount=budget(capital,o.weight,o.capacity,c.buy)
        cap=min(depth,o.capacity) if spread<=MAX_SPREAD else 0.
        k,bid,route=choose(raw,mode,buy)
        bars=crossed(raw,k,spread)
        sales=[]
        offer=sale_capacity(raw,mode,sell) if sell is not None else None
        curve,details=fill(bars,amount,cap,replace(policy,entry_wait=k-mode.delay),mode,
                           resting_buy=bid,resting_sell=offer,partial_log=sales)
        qty,paid,price,sold,i,reason,left=details
        passive=math.fsum(r[2] for r in sales)
        if (paid>amount+1e-7 or qty*price>cap+1e-7 or left or math.fsum(r[1] for r in sales)>qty+1e-10
                or not math.isclose(curve[-1],sold-paid,abs_tol=1e-8)):
            raise ValueError("Invalid midnight settlement")
        entry,end=utc(t+k*MINUTE),utc(t+i*MINUTE)
        amounts=costs(paid,sold,bid is not None,passive,c)
        records.append([o.pair,entry,end,route,reason,paid,sold,passive,*amounts])
        trade=[o.pair,entry,end,qty,price,paid,sold,reason,left,sold-paid]
        record(t,capital+curve)
        ret=(sold-paid)/capital
        return [mode.label,"extra",int(qty>0),int(qty>0),ret,None,None,None,0],[trade],{utc(t)[:10]:ret}
    return execute


def summarize(stats,log,left,right,records):
    if stats[9] or stats[10]:
        raise ValueError("Incomplete simulation")
    weeks=list(attribution(log,left,right))
    for r,x in zip(records,(r for r in log if r[1]),strict=True):
        if (r[:3]!=x[2:5] or r[5]!=x[5] or not math.isclose(r[-1],x[-1],abs_tol=1e-9)):
            raise ValueError("Different execution records")
    filled=[r for r in records if r[5]>0]
    paid=math.fsum(r[5] for r in filled)
    buy,sale,gross,fee,slip,pnl=[math.fsum(r[i] for r in filled) for i in range(8,14)]
    return [stats[3],stats[4] if right-left>=365*86400000 else "",stats[5],stats[6],
            len(weeks),sum(w[6]>0 for w in weeks),sum(r[2]>168 for r in gaps(log)),len(filled),
            sum(r[-1]>0 for r in filled),sum(r[3]=="passive" for r in filled),
            sum(r[7]>0 for r in filled),sum(r[4]=="limit" for r in filled),
            paid,gross,fee,slip,pnl,100*pnl/paid,10000*gross/(buy+sale)]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    params=profile()
    rows,trades,ledger=[],[],[]
    for label,left,right,plan,trend,bars,*_ in cases():
        for mode in MARKETS[:2]:
            stress=label in ("full","recent") and mode.label=="thin"
            primary=engine("stress" if stress else "original",params,{},trend,[])
            for key in ROUTES:
                records=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=primary,extra_executor=executor(key,params,stress,records))
                result=summarize(stats,log,left,right,records)
                if key=="original":
                    ref=refs[label,mode.label]
                    for j,k in ((0,"net"),(2,"dd"),(3,"extra_net"),(5,"wins"),(7,"entries"),(12,"paid"),(16,"pnl")):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Different reference account "+k)
                prefix=[label,mode.label,key]
                rows.append([*prefix,*result])
                trades.extend([*prefix,*r] for r in records)
                ledger.extend([*prefix,*r] for r in log)
                print(*prefix,result[5],*result[7:12],round(result[16],3),round(result[17],3),flush=True)
    save_csv(OUT/"summary.csv","period market rule net cagr dd extra_net weeks wins gaps entries profitable "
             "passive_buys passive_sales completed_limits paid gross fee slip pnl per100 breakeven_bp",rows)
    save_csv(OUT/"orders.csv","period market rule pair entry sale route reason paid sold passive_sale "
             "gross_buy gross_sale gross fee slip pnl",trades)
    save_csv(OUT/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",ledger)


if __name__=="__main__":
    run()
