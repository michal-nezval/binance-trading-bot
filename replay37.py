"""Hide real snapshots and check every claimed change-only interval before the supplement."""
from pathlib import Path
import json
import math
from collections import Counter

import depth35
import paired36
from paired36 import connection, digest, snapshot, target, save_csv, lower_priority, fill, atomic, HOUR, stamp

OUT = Path("reports/paired37")


def verify_levels(reference,test):
    if test["state"]!="ok" or reference["state"]!="ok":
        return "unavailable",0
    floor = max(test["floor"],reference["floor"])
    ceiling = min(test["ceiling"],reference["ceiling"])
    levels = 0
    for k in ("bids","asks"):
        def covered(book):
            return [(p,q) for p,q in book[k] if (p>=floor if k=="bids" else p<=ceiling)]
        observed,expected = covered(test),covered(reference)
        if observed!=expected:
            raise ValueError(f"Different {k} levels in overlap")
        levels += len(observed)
    sample = fill(depth35.BUDGET,test,test)
    control = fill(depth35.BUDGET,reference,reference)
    if sample["state"]!="ok":
        return "partial",levels
    if control["state"]!="ok":
        raise ValueError("Missing complete reference")
    for k in ("entry_px","exit_px","qty","net","required_bp"):
        if not math.isclose(sample[k],control[k],rel_tol=1e-12,abs_tol=1e-10):
            raise ValueError(f"Reference mismatch {k}")
    return "matched",levels


def validate():
    meta = json.loads((depth35.OUT/"inputs.json").read_text())
    if meta["days"]!=depth35.DAYS or len(meta["hours"])!=384:
        raise ValueError("Missing validation days")
    rows = []
    with connection() as c:
        for day,a,h,sha,accepted in meta["hours"]:
            if not accepted:
                continue
            p = target(day,h,a,"orderbook",quote="USDC")
            if digest(p)!=sha:
                raise ValueError("Changed validation hour")
            times = [stamp(day)+h*HOUR+60000+i*depth35.STEP for i in range(4)]
            reference = snapshot(c,p,times)
            censored = snapshot(c,p,times,mode="updates")
            for t in times:
                result,levels = verify_levels(reference[t],censored[t])
                rows.append([day,a,t,result,levels])
    by_state = Counter(r[3] for r in rows)
    if not by_state["matched"] or len(rows)!=1484:
        raise ValueError("Incomplete validation")
    save_csv(OUT/"validation.csv","day asset ms state levels_checked",rows)
    check = dict(results=by_state,levels=sum(r[-1] for r in rows),plan=json.loads(Path("plan37.json").read_text()),
                 source=digest(Path(__file__)),library=digest(Path("paired36.py")),
                 validation=digest(depth35.OUT/"inputs.json"))
    atomic(OUT/"check.json",json.dumps(check,indent=2))
    print(by_state,check["levels"],flush=True)


if __name__=="__main__":
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    validate()
    paired36.main(supplement=True)
