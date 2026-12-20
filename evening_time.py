"""Separate the cost of selling after a target from the cost of waiting for a rebound."""
import csv
import math
from dataclasses import replace

from btc_lead_delay import calendar
from daily_switch import evaluate
from engine import Costs
from evening_bid import OUT as BIDS
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,fill
from market import utc
from premium_combined import paired
from prior_drop import cases
from prior_size import sizing
from regime_test import START,END
from report import save_csv
from spot_archive import months

OUT=BIDS.parent/"evening-time"
RULES={"original":{},"one":{"profit_slices":1},"two":{"profit_slices":2},
       "hour":{"close_age":60},"two_hours":{"close_age":120},
       "red_hour":{"stale":60},"red_two":{"stale":120}}


def variant(plan,key):
    return [[(t,batch,replace(p,**RULES[key]) if p else None) for t,batch,p in group] for group in plan]


def target_bar(bars,price,policy,delay):
    """First sale minute after a completed target close, before any competing exit."""
    for i in range(delay+1,211):
        if bars[i-1][2]<=price*(1-policy.stop):
            return None
        if bars[i-1][3]>=price*(1+policy.target):
            return i
        if policy.switch_signal is not None and i>=policy.switch_signal+delay:
            return None
    return None


def isolate(plan,bars,market):
    c=Costs(slip=market.slip)
    for group in plan:
        for t,batch,policy in group:
            if not policy:
                continue
            o,=batch
            b=bars[o.pair,t]
            for key,parameters in RULES.items():
                rule=replace(policy,**parameters)
                _,(qty,paid,price,sold,i,reason,left)=fill(b,125.,o.capacity,rule,market)
                if left:
                    raise ValueError("Unsettled evening position")
                if key=="original":
                    purchased=qty,paid,price
                    reference=sold
                    original=reason
                    first=target_bar(b,price,policy,market.delay) if qty else None
                    if reason=="target" and first is None:
                        raise ValueError("Missing exit signal")
                if (qty,paid,price)!=purchased:
                    raise ValueError("Altered entry")
                # Not an executable quote. Value the entire amount at the observed
                # signal close after the same exit costs solely for attribution.
                mark=qty*b[first-1][3]*c.sell if first is not None else None
                yield [market.label,key,utc(t)[:10],o.pair,paid,original,reason,first,i,
                       sold-paid,sold-reference,mark-paid if mark is not None else None,
                       sold-mark if mark is not None and key in ("original","one","two") else None]


def compare(matches,market,key):
    rows=[r for r in matches if r[:2]==[market.label,key] and r[4]>0]
    diff=sorted(r[10] for r in rows)
    targets=[r for r in rows if r[5]=="target"]
    timed=[r for r in rows if r[5]=="time"]
    return [market.label,key,len(rows),sum(r[9]>0 for r in rows),math.fsum(r[9] for r in rows),
            math.fsum(diff),math.fsum(diff[:-3]),len(targets),sum(r[9]>0 for r in targets),
            math.fsum(r[9] for r in targets),math.fsum(r[11] for r in targets),
            len(timed),sum(r[9]>0 for r in timed),math.fsum(r[9] for r in timed),
            sum(v>1e-8 for v in diff),sum(v< -1e-8 for v in diff)]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (BIDS/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    with (BIDS/"checked-matched.csv").open(encoding="utf-8") as file:
        fixed={(r["market"],r["day"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    idx=resample(len(list(months(START,END))))
    rows,log,matched,comparison,stress=[],[],[],[],[]
    for label,left,right,plan,trend,bars,_ in cases():
        for market in MARKETS[:2]:
            if label=="full":
                sample=list(isolate(plan,bars,market))
                for r in sample:
                    if r[1]=="original":
                        ref=fixed[r[0],r[2]]
                        if r[3]!=ref["pair"] or r[6]!=ref["reason"] or not math.isclose(r[9],float(ref["pnl"]),abs_tol=1e-8):
                            raise ValueError("Matched reference differs")
                matched.extend(sample)
                for key in RULES:
                    small=compare(sample,market,key)
                    comparison.append(small)
                    print(*[round(x,2) if isinstance(x,float) else x for x in small],flush=True)
            for key in RULES:
                parts=[]
                result,ledger=evaluate(variant(plan,key),trend,bars,market,left,right=right,
                                       parts=parts,size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Unfinished position or blocked primary")
                if key=="original":
                    base=parts
                    ref=refs[label,market.label]
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-9):
                            raise ValueError("Account 16 mismatch "+k)
                extra=[v for _,kind,v,n in parts if kind=="extra" and n]
                change,ex3=paired(base,parts)
                rows.append([label,market.label,key,*result[:7],len(extra),sum(v>0 for v in extra),change,ex3])
                print(label,market.label,key,result[1],*(f"{v:+.3%}" for v in
                      (result[4 if label in ("full","recent") else 3],result[6],change,ex3)),flush=True)
                if label=="full":
                    log.extend([market.label,key,*r] for r in ledger)
                    stress.append([market.label,key,*sensitivity(calendar(base),calendar(parts),idx)])
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net buys evening_wins "
             "relative ex3",rows)
    save_csv(OUT/"ledger.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",log)
    save_csv(OUT/"matched.csv","market rule day pair paid original reason signal_minute last_minute net delta "
             "signal_net after_signal",matched)
    save_csv(OUT/"isolated.csv","market rule buys wins net delta delta_ex3 targets target_wins target_net signal_net "
             "timeouts time_wins time_net better worse",comparison)
    save_csv(OUT/"sensitivity.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
