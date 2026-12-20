"""Pair each fixed reversal entry clock with the 15-minute reference by calendar day."""
import csv
import math
from collections import defaultdict

from exit_sensitivity import resample,sensitivity
from exits import MARKETS
from market import stamp
from report import save_csv
from reversal_timing import OUT, RULES, CONTROLS
from spot_archive import months, DAY


def audit(name,start,end):
    folder=OUT/name
    data=defaultdict(dict)
    expected={}
    for prefix in ("","controls_"):
        with (folder/(prefix+"daily.csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                group=data[r["rule"],r["market"]]
                if r["date"] in group:
                    raise ValueError("Duplicate return")
                group[r["date"]]=float(r["return"])
        with (folder/(prefix+"summary.csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if r["period"]=="full":
                    expected[r["rule"],r["market"]]=float(r["cagr"])
    days=(stamp(end+"-01")-stamp(start+"-01"))//DAY
    idx=resample(len(list(months(start,end))))
    report=[]
    for market in MARKETS:
        m=market.label
        a=data["original",m]
        for rule in RULES[1:]+CONTROLS:
            b=data[rule,m]
            dates=sorted(set(a)|set(b))
            delta=sensitivity({d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},
                              idx,start=start,end=end,days=days)
            if not math.isclose(delta[0],expected[rule,m]-expected["original",m],abs_tol=1e-10):
                raise ValueError("Unexpected difference")
            report.append([rule,m,*delta])
            if rule in ("buyers","fallback") and m=="normal":
                print(name,rule,*(f"{x:+.2%}" for x in delta[:4]),delta[-1])
    save_csv(folder/"paired.csv",
             "rule market difference p05 p95 difference_without3 cagr_p05 cagr_p95 removed_days",report)


if __name__=="__main__":
    for panel in ("main","top"):
        audit(panel,"2022-01","2026-12")
    audit("2021","2021-02","2022-01")
    audit("early","2019-01","2021-01")
