"""Verify the comparison and attribute changes to overlapping trade opportunities."""
from pathlib import Path
import json
import numpy as np
from chance73 import OUT,SPEC,PREVIOUS,DATES,read,compare,check,digest,utc,save_csv,atomic
from confirm72 import CONTROL
from replay70 import OUT as FIRST


def main():
    stats = json.loads((OUT/"result.json").read_text())
    check(stats["code"]==digest(Path("chance73.py")) and stats["spec"]==SPEC,"Stale random control")
    check(stats["source"]==digest(PREVIOUS/"result.json"),"Changed confirmation")
    trials = read("simulation.csv",OUT)
    check([r["id"] for r in trials]==["up","down","both"]+list(map(str,range(SPEC["replicates"]))),"Missing paths")
    net = np.array([float(r["net"]) for r in trials[3:]])
    compare(stats["matched_or_better"],sum(net>=stats["up"]))
    compare(stats["mean"],net.mean())
    compare(stats["mean_trades"],np.mean([int(r["trades"]) for r in trials[3:]]))
    np.testing.assert_allclose(stats["quantiles"],np.percentile(net,[2.5,50,97.5]))
    days = read("days.csv",OUT)
    check([r["day"] for r in days]==[utc(int(t))[:10] for t in DATES],"Date mismatch")
    for field in ("up","down","both","random_mean"):
        compare(sum(float(r[field]) for r in days),stats["mean" if field=="random_mean" else field])
    for method in ("up","down"):
        actual = [r for r in read("days.csv",PREVIOUS) if r["method"]==method and r["scenario"]=="normal"]
        np.testing.assert_array_equal([float(r[method]) for r in days],[float(r["net"]) for r in actual])
    for field in ("random","down","both"):
        ref = stats["mean" if field=="random" else field]
        compare(stats["up"]-ref,stats["differences"][field]["net"])
    rows = []
    for version,folder,category in (("70",FIRST,"advantage_bp"),("71",CONTROL,"limit_exit"),("72",PREVIOUS,"side")):
        cases = read("fixed.csv",folder)
        if version=="70":
            cases = [r for r in cases if r["model"]=="tails68"]
        check(len(cases)==len({r["decision"] for r in cases})==163,"Changed signal count")
        for r in cases:
            if version=="70":
                r["class"] = "positive" if float(r[category])>0 else "nonpositive"
                r["original"],r["alternative"] = r["now"],r["choose"]
            elif version=="71":
                r["class"] = "miss" if r[category]=="miss" else "fill"
                r["original"],r["alternative"] = r["market"],r["limit"]
            else:
                r["class"],r["alternative"] = r[category],r["up"]
        for tag in sorted({r["class"] for r in cases}):
            batch = [r for r in cases if r["class"]==tag]
            old,new = [np.array([float(r[k]) for r in batch]) for k in ("original","alternative")]
            rows.append([version,tag,len(batch),int((old>0).sum()),old.sum(),new.sum(),new.sum()-old.sum()])
    save_csv(OUT/"fixed_summary.csv","version group signals original_wins original alternative delta",rows)
    overlap = read("overlap.csv",OUT)
    compare(sum(float(r["actual_up"]) for r in overlap),stats["up"])
    compare(sum(float(r["fixed_up"]) for r in overlap),sum(r[5] for r in rows if r[0]=="72"))
    checks = dict(random_paths=len(net),dates=len(days),hashes={f:digest(OUT/f) for f in
                  ("result.json","simulation.csv","days.csv","fixed_summary.csv","overlap.csv")})
    atomic(OUT/"audit.json",json.dumps(checks,indent=2))
    print(rows)


if __name__=="__main__":
    main()
