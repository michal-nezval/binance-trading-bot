"""Verify filled-date spacing and attribute changes to early, scheduled and main buys."""
from collections import defaultdict
from datetime import date
import math

from engine import CAPITAL
from report import save_csv
from weekly_flow import OUT,RULES
from weekly_trend_audit import read


def verify(ref,ledger):
    last=None
    amounts=defaultdict(list)
    for r in ledger:
        day=date.fromisoformat(r["day"])
        if last and day<last:
            raise ValueError("Unsorted trades")
        kind=r["timing"]
        if int(r["extra"]):
            elapsed=(day-last).days if last else 6
            drop,buyers=int(r["drop"]),int(r["buyers"])
            allowed={"original":False,"four":True,"drop":drop,"buyers":buyers,"both":drop and buyers}
            if elapsed<4 or (elapsed<6 and not allowed[ref["rule"]]) or kind!=("early" if elapsed<6 else "scheduled"):
                raise ValueError("Invalid early purchase")
        elif kind!="main":
            raise ValueError("Unexpected primary")
        if float(r["unsold"]) or (float(r["paid"]) and r["sale"][:10]!=r["day"]):
            raise ValueError("Incomplete sale")
        if float(r["paid"]):
            last=day
            amounts[kind].append(float(r["pnl"]))
        elif float(r["pnl"]):
            raise ValueError("Profit without a purchase")
    early=amounts["early"]
    totals=[math.fsum(amounts[k]) for k in ("early","scheduled","main")]
    if (len(early)!=int(ref["early"]) or sum(x>0 for x in early)!=int(ref["early_wins"])
            or abs(totals[0]-float(ref["early_pnl"]))>1e-8
            or abs(sum(totals[:2])-float(ref["pnl"]))>1e-8
            or abs(math.fsum(totals)-float(ref["net"])*CAPITAL)>1e-7):
        raise ValueError("Ledger mismatch")
    return [*totals,math.fsum(x for x in early if x>0),math.fsum(x for x in early if x<0)]


def run():
    def key(r):
        return r["period"],r["market"],r["rule"]
    refs={key(r):r for r in read("summary",OUT)}
    ledgers=defaultdict(list)
    for r in read("trades",OUT):
        ledgers[key(r)].append(r)
    if refs.keys()!=ledgers.keys() or len(refs)!=len(RULES)*8:
        raise ValueError("Incomplete scenario set")
    results={k:verify(ref,ledgers[k]) for k,ref in refs.items()}
    rows=[]
    for (period,market,rule),values in results.items():
        base=results[period,market,"original"]
        changes=[a-b for a,b in zip(values[:3],base[:3])]
        rows.append([period,market,rule,*values[3:],*changes,math.fsum(changes)])
    save_csv(OUT/"effects.csv","period market rule early_gains early_losses early_delta scheduled_delta main_delta total_delta",rows)
    print("Verified",len(results),"scenarios and",sum(map(len,ledgers.values())),"ledger rows")


if __name__=="__main__":
    run()
