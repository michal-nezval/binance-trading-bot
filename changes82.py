"""Reconcile the effect of skipping a trade, including newly available entries."""
import json
import math
from replay82 import OUT,BASE,PLAN,read,save_csv,check,digest


def ledger(folder,arm,s):
    rows = [r for r in read("trades.csv",folder) if (r["arm"],r["scenario"])==(arm,s)]
    index = {(r["decision"],r["asset"]):float(r["net"]) for r in rows}
    check(len(index)==len(rows),"Duplicate entry")
    return index


def main():
    for folder in (BASE,OUT):
        check(json.loads((folder/"audit.json").read_text())["result"]==digest(folder/"result.json"),"Audit stale")
        for f,h in json.loads((folder/"result.json").read_text())["files"].items():
            check(digest(folder/f)==h,"Changed results")
    votes = {(r["decision"],r["asset"]) for r in read("decisions.csv",OUT) if r["keep"]=="1"}
    report = []
    for arm in ("single","joint"):
        for s in PLAN["scenarios"]:
            old,new = ledger(BASE,arm,s),ledger(OUT,arm,s)
            a,b = set(old),set(new)
            check(b<=votes,"Entry without positive vote")
            for label,keys in (("both",a&b),("rejected",a-votes),("blocked",(a&votes)-b),("new",b-a)):
                before = math.fsum(old.get(k,0) for k in keys)
                after = math.fsum(new.get(k,0) for k in keys)
                report.append([arm,s,label,len(keys),before,after,after-before])
            check(math.isclose(sum(row[-1] for row in report[-4:]),sum(new.values())-sum(old.values()),abs_tol=1e-8),
                  "Unbalanced change")
    save_csv(OUT/"changes.csv","arm scenario group entries before after change",report)


if __name__=="__main__":
    main()
