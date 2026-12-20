"""Matched tests of leaving half of an evening winner open, with account 16 budgets."""
import csv
import math
from dataclasses import replace

from btc_lead_delay import calendar
from daily_policy import TAKE
from daily_target import metrics
from daily_switch import evaluate
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,fill
from market import utc
from premium_combined import paired
from prior_drop import cases,OUT as REF
from prior_size import sizing
from regime_test import START,END
from report import save_csv
from spot_archive import months

OUT=REF.parents[2]/"evening-exit"
RULES=("original","time","hold","giveback","buyers","absorption")


def exit_policy(policy,rule):
    if rule not in RULES or policy.name!="extra" or policy.target!=TAKE:
        raise ValueError("Unexpected evening strategy")
    return replace(policy,target=0. if rule=="time" else TAKE,
                   scale_out="" if rule in ("original","time") else rule)


def change(plan,rule):
    return [[(t,orders,exit_policy(policy,rule) if policy else None)
             for t,orders,policy in group] for group in plan]


def matched(plan,bars,market,rule,ref):
    """Spend the same 125 USDT maximum every evening, independent of other trades."""
    for group in plan:
        for t,orders,policy in group:
            if not policy:
                continue
            o,=orders
            log=[]
            _,(qty,paid,_,proceeds,i,reason,left)=fill(bars[o.pair,t],125.,o.capacity,
                                                       policy,market,partial_log=log)
            if left or math.fsum(x[1] for x in log)>qty*.5+1e-10:
                raise ValueError("Unexpected exit quantity")
            if rule=="original":
                ref[t]=qty,paid,proceeds
            if (qty,paid)!=ref[t][:2]:
                raise ValueError("Matched entry changed")
            yield [market.label,rule,utc(t)[:10],o.pair,paid,proceeds-paid,
                   int(bool(log)),log[0][0] if log else None,i,reason,proceeds-ref[t][2]]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    idx=resample(len(list(months(START,END))))
    rows,trades,changes,details,isolated=[],[],[],[],[]
    for label,left,right,plan,trend,bars,_ in cases():
        for market in MARKETS[:2]:
            fixed={}
            for rule in RULES:
                variant=change(plan,rule)
                parts=[]
                result,log=evaluate(variant,trend,bars,market,left,right=right,parts=parts,
                                    size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Missed primary or unfinished sale")
                if rule=="original":
                    baseline=parts
                    for j,key in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(refs[label,market.label][key]),abs_tol=1e-9):
                            raise ValueError("Account 16 mismatch "+key)
                delta,robust=paired(baseline,parts)
                evening={d:v for d,k,v,n in parts if k=="extra" and n}
                wins,losses,net,gain,loss,worst=metrics(evening)
                if not math.isclose(net,result[6],abs_tol=1e-10):
                    raise ValueError("Evening attribution mismatch")
                keys=[label,market.label,rule]
                rows.append([*keys,*result[:7],wins,losses,gain,loss,worst,delta,robust])
                print(*keys,result[1],*(f"{x:+.3%}" for x in
                      (result[4 if label in ("full","recent") else 3],net,delta,robust)),flush=True)
                if label!="full":
                    continue
                trades.extend([market.label,rule,*r] for r in log)
                a,b=calendar(baseline),calendar(parts)
                changes.append([market.label,rule,*sensitivity(a,b,idx)])
                pairs=list(matched(variant,bars,market,rule,fixed))
                details.extend(pairs)
                selected=[r for r in pairs if r[6]]
                changes_usdt=sorted(r[-1] for r in pairs)
                isolated.append([market.label,rule,len(selected),sum(r[-1]>1e-8 for r in pairs),
                                 sum(r[-1]<-1e-8 for r in pairs),math.fsum(r[5] for r in pairs),
                                 math.fsum(changes_usdt),math.fsum(changes_usdt[:-3])])
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net "
             "evening_wins evening_losses mean_win mean_loss worst relative ex3",rows)
    save_csv(OUT/"trades.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"sensitivity.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)
    save_csv(OUT/"matched.csv","market rule day pair paid pnl partial first_minute last_minute reason delta",details)
    save_csv(OUT/"isolated.csv","market rule partial better worse net_usdt delta_usdt ex3_usdt",isolated)


if __name__=="__main__":
    run()
