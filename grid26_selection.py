"""Attribute decision quality at equal trade counts, without changing any forecasts."""
import csv
import json
from pathlib import Path
from hashlib import sha256

import numpy as np

from grid26 import load
from grid26_data import ASSETS,SLOTS
from market import utc
from report import save_csv,atomic


def controls(labels):
    a = labels.reshape(-1,len(SLOTS),len(ASSETS),9)
    if (np.any(a[:,:,:,2]!=np.arange(len(ASSETS))) or
            np.any(a[:,:,:,1]!=SLOTS[:,None]) or np.any(a[:,:,:,0]!=a[:,:1,:1,0])):
        raise ValueError("Inconsistent time grid")
    # Equal weight per unit of deployed capital. An unfilled alternative earns zero.
    by_slot = a[:,:,:,8].mean(2)
    by_day = by_slot.mean(1)
    return {(utc(day)[:10],int(t)):(by_slot[i,j],by_day[i],a[i,j,:,8])
            for i,day in enumerate(a[:,0,0,0]) for j,t in enumerate(SLOTS)}


def interval(differences,groups):
    # Keep correlated decisions together. A descriptive interval over observed months.
    names,idx = np.unique(groups,return_inverse=True)
    amounts = np.bincount(idx,weights=differences)
    n = np.bincount(idx)
    sampled = np.random.default_rng(26).integers(len(names),size=(5000,len(names)))
    return np.quantile(amounts[sampled].sum(1)/n[sampled].sum(1),[.025,.975])


def run(folder):
    info = json.loads((folder/"manifest.json").read_text())["info"]
    _,labels = load(info)
    lookup = controls(labels)
    rows = []
    with (folder/"comparison-trades.csv").open() as f:
        for r in csv.DictReader(f):
            if r["setup"]!="average" or r["costs"]!="base":
                continue
            slot,day,opportunities = lookup[r["day"],int(r["signal_min"])]
            actual = 10000*float(r["net"])/float(r["cost"])
            np.testing.assert_allclose(actual,opportunities[ASSETS.index(r["asset"])],atol=1e-7)
            rows.append([r["day"],r["signal_min"],r["asset"],actual,slot,day])
    summary = []
    for year in ("","2024","2025","2026"):
        part = [r for r in rows if r[0].startswith(year)]
        if not part:
            continue
        selected,slot,day = np.array([r[3:] for r in part]).T
        month = [r[0][:7] for r in part]
        summary.append([year or "all",len(part),selected.mean(),slot.mean(),day.mean(),
                        (selected-slot).mean(),*interval(selected-slot,month),
                        (slot-day).mean(),*interval(slot-day,month)])
    save_csv(folder/"matched.csv","day minute asset actual_bps same_time_bps same_day_bps",rows)
    save_csv(folder/"attribution.csv","period trades actual_bps same_time_bps same_day_bps asset_delta low95 high95 time_delta time_low95 time_high95",summary)
    atomic(folder/"attribution.json",json.dumps(dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),
           trades=sha256((folder/"comparison-trades.csv").read_bytes()).hexdigest()),indent=2))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    run(parser.parse_args().folder)
