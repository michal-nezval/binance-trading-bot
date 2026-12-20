"""Screen exits on account 20. Separate identical purchases from portfolio feedback."""
import csv
import math
import statistics
from dataclasses import replace

from book_stress import profile,engine
from daily_shock import quarantined
from daily_switch import evaluate
from exit_sensitivity import resample
from exits import MARKETS
from market import utc
from prior_size import sizing
from regime_test import START,END,FIRST,SPLIT,LAST
from report import save_csv
from response_account import compare
from rotation_data import panel
from rotation_run import load
from spot_archive import months
from strength_plan import generate
from weekly_policy import allowed
from weekly_session import OUT as ROOT,build,horizon,attribution

OUT=ROOT/"risk"
RULES={"original":{},"stop6":{"stop":.06},"stop4":{"stop":.04},"stop2":{"stop":.02},
       "red6":{"stale":360},"red12":{"stale":720},"red18":{"stale":1080}}


def variant(plan,key):
    changes=RULES[key]
    return [[(t,b,replace(p,**changes) if p else p) for t,b,p in group] for group in plan]


def prepare():
    data=panel()
    base,trend=generate(data)["main","both"]
    original=load({"base":(base,trend)},data,False)
    plan,bars=build(data,base,original,0,quarantined())
    return horizon(plan,True),trend,bars


def retained(executor,orders):
    def execute(groups,policy,mode,*,budget,capital,record):
        stats,log,days=executor(groups,policy,mode,budget=budget,capital=capital,record=record)
        if stats[2]:
            (r,)=log
            orders.append((groups,policy,mode,budget,capital,r))
        return stats,log,days
    return execute


def matched(orders,executor,key):
    """Re-price the exit from the original account's actual filled quantity and initial cash."""
    for groups,p,mode,budget,capital,before in orders:
        _,(after,),_=executor(groups,replace(p,**RULES[key]),mode,budget=budget,capital=capital,record=None)
        if before[0:2]!=after[0:2] or before[3:6]!=after[3:6] or after[8]:
            raise ValueError("Changed original purchase or incomplete sale")
        yield [before[0],before[1],before[5],before[2],after[2],before[7],after[7],
               before[-1],after[-1],after[-1]-before[-1]]


def contribution(rows):
    earlier=[r for r in rows if r[4]<r[3]]
    saved=math.fsum(max(0.,r[-1]) for r in rows)
    given_up=math.fsum(max(0.,-r[-1]) for r in rows)
    changed=sum(abs(r[-1])>1e-8 for r in rows)
    return [len(rows),changed,len(earlier),sum(r[-3]>0>=r[-2] for r in earlier),
            sum(r[-2]>0>=r[-3] for r in earlier),saved,given_up,saved-given_up,
            math.fsum(sorted(r[-1] for r in rows)[:-3])]


def simulate(plan,trend,bars,mode,left,executor,entries):
    parts=[]
    stats,log=evaluate(plan,trend,bars,mode,left,parts=parts,right=LAST,
                       size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                       base_executor=executor,extra_executor=retained(executor,entries) if entries is not None else executor)
    if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
        raise ValueError("Unsettled transaction")
    weeks=list(attribution(log,left,LAST))
    extra=[r for r in log if r[1] and r[5]>0]
    losses=sorted(r[-1]/r[5] for r in extra if r[-1]<0)
    if not losses:
        raise ValueError("No losses to evaluate")
    result=[stats[4],stats[5],stats[6],len(weeks),sum(w[-2]>0 for w in weeks),len(extra),
            sum(r[-1]>0 for r in extra),sum(r[6]=="stop" for r in extra),statistics.mean(losses),
            statistics.mean(losses[:math.ceil(.05*len(extra))]),min(losses)]
    return result,parts,log


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (ROOT/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["slot"]=="0" and r["hold"]=="close"}
    plan,trend,bars=prepare()
    params=profile()
    idx=resample(len(list(months(START,END))))
    rows,trades,changes=[],[],[]
    for mode in MARKETS[:2]:
        executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
        for label,left in (("full",FIRST),("recent",SPLIT)):
            entries=[]
            for key in RULES:
                prefix=[mode.label,label,key]
                result,parts,log=simulate(variant(plan,key),trend,bars,mode,left,executor,
                                          entries if key=="original" else None)
                if key=="original":
                    baseline=parts
                    reference=ref[mode.label,label]
                    for i,k in ((0,"cagr"),(1,"dd"),(2,"extra_net"),(4,"wins"),(5,"entries")):
                        if not math.isclose(result[i],float(reference[k]),abs_tol=1e-9):
                            raise ValueError("Account 20 mismatch "+k)
                pairs=list(matched(entries,executor,key))
                if len(pairs)!=int(reference["entries"]):
                    raise ValueError("Incomplete fixed entry comparison")
                risk=[""]*3
                delta=result[0]-float(reference["cagr"])
                if label=="full":
                    x,*risk=compare(baseline,parts,idx)[:4]
                    if not math.isclose(x,delta,abs_tol=1e-9):
                        raise ValueError("Different calendar")
                impact=contribution(pairs)
                rows.append([*prefix,*result,delta,*risk,*impact])
                changes.extend([*prefix,*r] for r in pairs)
                trades.extend([*prefix,*r] for r in log)
                print(*prefix,result[4],*(f"{v:+.3%}" for v in (result[0],result[2],result[9])),
                      impact[2:4],round(impact[-2],2),flush=True)
    save_csv(OUT/"summary.csv","market period rule cagr dd extra_net weeks wins entries profitable stops "
             "mean_loss tail worst delta p05 p95 ex3 matched changed earlier sacrificed rescued saved "
             "foregone difference without_three",rows)
    save_csv(OUT/"matched.csv","market period rule pair entry paid old_sale sale old_reason reason "
             "old_pnl pnl difference",changes)
    save_csv(OUT/"trades.csv","market period rule day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    run()
