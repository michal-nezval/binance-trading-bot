"""One local historical run after both data builders have passed their checks."""
import json
import os
import time

import review95 as review
from review95 import a,m,replay,tape


def ready(book_state,tape_state):
    m.check(book_state in ("waiting","binding_outcomes","prices","book","ready")
            and tape_state in ("running","done"),f"Preparation stopped {book_state} / {tape_state}")
    return (book_state,tape_state)==("ready","done")


def run():
    started=time.time()
    versions=(replay.train95.version(),replay.version(),m.digest(m.BASE/"review95.py"))
    marks={}
    def progress(stage,issue=""):
        marks.setdefault(stage,time.time())
        m.atomic(a.OUT/"run.json",json.dumps(dict(stage=stage,issue=issue,pid=os.getpid(),
                 start=started,updated=time.time(),stages=marks),indent=2))
    def check_inputs():
        m.check(not (a.CACHE/"pause").exists(),"Paused")
        m.check(versions==(replay.train95.version(),replay.version(),m.digest(m.BASE/"review95.py")),
                "Experiment changed")
    try:
        progress("waiting")
        while not ready(a.ready94.load(a.book.OUT/"status.json")["state"],
                        a.ready94.load(tape.OUT/"status.json")["state"]):
            check_inputs()
            m.check(time.time()-started<6*3600,"Preparation timed out")
            time.sleep(30)
            progress("waiting")
        check_inputs()
        a.verified()
        tape.manifest()
        a.ready94.labels()
        a.ready94.price_inputs()
        a.ready94.book_inputs()
        m.check(not (a.OUT/"status.json").exists(),"Training already attempted")
        for stage,lock,action in (("training","train95.lock",replay.train95.run),
                                  ("simulation","replay95.lock",replay.run),
                                  ("review",None,review.run)):
            check_inputs()
            progress(stage)
            if lock:
                with m.single_instance(m.ROOT/lock) as locked:
                    m.check(locked,"Another experiment running")
                    action()
            else:
                action()
        progress("done")
    except Exception as exc:
        progress("stopped",str(exc)[:360])
        raise


if __name__=="__main__":
    m.lower_priority()
    a.OUT.mkdir(exist_ok=True,parents=True)
    a.CACHE.mkdir(exist_ok=True,parents=True)
    with m.single_instance(m.ROOT/"run95.lock") as locked:
        if locked and not (a.OUT/"status.json").exists():
            run()
