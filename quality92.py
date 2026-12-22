"""One local, bounded follow-up of the two archive checks. Never starts training."""
import argparse
import json
import time

import availability92
import market92 as m
import replay32 as b
import verify92


def ready(status,terminal,now):
    if status["state"]==terminal and not status.get("errors"):
        m.check(status["total"]==status["completed"]>0,"Incomplete source")
        return True
    m.check(status["state"] in ("running","indexing"),f"Source state {status['state']}")
    m.check(now-status["updated"]<1800,"No update for 30 minutes")
    return False


def run(wait):
    tasks={"minutes":(m.OUT/"status.json","verified",verify92.audit,"audit.json"),
           "book":(b.STATUS,"done",availability92.audit,"book-audit.json")}
    version={name:m.digest(m.BASE/name) for name in set(m.FILES+b.SOURCES+
             ("availability92.py","verify92.py","quality92.py"))}
    results={}
    report=m.OUT/"checks.json"
    start=time.time()
    def publish(state):
        m.atomic(report,json.dumps(dict(state=state,start=start,updated=time.time(),results=results),indent=2))
    publish("running")
    while tasks:
        for key,(path,terminal,audit,target) in list(tasks.items()):
            try:
                status=json.loads(path.read_text())
                if not ready(status,terminal,time.time()):
                    continue
                m.check(all(m.digest(m.BASE/f)==sha for f,sha in version.items()),"Audit code changed")
                results[key]={"state":"checking"}
                publish("running")
                audit()
                after=json.loads(path.read_text())
                m.check(after==status and all(m.digest(m.BASE/f)==sha for f,sha in version.items()),
                        "Audit inputs changed")
                results[key]={"state":"checked","file":target,"sha256":m.digest(m.OUT/target)}
            except Exception as exc:
                results[key]={"state":"error","issue":f"{type(exc).__name__} {exc}"[:500]}
            del tasks[key]
            publish("running")
        if tasks:
            if not wait or time.time()-start>6*3600:
                publish("pending")
                return 2
            time.sleep(30)
    failed=any(r["state"]!="checked" for r in results.values())
    publish("error" if failed else "checked")
    return int(failed)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--wait",action="store_true")
    m.lower_priority()
    m.OUT.mkdir(parents=True,exist_ok=True)
    m.ROOT.mkdir(parents=True,exist_ok=True)
    with m.single_instance(m.ROOT/"checks.lock") as locked:
        if locked:
            raise SystemExit(run(parser.parse_args().wait))
