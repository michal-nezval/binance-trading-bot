"""Second wave after a profitable settled midnight target. Historical paper simulation only."""
import csv
import math
from dataclasses import replace

from book_stress import engine,profile
from daily_switch import evaluate
from exits import MARKETS,MINUTE,timestamp
from liquidity import turnover_reserve,VOLUME_SHARE
from market import STEP,utc
from midnight_counterfactual import OUT as BASE
from midnight_risk import prepare
from prior_size import sizing
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY
from weekly_policy import allowed
from weekly_session import attribution

OUT=BASE/"wave"
RULES=("original","clock","retest","reclaim")


def signal(bars,sold,price,rule,switch):
    """Offsets in minutes since 00:15 UTC. Wait 15 full minutes after the last sale minute."""
    if rule not in RULES[1:] or sold<0 or price<=0:
        raise ValueError("Invalid second wave trigger")
    touched=False
    for d in range(15,22*60+16,15):
        if switch is not None and d>=switch:
            break
        if d<sold+16:
            continue
        close=bars[d-1][3]
        if rule=="clock" or (rule=="retest" and close<=price) or (rule=="reclaim" and touched and close>price):
            return d
        touched|=close<=price
    return None


def capacity(data,pair,t,names=POOL,origin=ORIGIN):
    i=(t-origin)//STEP
    if i<97 or (t-origin)%STEP:
        raise ValueError("Missing or misaligned prior turnover")
    volumes=data[4,names.index(pair[:-4]),i-97:i]
    return min(turnover_reserve(volumes),VOLUME_SHARE*volumes[-1]/15)


def follow(execute,rule,data,observations,*,names=POOL,origin=ORIGIN,adjust=None):
    def replay(groups,policy,mode,*,budget,capital,record):
        ((t,((order,bars),)),)=groups
        if t%DAY!=STEP or policy.name!="extra" or policy.hold!=1440:
            raise ValueError("Expected one midnight purchase")
        curves=[]
        stats,log,days=execute(groups,policy,mode,budget=budget,capital=capital,
                               record=lambda _,values:curves.append(values))
        curve,=curves
        first,=log
        if rule!="original" and first[7]=="target" and first[8]==0 and first[9]>0:
            sold=(timestamp(first[2])-t)//MINUTE
            d=signal(bars,sold,first[4],rule,policy.switch_signal)
            if d is not None:
                start=t+d*MINUTE
                cap=capacity(data,order.pair,start,names,origin)
                switch=None if policy.switch_signal is None else policy.switch_signal-d
                if switch is not None and switch<15:
                    raise ValueError("Primary already announced")
                if cap>=10:
                    after=capital+first[9]
                    if not math.isclose(after,curve[d-1],abs_tol=1e-8):
                        raise ValueError("Did not settle before re-entry")
                    second=replace(order,time=start,capacity=cap,open=float(bars[d][0]))
                    extra=replace(policy,switch_signal=switch)
                    if adjust:
                        weight,extra=adjust(second.weight,extra,after,first[9])
                        if not 0<weight<=second.weight:
                            raise ValueError("Second purchase cannot increase exposure")
                        second=replace(second,weight=weight)
                    s,rows,_=execute([(start,[(second,bars[d:])])],extra,mode,budget=budget,capital=after,
                                     record=lambda _,values:curves.append(values))
                    r,=rows
                    if r[5]>0:
                        if r[8] or r[5]>after*.0125+1e-7 or first[2]>=r[1]:
                            raise ValueError("Invalid second wave execution")
                        curve[d:]=curves[1]
                        log.extend(rows)
                        stats[2]+=s[2]
                        stats[8]+=s[8]
                        observations.append([order.pair,first[1],first[2],first[4],first[-1],utc(start),
                                             float(bars[d-1][3]),r[1],r[2],r[4],r[5],r[7],r[-1]])
        stats[4]=days[utc(t)[:10]]=float(curve[-1]/capital-1)
        record(t,curve)
        return stats,log,days
    return replay


def run():
    plan,trend,bars=prepare()
    data=panel()
    params=profile()
    with (BASE/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="account20"}
    summary,orders,weeks,ledger=[],[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            ref=refs[mode.label,label]
            for rule in RULES:
                key=[mode.label,label,rule]
                execute=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
                observed=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=LAST,size_rule=sizing("half_evening",set()),
                                   allow_extra=allowed("reserve"),base_executor=execute,
                                   extra_executor=follow(execute,rule,data,observed))
                if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
                    raise ValueError("Failed to vacate before next trade")
                final=10000*(1+stats[3])
                weekly=list(attribution(log,left,LAST))
                wins=sum(w[6]>0 for w in weekly)
                if rule=="original":
                    if (not math.isclose(final,float(ref["final_usdt"]),abs_tol=1e-7)
                            or wins!=int(ref["wins"]) or not math.isclose(stats[5],float(ref["dd"]))):
                        raise ValueError("Account 20 mismatch")
                    baseline=weekly
                pnl=[r[-1] for r in observed]
                gained=sum(a[6]<=0<b[6] for a,b in zip(baseline,weekly,strict=True))
                lost=sum(a[6]>0>=b[6] for a,b in zip(baseline,weekly,strict=True))
                delta=final-float(ref["final_usdt"])
                summary.append([*key,final,delta,stats[4],stats[5],len(weekly),wins,gained,lost,
                                sum(w[7]>=.001 for w in weekly),len(pnl),sum(p>0 for p in pnl),
                                sum(pnl),delta-sum(pnl),sum(sorted([*pnl,0.,0.,0.])[:-3])])
                orders.extend([*key,*obs] for obs in observed)
                weeks.extend([*key,*w] for w in weekly)
                ledger.extend([*key,*r] for r in log)
                print(*key,len(pnl),round(sum(pnl),2),round(delta,2),wins,flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","market period rule final_usdt delta cagr dd weeks wins gained lost positive_10bp "
             "second_trades second_wins direct indirect direct_ex3",summary)
    save_csv(OUT/"orders.csv","market period rule pair first_entry first_sale reference first_net decision "
             "last_close entry sale price paid reason net",orders)
    save_csv(OUT/"weeks.csv","market period rule monday kind main extra main_pnl extra_pnl pnl net",weeks)
    save_csv(OUT/"ledger.csv","market period rule day extra pair entry sale paid reason unsold pnl",ledger)


if __name__=="__main__":
    run()
