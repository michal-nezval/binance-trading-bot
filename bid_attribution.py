"""Reconcile paired trades at equal spend; this attribution is not a trading strategy."""
import csv
import math
from pathlib import Path

from report import save_csv

OUT=Path("reports/daily/evening-bid")


def split(original,new):
    if original["pair"]!=new["pair"] or original["day"]!=new["day"]:
        raise ValueError("Mismatched evening choice")
    delta=float(new["pnl"])-float(original["pnl"])
    def amounts(r):
        debit,qty,credit,pnl=map(float,(r["paid"],r["qty"],r["sold"],r["pnl"]))
        if (min(debit,qty,credit)<0 or bool(qty)!=bool(debit) or
                not math.isclose(credit-debit,pnl,abs_tol=1e-8)):
            raise ValueError("Invalid cash flow")
        return debit,qty,credit
    a,q,x=amounts(original)
    b,r,y=amounts(new)
    budget=min(a,b)
    if not budget:
        return 0.,0.,0.,delta,delta
    # Decompose the credit change for equal spend. Keep the original sale value per unit
    # for the entry effect. The time of that sale may precede the hypothetical later buy.
    entry=budget*(r/b-q/a)*(x/q)
    sale=budget*(r/b)*(y/r-x/q)
    size=(b-budget)*(y/b-1)-(a-budget)*(x/a-1)
    if not math.isclose(entry+sale+size,delta,abs_tol=1e-8):
        raise ValueError("Paired decomposition failed")
    return budget,entry,sale,size,delta


def analyse(folder=OUT):
    groups={}
    with (folder/"checked-matched.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            days=groups.setdefault((r["market"],r["rule"]),{})
            if r["day"] in days:
                raise ValueError("Duplicate comparison date")
            days[r["day"]]=r
    for market in ("normal","thin"):
        for key in ("touch","below"):
            for ref in ("original","delayed"):
                old,new=groups[market,ref],groups[market,key]
                if not old or old.keys()!=new.keys():
                    raise ValueError("Different calendars")
                matched=[split(old[d],new[d]) for d in old]
                yield [market,key,ref,len(old),sum(r[0]>0 for r in matched),
                       *(math.fsum(col) for col in zip(*matched))]


if __name__=="__main__":
    save_csv(OUT/"attribution.csv","market rule reference dates both common_budget entry sale size delta",analyse())
