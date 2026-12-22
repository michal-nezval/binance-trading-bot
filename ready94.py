"""Prepare and bind the audited five-minute inputs and independent labels. No training."""
import argparse
import csv
import json
import time

import numpy as np

import book94 as book
import market92 as m
import outcomes93 as o
import panel93 as panel


OUT=book.OUT
CLOCK=book.STEP


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def clock(t,days):
    wanted=np.array([m.stamp(d) for d in days],dtype=np.int64)[:,None]+np.arange(288,dtype=np.int64)*CLOCK
    m.check(t.dtype==np.int64 and np.array_equal(t,wanted),"Wrong decision clock")


def price_inputs():
    info=load(panel.OUT/"inputs.json")
    days=m.DAYS[1:]
    m.check(info["mode"]=="inputs" and info["sources"]==panel.sources() and
            info["inputs"]==panel.verified() and info["days"]==len(days) and
            info["observations"]==len(days)*288*len(m.ASSETS),"Unverified price predictors")
    periods=sorted(set(d[:7] for d in days))
    m.check(set(info["outputs"])=={month+".npz" for month in periods},"Wrong predictor months")
    for month in periods:
        path=panel.CACHE/(month+".npz")
        m.check(info["outputs"][path.name]==m.digest(path),"Changed price predictors")
        with np.load(path,allow_pickle=False) as z:
            batch=[d for d in days if d[:7]==month]
            clock(z["t"],batch)
            x=z["x"]
            m.check(tuple(z["assets"])==m.ASSETS and tuple(z["fields"])==panel.s.FIELDS and
                    x.shape==(len(batch),288,len(m.ASSETS),len(panel.s.FIELDS)) and
                    np.isfinite(x).all(),"Malformed price predictors")


def book_inputs():
    info=load(OUT/"inputs.json")
    path=book.ROOT/"book.npz"
    m.check(info["mode"]=="inputs" and info["recovery"]==book.overlay.sources() and
            info["digest"]==m.digest(path) and info["script"]==m.digest(m.BASE/"book94.py") and
            info["overlay"]==m.digest(book.overlay.OUT/"manifest.json") and
            info["audit"]==m.digest(m.OUT/"book-audit.json"),"Unverified L2 predictors")
    with np.load(path,allow_pickle=False) as z:
        t,x=z["t"],z["x"]
        clock(t.reshape(-1,288),m.DAYS[1:])
        m.check(t.ndim==1 and tuple(z["assets"])==m.ASSETS and tuple(z["fields"])==book.FIELDS and
                x.shape==(len(t),len(m.ASSETS),len(book.FIELDS)) and
                not np.isinf(x).any(),"Malformed L2 predictors")
        active=np.isfinite(x[:,:,0])
        m.check(info["usable"]==int(active.sum()) and np.isnan(x[~active]).all()
                and np.isfinite(x[active,:len(book.BASE)]).all(),"Invalid L2 fallback")
        return int(active.sum()),int(active.all(axis=1).sum())


def labels():
    root=o.OUT
    product=load(root/"outcomes.json")
    audit=load(root/"audit.json")
    m.check(load(root/"verification.json")["state"]=="checked" and audit["mode"]=="audit" and
            product["sources"]==o.sources() and product["manifest"]==m.digest(m.OUT/"verified.json") and
            product["ledger"]==m.digest(root/"ledger.csv") and audit["outcomes"]==m.digest(root/"outcomes.json")
            and audit["digest"]==m.digest(root/"audit.csv") and
            audit["profile"]==m.digest(root/"audit-residual.csv") and
            audit["script"]==m.digest(m.BASE/"audit_outcomes93.py"),"Outcomes not audited")
    with (root/"ledger.csv").open(newline="") as src:
        entries=list(csv.DictReader(src))
    with (root/"audit.csv").open(newline="") as src:
        verified=sorted((r["day"],r["asset"],r["digest"]) for r in csv.DictReader(src))
    pairs=[(d,a) for d in m.DAYS[1:] for a in m.ASSETS]
    m.check([(r["day"],r["asset"]) for r in entries]==pairs and
            sorted((r["day"],r["asset"],r["digest"]) for r in entries)==verified,
            "Simulation dates and assets differ")
    m.check(product["pairs"]==audit["blocks"]==len(pairs) and
            audit["settled"]+audit["no_entry"]+audit["residual"]==len(pairs)*len(o.SCENARIOS)*len(o.I),
            "Missing simulation requests")
    return len(pairs)*o.N


def run(wait):
    started=time.time()
    def publish(state,issue=""):
        m.atomic(OUT/"status.json",json.dumps(dict(start=started,state=state,issue=issue,
                 updated=time.time()),indent=2))
    def await_sources():
        while True:
            jobs=(load(m.OUT/"checks.json"),load(book.overlay.OUT/"status.json"),
                  load(o.OUT/"verification.json"))
            states=tuple(job["state"] for job in jobs)
            if states==("checked","done","checked"):
                return True
            m.check(all(s in ("running","waiting","checking","checked","done") for s in states)
                    and not any(r["state"]=="error" for r in jobs[0]["results"].values()),
                    f"Upstream issue {states}")
            publish("waiting")
            if not wait:
                return False
            m.check(time.time()-started<6*3600,"Waiting limit reached")
            time.sleep(30)
    try:
        if not await_sources():
            return 2
        publish("binding_outcomes")
        attempts=labels()
        publish("prices")
        panel.run(False)
        price_inputs()
        publish("book")
        book.build(False)
        valid,all_pairs=book_inputs()
        paths=(panel.OUT/"inputs.json",OUT/"inputs.json",o.OUT/"audit.json",o.OUT/"outcomes.json",
               m.OUT/"checks.json",book.overlay.OUT/"manifest.json",m.BASE/"ready94.py")
        meta=dict(inputs={str(p.relative_to(m.BASE)):m.digest(p) for p in paths},attempts=attempts,
                  days=len(m.DAYS)-1,decision_times=(len(m.DAYS)-1)*288,
                  book_pair_times=valid,all_pairs_simultaneous=all_pairs,
                  price_features=len(panel.s.FIELDS),book_features=len(book.FIELDS))
        m.atomic(OUT/"ready.json",json.dumps(meta,indent=2))
        publish("ready")
        return 0
    except Exception as exc:
        publish("error",str(exc)[:480])
        raise


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--wait",action="store_true")
    m.lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    book.ROOT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(book.ROOT/"prepare.lock") as locked:
        if locked:
            raise SystemExit(run(args.parse_args().wait))
