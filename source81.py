"""Use the existing research cache and its cap for all eligible USDC proposal days."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import source71
from margin80 import SPEC as RULE,OUT as PRIOR,reserve,frozen,ARMS,digest,check,save_csv,lower_priority
from bench80 import atomic

OUT = Path("reports/prints81")
SPEC = json.loads(Path("plan81.json").read_text())


def signals():
    check(digest(PRIOR/"result.json")==SPEC["parent"],"Changed model 80")
    meta = json.loads((PRIOR/"result.json").read_text())
    for f,h in meta["sources"].items():
        check(digest(Path(f))==h,"Stale code")
    for f,h in meta["files"].items():
        check(digest(PRIOR/f)==h,"Changed results")
    p = frozen()
    return {arm:reserve(p[arm,"USDC"],p["single","USDC"],RULE["reserve_bp"]) for arm in ARMS}


def pairs(scores):
    return sorted({key for s in scores.values() for key in source71.days(s)})


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    jobs = pairs(signals())
    source71.ROOT.mkdir(exist_ok=True,parents=True)
    source71.initial = source71.usage()+source71.usage("USDC")
    missing = sum(not source71.location(*k).exists() for k in jobs)
    print("Pair days",len(jobs),"missing",missing,flush=True)
    rows = []
    with ThreadPoolExecutor(2) as pool:
        for r in pool.map(source71.fetch,jobs):
            rows.append(r)
            if len(rows)%20==0:
                print(len(rows),sum(x[2] for x in rows),flush=True)
    save_csv(OUT/"archives.csv","day asset bytes sha path",rows)
    info = dict(spec=SPEC,archives=digest(OUT/"archives.csv"),code=digest(Path(__file__)),
                fetcher=digest(Path("source71.py")),size=sum(r[2] for r in rows),files=len(rows))
    atomic(OUT/"sources.json",json.dumps(info,indent=2))
    print(info["size"])


if __name__=="__main__":
    main()
