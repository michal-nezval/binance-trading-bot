"""Paired, exploratory comparisons on the same book26 signals. No portfolio sums."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from book26 import OUT, VERSION, PILOT, FIELDS, CHECK
from market import utc
from report import save_csv, atomic
from ws_paper import MIN, CAPITAL, LIMIT


def audit(rows):
    seen = set()
    for r in rows:
        signal = int(r["signal"])
        key = (signal,r["asset"])
        if key in seen or utc(signal)[:10]!=r["day"]:
            raise ValueError("Duplicate signal or wrong UTC day")
        seen.add(key)
        if r["status"]!="done":
            continue
        entry, exit_, early = (int(r[k]) for k in ("entry","exit","early_exit"))
        if not (signal+1000<=entry<=signal+10000 and entry<early<=exit_
                and utc(exit_)[:10]==r["day"] and 0<float(r["cost"])<=CAPITAL*LIMIT+1e-8):
            raise ValueError(f"Bad execution times or size: {key}")
        if not all(np.isfinite(float(r[k])) for k in ("cost","net","early_net")):
            raise ValueError("Invalid cash flow")
        if r["checkpoint"]:
            t = int(r["checkpoint"])
            if not (entry+CHECK<=t<=entry+CHECK+5000 and early>=t+1000):
                raise ValueError("Premature or stale early exit")
            measured = all(r[k] not in ("",None) for k in ("pressure","pressure5","flow5"))
            expected = (measured and float(r["bid5"])<float(r["entry_price"])
                        and float(r["pressure5"])<min(.5,float(r["pressure"]))
                        and float(r["flow5"])<.5)
            if int(r["weak"])!=int(expected):
                raise ValueError("Five-minute trigger mismatch")
        elif int(r["weak"]) or early!=exit_ or r["net"]!=r["early_net"]:
            raise ValueError("Pre-checkpoint exit changed")


def scenarios(r):
    base = float(r["net"])
    early = float(r["early_net"])
    weak = int(r["weak"])
    held = r["support"]=="held"
    return (base, early, early if weak else base, base if held else 0.,
            (early if weak else base) if held else 0.)


def interval(delta, days):
    # Resample entire UTC days with all assets together, never individual signals.
    _, group = np.unique(days,return_inverse=True)
    if len(set(days)) < 2:
        return None,None
    totals, counts = np.bincount(group,weights=delta), np.bincount(group)
    rng = np.random.default_rng(26)
    idx = rng.integers(len(counts),size=(2000,len(counts)))
    return np.quantile(totals[idx].sum(1)/counts[idx].sum(1),[.025,.975])


def summarize(rows, label):
    valid = [r for r in rows if r["status"]=="done"]
    if not valid:
        return
    days = [r["day"] for r in valid]
    pnl = np.array([scenarios(r) for r in valid]).T
    cost = np.array([float(r["cost"]) for r in valid])
    held = np.array([r["support"]=="held" for r in valid])
    for i, name in enumerate(("base","all5","weak5","held","held_weak5")):
        active = held if i>=3 else np.ones(len(days),dtype=bool)
        bps = 10000*pnl[i]/cost
        diff = 10000*(pnl[i]-pnl[0])/cost
        low, high = interval(diff,days)
        yield [label,name,len(set(days)),len(valid),int(active.sum()),int((bps>0).sum()),
               bps[active].mean() if active.any() else None,bps.mean(),diff.mean(),low,high,
               int((diff>0).sum()), int((diff<0).sum())]


def review(path):
    inputs = path.with_suffix(".inputs.json")
    manifest = json.loads(inputs.read_text(encoding="utf-8"))
    if sha256(path.read_bytes()).hexdigest()!=manifest["data_sha256"]:
        raise ValueError("Ledger does not match replay inputs")
    with path.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames!=FIELDS:
            raise ValueError("Unexpected schema")
        rows = list(reader)
    audit(rows)
    counts = Counter(r["status"] for r in rows)
    if not counts["done"]:
        raise ValueError(f"No usable observations: {counts}")
    completed = [r for r in rows if r["status"]=="done"]
    groups = {"all":rows, "weak_only":[r for r in completed if int(r["weak"])],
              "checkpoint":[r for r in completed if r["checkpoint"]]}
    for k in ("asset","day","support"):
        for value in sorted({r[k] for r in completed}):
            groups[k+"="+value]=[r for r in completed if r[k]==value]
    metrics=[s for key, group in groups.items() for s in summarize(group,key)]
    save_csv(path.with_suffix(".summary.csv"),"group rule days paired trades wins trade_bps signal_bps "
             "delta_bps low95 high95 improved worse",metrics)
    meta = dict(data_sha256=manifest["data_sha256"],counts=counts,
                first_signal=utc(int(rows[0]["signal"])),last_signal=utc(int(rows[-1]["signal"])),
                sources=manifest["sources"]|{"review_book26.py":sha256(Path(__file__).read_bytes()).hexdigest()})
    atomic(path.with_suffix(".meta.json"),json.dumps(meta,indent=2))
    run = sha256(inputs.read_bytes()+path.with_suffix(".meta.json").read_bytes()
                 +path.with_suffix(".summary.csv").read_bytes()).hexdigest()[:16]
    archive = path.parent/"runs"/run
    archive.mkdir(parents=True,exist_ok=True)
    for f in (path,inputs,path.with_suffix(".meta.json"),path.with_suffix(".summary.csv")):
        dest = archive/f.name
        if not dest.exists():
            with dest.open("xb") as out:
                out.write(f.read_bytes())
        if dest.read_bytes()!=f.read_bytes():
            raise ValueError("Archived content mismatch")
    print("Snapshot",run)
    print(counts)
    for s in metrics[:10]:
        print(*[round(float(x),3) if isinstance(x,float) else x for x in s])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path",type=Path,nargs="?",
        default=OUT/(f"{VERSION}-2026-11-01-2026-11-22-"+"-".join(PILOT)+".csv"))
    review(parser.parse_args().path)
