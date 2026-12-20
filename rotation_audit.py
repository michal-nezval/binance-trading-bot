"""Reconcile scheduled monthly selections and actual trading P&L across modes."""
import math
from collections import Counter

from blind_audit import reconcile,read,totals
from market import utc
from regime_test import LAST
from report import save_csv
from rotation import OUT,POOL,metrics,pick,ranked,panel


def audit():
    v=metrics(panel()[:,:,-30*96:],POOL)
    chosen=pick(v,"trades")
    save_csv(OUT/"next.csv","month rank asset selected median_trades",
             ([utc(LAST)[:7],i,a,int(a in chosen),v[a]["trades"]]
              for i,a in enumerate(ranked(v,"trades"),1)))
    trades=read(OUT/"trades.csv")
    selections=read(OUT/"selection.csv")
    groups={}
    for r in selections:
        groups.setdefault((r["rule"],r["month"]),set()).add(r["asset"])
    if any(len(s)!=8 for s in groups.values()):
        raise ValueError("Invalid asset count")
    rows=[]
    for r in read(OUT/"summary.csv"):
        if r["market"]!="normal" or r["period"]!="full":
            continue
        key=r["rule"]
        ledger=[x for x in trades if x["rule"]==key and x["market"]=="normal"]
        for trade in ledger:
            source=key
            if key in ("fixed_trend","fixed_reversal"):
                fixed=(key=="fixed_trend")==bool(int(trade["trend"]))
                source="main" if fixed else "trades"
            if trade["pair"][:-4] not in groups[source,trade["planned_utc"][:7]]:
                raise ValueError("Trade outside the selected universe")
        log=reconcile(ledger,float(r["net"]))
        for label,subset in [("all",log),("trend",[x for x in log if x[1]=="1"]),
                             ("reversal",[x for x in log if x[1]=="0"])]:
            rows.append([key,label,*totals(subset)])
        if not math.isclose(rows[-3][9],rows[-2][9]+rows[-1][9],abs_tol=1e-8):
            raise ValueError("P&L mismatch")
    save_csv(OUT/"attribution.csv","rule subset signals filled stops nominal_budget spent fraction "
             "median_basis pnl modeled_cost gross_same_qty pnl_per_spent",rows)
    switches=Counter(r["rule"] for r in selections if r["added"]=="1")
    save_csv(OUT/"changes.csv","rule replacements",([k,n-8] for k,n in switches.items()))
    print("Validated",len(groups),"monthly selections and",len(rows)//3,"accounts")


if __name__=="__main__":
    audit()
