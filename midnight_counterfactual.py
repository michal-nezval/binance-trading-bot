"""Re-run the primary ledger with and without scheduled supplementary purchases."""
import csv
import math
import statistics

from book_stress import profile,engine
from daily_switch import evaluate
from engine import CAPITAL
from exits import MARKETS
from market import STEP,utc
from midnight_risk import prepare
from prior_size import sizing
from regime_test import FIRST,SPLIT,LAST
from report import save_csv
from spot_archive import DAY
from weekly_policy import allowed,weekday
from weekly_session import OUT as ROOT,attribution
from weekly_windows import gaps

OUT=ROOT/"counterfactual"
RULES=("primary","account20","seven","sunday")


def permission(rule):
    if rule=="primary":
        return allowed("selective")
    if rule=="account20":
        return allowed("reserve")
    if rule=="seven":
        return allowed("rolling")
    if rule!="sunday":
        raise ValueError("Unknown rule")
    def accept(t,kind,last):
        if t%DAY!=STEP or kind!="extra" or (last is not None and last>t):
            raise ValueError("Invalid midnight decision")
        d=t//DAY
        return weekday(d)==6 and (last is None or last//DAY<d-6)
    return accept


def simulate(plan,trend,bars,mode,left,rule,params):
    book="stress" if mode.label=="thin" else "original"
    executor=engine(book,params,{},trend,[])
    stats,log=evaluate(plan,trend,bars,mode,left,right=LAST,
                       size_rule=sizing("half_evening",set()),allow_extra=permission(rule),
                       base_executor=executor,extra_executor=executor)
    if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
        raise ValueError("Unsettled order or schedule conflict")
    weeks=list(attribution(log,left,LAST))
    filled=[r for r in log if r[5]>0]
    primary=[r for r in filled if not r[1]]
    extra=[r for r in filled if r[1]]
    spacing=[r[2] for r in gaps(log)]
    end=CAPITAL+math.fsum(r[-1] for r in filled)
    if not math.isclose(end,CAPITAL*(1+stats[3]),abs_tol=1e-6) or (rule=="primary" and extra):
        raise ValueError("Invalid ledger")
    result=[end,stats[4],stats[5],len(weeks),sum(w[1]!="idle" for w in weeks),sum(w[6]>0 for w in weeks),
            sum(w[7]>=.0001 for w in weeks),sum(w[7]>=.001 for w in weeks),
            statistics.median(w[7] for w in weeks),len(primary),len(extra),
            math.fsum(r[-1] for r in primary),math.fsum(r[-1] for r in extra),
            sum(h>168 for h in spacing),max(spacing)]
    return result,weeks,log


def comparison(reference,trial):
    base,original,_=reference
    result,weeks,_=trial
    if [r[0] for r in original]!=[r[0] for r in weeks]:
        raise ValueError("Unaligned weeks")
    gained=sum(a[6]<=0<b[6] for a,b in zip(original,weeks))
    lost=sum(a[6]>0>=b[6] for a,b in zip(original,weeks))
    if result[5]-base[5]!=gained-lost:
        raise ValueError("Week attribution mismatch")
    direct=result[12]
    indirect=result[11]-base[11]
    if not math.isclose(result[0]-base[0],direct+indirect,abs_tol=1e-7):
        raise ValueError("Accounting mismatch")
    return [result[0]-base[0],indirect,gained,lost]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (ROOT/"summary.csv").open(encoding="utf-8") as f:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(f) if r["slot"]=="0" and r["hold"]=="close"}
    plan,trend,bars=prepare()
    params=profile()
    summary,weekly,ledgers=[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            baseline=None
            for rule in RULES:
                case=simulate(plan,trend,bars,mode,left,rule,params)
                stats,weeks,ledger=case
                if rule=="primary":
                    baseline=case
                if rule=="account20":
                    record=ref[mode.label,label]
                    for i,k in ((1,"cagr"),(2,"dd"),(3,"weeks"),(4,"active"),(5,"wins"),(10,"entries")):
                        if not math.isclose(stats[i],float(record[k]),abs_tol=1e-9):
                            raise ValueError("Account 20 changed")
                key=[mode.label,label,rule]
                summary.append([*key,*stats,*comparison(baseline,case)])
                weekly.extend([*key,*r] for r in weeks)
                ledgers.extend([*key,*r] for r in ledger)
                print(*key,round(stats[0],2),stats[3:8],round(stats[12],2),flush=True)
    save_csv(OUT/"summary.csv","market period rule final_usdt cagr dd weeks active wins positive_1bp positive_10bp "
             "median_week main_trades extra_trades main_pnl extra_pnl over_168 max_hours delta_usdt main_change gained lost",summary)
    save_csv(OUT/"weeks.csv","market period rule monday kind main extra main_pnl extra_pnl pnl net",weekly)
    save_csv(OUT/"trades.csv","market period rule day extra pair entry sale paid reason unsold pnl",ledgers)


if __name__=="__main__":
    run()
