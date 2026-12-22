"""Post-hoc contribution by information already observed at order time. Not a new replay."""
import json
import paths134
from score152 import read,summary,m,ROOT,LOAD,e


def run():
    report=LOAD(ROOT/"result.json")
    m.check(LOAD(ROOT/"audit.json")["source"]==m.digest(ROOT/"result.json") and
            m.digest(ROOT/"orders.csv")==report["files"]["orders.csv"],"Unaudited orders")
    orders=[r for r in read(ROOT,"orders.csv") if (r["cost"],r["arm"],r["kind"])==("normal","factored","full")]
    schedule=paths134.schedule()
    output={}
    for level in ("broad2","broad3"):
        groups={"known":[],"unseen":[]}
        for row in orders:
            event=schedule.get(row["day"],{}).get(level)
            known=event is not None and event[0]<=int(row["minute"])
            groups["known" if known else "unseen"].append(row)
        output[level]={name:dict(days=len(set(r["day"] for r in items)),
                        **summary([float(r["net"]) for r in items])) for name,items in groups.items()}
        e.match(sum(v["net"] for v in output[level].values()),report["groups"]["normal"]["factored"]["full"]["net"])
    data=dict(code=m.digest(m.BASE/"context152.py"),source=m.digest(ROOT/"result.json"),groups=output)
    m.atomic(ROOT/"context.json",json.dumps(data,indent=2))
    print(output)


if __name__=="__main__":
    run()
