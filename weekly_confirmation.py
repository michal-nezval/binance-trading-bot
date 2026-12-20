"""Recheck the BTC response gap immediately before buying, using closed minutes only."""
import csv
import math

from btc_lead_account import combine
from btc_lead_delay import delayed
from daily_policy import EVENING
from daily_switch import evaluate
from exit_sensitivity import resample
from market import stamp
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from regime_test import FIRST,LAST,SPLIT,START,END
from report import save_csv
from response_account import compare,take_profit
from response_check import selected,validate
from spot_archive import DAY,months
from weekly_opportunity import OUT,SCENARIOS,accept,contributions,datasets,opportunities
from weekly_replay import activity
from weekly_windows import gaps

RULES=("original","separate","price","remaining")


def recheck(signal,btc,coin,i,delay):
    """Keep beta fixed. Reprice the estimated gap for movement during the wait."""
    if delay<1 or i<1 or min(len(btc),len(coin))<i+delay:
        raise ValueError("Incomplete observation")
    j=i+delay-1
    prices=btc[i-1],btc[j],coin[i-1],coin[j]
    if not all(0<x<math.inf for x in prices):
        raise ValueError("Missing signal price")
    relative=math.log(coin[j]/coin[i-1])
    gap=float(signal["gap"])+float(signal["beta"])*math.log(btc[j]/btc[i-1])-relative
    return {"price":coin[j]<coin[i-1]*1.006,"remaining":gap>=.006},gap,math.expm1(relative)


def observed(events):
    for r in selected(events,"up"):
        t=int(r["t"])
        m=r["decision_utc"][:7]
        i=(t-stamp(m+"-01"))//MINUTE
        btc=month("BTC",m)[:,3]
        coin=month(r["asset"],m)[:,3]
        for delay in (1,3):
            include,gap,move=recheck(r,btc,coin,i,delay)
            yield (t,delay),(include,[r["decision_utc"],r["asset"],delay,move,r["gap"],gap,
                                      int(include["price"]),int(include["remaining"])])


def filter_plan(plan,flags,key,delay,fallback):
    """Cancelling a late entry cannot reinstate a missed opportunity retrospectively."""
    if key in ("original","separate"):
        return plan
    out=[]
    for group in plan:
        kept=[(t,b,p) for t,b,p in group if not p or p.name!="impulse" or flags[t,delay][0][key]]
        t=group[0][0]
        if len(kept)!=len(group) and t%DAY+delay*MINUTE<=EVENING:
            kept=fallback.get(t//DAY,kept)
        if kept:
            out.append(kept)
    return out


def run():
    signals,_=validate()
    flags=dict(observed(signals))
    save_csv(OUT/"recheck.csv","decision_utc asset delay move initial_gap remaining_gap price remaining",
             [r for f,r in flags.values()])
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="up_asset"}
    idx=resample(len(list(months(START,END))))
    rows,trades,stress=[],[],[]
    for start,right,base,trend,bars,evening in datasets():
        picks=dict(opportunities(signals,bars,start,right))["up_asset"]
        for market in SCENARIOS:
            delay=3 if market.label=="late" else 1
            plan=take_profit(combine(base,evening,picks,delay))
            fallback={g[0][0]//DAY:g for g in combine(base,evening,[],delay)}
            for label,left in ((("full",FIRST),("recent",SPLIT)) if start==FIRST else (("2021",start),)):
                for key in RULES:
                    parts=[]
                    stats,log=evaluate(filter_plan(plan,flags,key,delay,fallback),trend,bars,market,left,right=right,
                                       parts=parts,allow_extra=accept,size_rule=sizing("half_evening",set()),
                                       extra_executor=delayed(delay),independent_impulse=key=="separate")
                    if stats[9] or stats[10] or stats[7]!=sum(left<=t<right for t in base):
                        raise ValueError("Incomplete primary or residual position")
                    weeks,_=activity(log,left,right)
                    changes=contributions(parts)
                    if key=="original":
                        baseline=parts
                        if not math.isclose(stats[3],float(refs[label,market.label]["net"]),abs_tol=1e-9):
                            raise ValueError("Different execution")
                    if label=="full":
                        stress.append([market.label,key,*compare(baseline,parts,idx)])
                        kinds={d:k for d,k,v,n in parts if k!="base"}
                        trades.extend([market.label,key,kinds[r[0]] if r[1] else "base",r[0],*r[2:]] for r in log)
                    rows.append([market.label,label,key,stats[3],stats[4],stats[5],stats[6],
                                 weeks[1],weeks[2],*changes[3:6],changes[0],changes[2],
                                 max(h for _,_,h in gaps(log))])
                    print(market.label,label,key,weeks[2],changes[3],*(f"{v:+.3%}" for v in
                          (stats[3 if label=="2021" else 4],stats[6],changes[5])),flush=True)
    save_csv(OUT/"confirmation.csv","market period rule net cagr dd extra_net active_weeks win_weeks "
             "impulses impulse_wins impulse_net primary primary_net max_hours",rows)
    save_csv(OUT/"confirmed_trades.csv","market rule kind day pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"confirmation_stress.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
