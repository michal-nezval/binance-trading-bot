"""Reprice only the second entry after a retest. Check account-level feedback as well."""
import csv
import math
from dataclasses import replace

from book_stress import engine,profile
from daily_switch import evaluate
from engine import CAPITAL,Costs
from exits import MARKETS
from midnight_profit import cases
from midnight_wave import BASE,OUT as WAVE,follow
from prior_size import sizing
from report import save_csv
from weekly_policy import allowed
from weekly_session import attribution

OUT=WAVE/"risk"
RULES=("cash","repeat","stop","target","both","budget")
STOP=.009
TARGET=.027


def configure(rule):
    if rule not in RULES:
        raise ValueError("Unknown risk policy")
    def adjust(weight,policy,cash,profit):
        if profit<=0 or cash<=0 or policy.stop!=.08 or policy.target!=.006:
            raise ValueError("Expected a profitable settled midnight trade")
        if rule in ("stop","both","budget"):
            policy=replace(policy,stop=STOP)
        if rule in ("target","both","budget"):
            policy=replace(policy,target=TARGET)
        if rule=="budget":
            # Use a fixed stress estimate in both scenarios. Delayed liquidation can cost more.
            costs=Costs(slip=.002)
            loss=1-(1-STOP)*costs.sell/costs.buy
            weight=min(weight,profit/loss/cash)
        return weight,policy
    return adjust


def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def run(separate=False):
    dest=OUT/"separate" if separate else OUT
    params=profile()
    cash_refs={(r["period"],r["market"]):r for r in rows(BASE/"defer.csv") if r["rule"]=="account20"}
    repeat_refs={(r["period"],r["market"]):r for r in rows(WAVE/"summary.csv") if r["rule"]=="retest"}
    summary,orders,weeks,ledger=[],[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label in ("full","recent") else "original"
            for rule in RULES:
                observations=[]
                execute=engine(book,params,{},trend,[])
                extra=follow(execute,"original" if rule=="cash" else "retest",data,observations,
                             names=names,origin=origin,adjust=configure(rule))
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,separate=separate,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=execute,extra_executor=extra)
                if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
                    raise ValueError("Failed to vacate before primary or midnight")
                weekly=list(attribution(log,left,right))
                wins=sum(w[6]>0 for w in weekly)
                net=CAPITAL*stats[3]
                main={(r[2],r[3]):r[-1] for r in log if not r[1]}
                if rule=="cash":
                    ref=cash_refs[label,mode.label]
                    if not separate and (abs(net-float(ref["pnl"]))>1e-7 or wins!=int(ref["wins"]) or
                                         not math.isclose(stats[5],float(ref["dd"]))):
                        raise ValueError("Baseline changed")
                    base,base_main=net,main
                if not separate and rule=="repeat" and (label,mode.label) in repeat_refs:
                    ref=repeat_refs[label,mode.label]
                    if (abs(CAPITAL+net-float(ref["final_usdt"]))>1e-7 or wins!=int(ref["wins"]) or
                            len(observations)!=int(ref["second_trades"])):
                        raise ValueError("Previous retest changed")
                if main.keys()!=base_main.keys():
                    raise ValueError("Changed primary purchase schedule")
                main_diff=math.fsum(main.values())-math.fsum(base_main.values())
                gains=[o[-1] for o in observations if o[-1]>0]
                losses=[o[-1] for o in observations if o[-1]<0]
                direct=math.fsum(gains)+math.fsum(losses)
                key=[label,mode.label,rule]
                summary.append([*key,net+CAPITAL,net-base,stats[5],len(weekly),wins,sum(w[7]>=.001 for w in weekly),
                                len(observations),len(gains),sum(o[-2]=="stop" for o in observations),
                                math.fsum(gains),math.fsum(losses),direct,main_diff,net-base-main_diff-direct,
                                sum(o[-1]+o[4]<0 for o in observations),math.fsum(o[10] for o in observations)])
                orders.extend([*key,*o] for o in observations)
                weeks.extend([*key,*w] for w in weekly)
                ledger.extend([*key,*r] for r in log)
                print(*key,len(observations),round(direct,2),round(net-base,2),wins,flush=True)
    dest.mkdir(exist_ok=True,parents=True)
    save_csv(dest/"summary.csv","period market rule final_usdt delta dd weeks wins positive_10bp second_trades "
             "second_wins stops gains losses direct main_change other_change negative_pairs spent",summary)
    save_csv(dest/"orders.csv","period market rule pair first_entry first_sale reference first_net decision "
             "last_close entry sale price paid reason net",orders)
    save_csv(dest/"weeks.csv","period market rule monday kind main extra main_pnl extra_pnl pnl net",weeks)
    save_csv(dest/"ledger.csv","period market rule day extra pair entry sale paid reason unsold pnl",ledger)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--separate",action="store_true")
    run(parser.parse_args().separate)
