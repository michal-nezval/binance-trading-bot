"""One-day deferral of an optional buy if its completed waiting quarter is down."""
import csv
import math
from book_stress import profile,engine
from daily_switch import evaluate
from engine import CAPITAL
from exits import MARKETS
from market import STEP
from midnight_confirmation import observations,OUT as REFERENCE
from midnight_counterfactual import OUT
from midnight_profit import cases
from prior_size import sizing
from report import save_csv
from spot_archive import DAY
from weekly_policy import allowed
from weekly_session import attribution
from weekly_windows import gaps


def allow(flags):
    def gate(t,kind,last):
        if t%DAY!=STEP or kind!="extra" or (last is not None and last>=t):
            raise ValueError("Invalid fallback")
        if last is None:
            return True
        age=t//DAY-last//DAY
        if age!=6:
            return age>=7
        change=flags[t][0][1]
        if not math.isfinite(change):
            raise ValueError("Unknown 15-minute change")
        return change>=0
    return gate


def run():
    params=profile()
    with (REFERENCE/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    summary,orders=[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        flags=dict(observations(plan,data,names,origin))
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label in ("full","recent") else "original"
            for name,permission in (("account20",allowed("reserve")),("defer",allow(flags))):
                executor=engine(book,params,{},trend,[])
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=permission,
                                   base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
                    raise ValueError("Unsettled order")
                weeks=list(attribution(log,left,right))
                extra=[r for r in log if r[1] and r[5]>0]
                main=[(r[0],r[2],r[3]) for r in log if not r[1]]
                net=stats[3]*CAPITAL
                wins=sum(w[6]>0 for w in weeks)
                pnl=math.fsum(r[-1] for r in extra)
                if name=="account20":
                    ref=refs[label,mode.label]
                    for actual,k in ((stats[3],"net"),(stats[5],"dd"),(wins,"wins"),
                                     (len(extra),"entries"),(pnl,"pnl")):
                        if not math.isclose(actual,float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Original account changed")
                    base,original=net,main
                if main!=original:
                    raise ValueError("Changed main signal")
                spacing=[r[2] for r in gaps(log)]
                prefix=[label,mode.label,name]
                summary.append([*prefix,net,net-base,stats[5],len(weeks),sum(w[1]!="idle" for w in weeks),wins,
                                sum(w[7]>=.001 for w in weeks),len(extra),pnl,sum(h>168 for h in spacing),
                                max(spacing,default=0)])
                orders.extend([*prefix,*r] for r in log)
                print(*prefix,round(net-base,2),wins,len(extra),round(pnl,2),summary[-1][-2:],flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"defer.csv","period market rule pnl delta_usdt dd weeks active wins positive_10bp "
             "extra_trades extra_pnl over_168 max_hours",summary)
    save_csv(OUT/"defer_trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",orders)


if __name__=="__main__":
    run()
