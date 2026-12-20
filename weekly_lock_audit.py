"""Reconstruct every weekly filter decision from prior-day settlements alone."""
import math
from collections import defaultdict
from datetime import date,timedelta

from engine import CAPITAL
from exit_sensitivity import resample,sensitivity
from regime_test import START,END
from report import save_csv
from spot_archive import months
from weekly_lock import OUT,RULES,allow
from weekly_trend_audit import read


def key(r):
    return r["period"],r["market"],r["rule"]


def check(ref,trades,decisions):
    rule=ref["rule"]
    ledger=defaultdict(list)
    for r in trades:
        if float(r["unsold"]) or (float(r["paid"]) and r["sale"][:10]!=r["day"]):
            raise ValueError("Unsettled order")
        ledger[r["day"]].append(r)
    selected={r["slot"][:10]:r for r in decisions}
    if len(selected)!=len(decisions):
        raise ValueError("Duplicate decision")
    cash=CAPITAL
    monday=None
    returns={}
    skipped=0
    for d in sorted(set(ledger)|set(selected)):
        day=date.fromisoformat(d)
        this_week=day-timedelta(days=day.weekday())
        if monday!=this_week:
            opening=cash
            monday=this_week
        optional=[r for r in ledger[d] if r["kind"]!="base"]
        row=selected.get(d)
        if row:
            if (row["slot"]!=d+" 00:15" or abs(float(row["opening"])-opening)>1e-7
                    or abs(float(row["cash"])-cash)>1e-7 or abs(float(row["change"])-(cash/opening-1))>1e-10):
                raise ValueError("Decision uses incorrect cash")
            allowed=allow(rule,row["kind"],opening,cash)
            if int(row["allowed"])!=allowed or len(optional)!=int(allowed):
                raise ValueError("Mismatch between supplement and gate")
            if optional and optional[0]["kind"]!=row["kind"]:
                raise ValueError("Changed order type")
            skipped+=int(not allowed)
        elif optional:
            raise ValueError("Missing filter decision")
        pnl=math.fsum(float(r["pnl"]) for r in ledger[d])
        returns[d]=pnl/cash
        cash+=pnl
    if skipped!=int(ref["skipped"]) or not math.isclose(cash/CAPITAL-1,float(ref["net"]),abs_tol=1e-9):
        raise ValueError("Capital or skipped order count mismatch")
    return returns


def attribution(before,after):
    def amounts(trades):
        pnl=defaultdict(float)
        for r in trades:
            if float(r["paid"]):
                pnl[r["kind"],r["day"],r["pair"]]+=float(r["pnl"])
        return pnl
    a,b=amounts(before),amounts(after)
    if {k for k in a if k[0]=="base"}!={k for k in b if k[0]=="base"}:
        raise ValueError("Changed original primary purchases")
    result=[]
    for kind in ("base","extra","impulse"):
        removed=[a[k] for k in a.keys()-b.keys() if k[0]==kind]
        added=[b[k] for k in b.keys()-a.keys() if k[0]==kind]
        shared=[b[k]-a[k] for k in a.keys()&b.keys() if k[0]==kind]
        result.append([kind,len(removed),len(added),len(shared),-math.fsum(removed),
                       math.fsum(added),math.fsum(shared),math.fsum(added+shared)-math.fsum(removed)])
    return result


def run():
    refs={key(r):r for r in read("summary",OUT)}
    by_kind=[]
    for name in ("trades","decisions"):
        groups=defaultdict(list)
        for r in read(name,OUT):
            groups[key(r)].append(r)
        if refs.keys()!=groups.keys() or len(groups)!=6*len(RULES):
            raise ValueError("Incomplete simulation set")
        by_kind.append(groups)
    values={k:check(ref,by_kind[0][k],by_kind[1][k]) for k,ref in refs.items()}
    idx=resample(len(list(months(START,END))))
    rows,details=[],[]
    for (period,market,rule),outcomes in values.items():
        for other in ("original","own_cooldown"):
            result=attribution(by_kind[0][period,market,other],by_kind[0][period,market,rule])
            delta=float(refs[period,market,rule]["vs20" if other=="original" else "vs21"])
            if not math.isclose(math.fsum(r[-1] for r in result),delta,abs_tol=1e-7):
                raise ValueError("Account comparison does not match ledger")
            details.extend([period,market,rule,other,*r] for r in result)
            if period!="full":
                continue
            baseline=values[period,market,other]
            days=sorted(baseline.keys()|outcomes.keys())
            effect=sensitivity(*({d:s.get(d,0.) for d in days} for s in (baseline,outcomes)),idx)
            rows.append([market,rule,other,*effect[:4],effect[-1]])
    save_csv(OUT/"audit.csv","market rule reference delta low high without_best_three removed",rows)
    save_csv(OUT/"effects.csv","period market rule reference kind removed added shared effect_removed "
             "effect_added effect_shared net_delta",details)
    print("Verified",len(values),"runs and",sum(map(len,by_kind[1].values())),"decisions")


if __name__=="__main__":
    run()
