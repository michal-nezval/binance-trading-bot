"""Replay a brief passive bid, then cancel and cross on a fixed deadline. Paper only."""
from dataclasses import replace
import csv
import math

from daily_switch import evaluate
from engine import Costs
from exits import MARKETS,fill
from market import utc
from minute_spot import MINUTE
from premium_combined import paired
from prior_drop import cases,OUT as REF
from prior_size import sizing
from report import save_csv
from resting import Limits,available

OUT=REF.parents[2]/"evening-bid"
RULES={"original":None,"delayed":None,
       "near":Limits(.0005,expiry=11),"far":Limits(.0015,expiry=11),
       "strict":Limits(.0005,expiry=11,penetration=.0005,confirmation=True),
       "far_strict":Limits(.0015,expiry=11,penetration=.0005,confirmation=True),
       "far_deep":Limits(.0015,expiry=11,penetration=.001)}
DEADLINE=12


def choose(bars,market,mode,second_caps=None):
    """Minute 0 closes, minute 1 is for submission. Minute 11 is for cancellation."""
    if market.delay!=1 or len(bars) not in (241,1411):
        raise ValueError("Expected evening or midnight minute window")
    if mode=="original":
        return 1,None,"original"
    limits=RULES[mode]
    if limits is None:
        return DEADLINE,None,"delayed"
    bid=bars[0][3]*(1-limits.discount)
    if not 0<bid<math.inf:
        raise ValueError("Invalid bid")
    if bars[2][0]<=bid:
        return DEADLINE,None,"gap"
    for k in range(2,limits.expiry):
        size=available(bars[k],bid,True,limits,market.participation)
        if second_caps is not None and size*bid>=10:
            if mode!="far" or len(second_caps)!=9:
                raise ValueError("Missing second-level turnover")
            size=min(size,second_caps[k-2]*market.participation/bid)
        if size*bid>=10:
            return k,(bid,size),"passive"
    return DEADLINE,None,"expired"


def execute(bars,cash,cap,rule,market,mode,second_caps=None):
    if rule.name!="extra" or (rule.switch_signal is not None and rule.switch_signal<=DEADLINE):
        raise ValueError("Unexpected primary signal before deadline")
    k,order,route=choose(bars,market,mode,second_caps)
    curve,details=fill(bars,cash,cap,replace(rule,entry_wait=k-market.delay),market,resting_buy=order)
    return curve,details,k,route


def executor(mode,records,caps=None):
    def run(groups,rule,market,*,budget,capital,record):
        (t,orders),=groups
        (o,bars),=orders
        allocation=budget(capital,o.weight,o.capacity,Costs(slip=market.slip).buy)
        volumes=None if caps is None else caps.get((o.pair,t),())
        curve,(qty,paid,price,sold,i,reason,left),k,route=execute(bars,allocation,o.capacity,rule,market,mode,volumes)
        if paid>allocation+1e-8 or qty*price>o.capacity+1e-8 or left:
            raise ValueError("Failed evening settlement")
        pnl=sold-paid
        entry,end=utc(t+k*MINUTE),utc(t+i*MINUTE)
        records.append([utc(t)[:10],o.pair,route,k,qty,price,paid,sold,pnl,reason,end])
        trade=[o.pair,entry,end,qty,price,paid,sold,reason,left,pnl]
        record(t,capital+curve)
        ret=pnl/capital
        return [market.label,rule.name,int(qty>0),int(qty>0),ret,None,None,None,0],[trade],{utc(t)[:10]:ret}
    return run


def matched(plan,bars,market,rows):
    """Use a fixed cap and the same signal dates to separate price from size effects."""
    for group in plan:
        for t,batch,policy in group:
            if policy is None:
                continue
            o,=batch
            for mode in RULES:
                _,(qty,paid,price,sold,i,reason,left),k,route=execute(
                    bars[o.pair,t],125.,o.capacity,policy,market,mode)
                if left:
                    raise ValueError("Unsettled isolated position")
                rows.append([market.label,mode,utc(t)[:10],o.pair,route,k,qty,price,paid,sold,sold-paid,reason,i])


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    summary,ledger,isolated=[],[],[]
    for label,left,right,plan,trend,bars,_ in cases():
        for market in MARKETS[:2]:
            history={}
            for mode in RULES:
                parts=history[mode]=[]
                log=[]
                result,trades=evaluate(plan,trend,bars,market,left,right=right,parts=parts,
                                       extra_executor=executor(mode,log),size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Missed primary or unsettled trade")
                if mode=="original":
                    ref=refs[label,market.label]
                    for j,key in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(ref[key]),abs_tol=1e-9):
                            raise ValueError("Reference account changed "+key)
                delta,robust=paired(history["original"],parts)
                control=paired(history["delayed"],parts) if mode not in ("original","delayed") else (None,None)
                key=[label,market.label,mode]
                counts=[sum(r[6]>0 for r in log),sum(r[6]>0 and r[2]=="passive" for r in log),
                        sum(r[8]>0 for r in log)]
                net=math.fsum(r[8] for r in log)
                summary.append([*key,*result[:7],*counts,net,delta,robust,*control])
                print(*key,result[0],result[1],*counts,round(net,2),
                      *(f"{v:+.3%}" for v in (result[4] if label in ("full","recent") else result[3],
                                                result[6],delta,robust)),flush=True)
                ledger.extend([*key,*r] for r in log)
            if label=="full":
                matched(plan,bars,market,isolated)
    save_csv(OUT/"matched.csv","market rule day pair route minute qty price paid sold pnl reason last",isolated)
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net buys passive "
             "evening_wins pnl relative ex3 vs_delay vs_delay_ex3",summary)
    save_csv(OUT/"ledger.csv","period market rule day pair route minute qty price paid sold pnl reason end",ledger)


if __name__=="__main__":
    run()
