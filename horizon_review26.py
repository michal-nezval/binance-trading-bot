"""Reproduce the recorded predictions from saved weights and compare matched coverage."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

from multiscale26 import (BOOKS,CANDLES,FUSIONS,VARIANTS,SEEDS,PILOT_PATH,forward,load,
                         digest,prepare,stamp,standardize,windows)
from book_models26 import account, paired_days
from report import save_csv


def read(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def review(folder,path):
    meta = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    if any(digest(Path(__file__).with_name(k))!=v for k,v in meta["code"].items()):
        raise ValueError("Incompatible training code")
    if meta["archive"]!=digest(path.with_suffix(".multi.npz")):
        raise ValueError("Input file changed")
    args,_,_,cases,_ = prepare(path,stamp(meta["check_start"]))
    data,_ = load(path,args[3]+args[4])
    data["30s"] = np.concatenate((args[0],args[2]))
    n = len(args[1])
    frames,scaler = standardize(data,np.arange(n))
    forecasts = read(folder/"forecasts.csv")
    accounts = read(folder/"accounts.csv")
    if [(r["signal"],r["asset"]) for r in cases]!=[(r["signal"],r["asset"]) for r in forecasts]:
        raise ValueError("Signal order mismatch")
    scores = {}
    with np.load(folder/"weights.npz",allow_pickle=False) as archive:
        for key,value in scaler.items():
            np.testing.assert_allclose(value,archive[key])
        for key in VARIANTS:
            x = windows(frames[key][n:])
            results = []
            for seed in SEEDS:
                weights = [archive[f"{key}_{seed}_{i}"] for i in range(4)]
                results.append(archive["avg"]+archive["sd"]*forward(x,weights)[0])
            scores[key] = np.mean(results,axis=0)
            np.testing.assert_allclose(scores[key],[float(r[key]) for r in forecasts],atol=1e-8)
            a = next(r for r in accounts if r["sample"]=="all" and r["scale"]==key)
            stats,_ = account(cases,scores[key])
            if a["status"]!=stats[0] or int(a["trades"])!=stats[1]:
                raise ValueError("Account mismatch")
            if a["status"]=="complete":
                np.testing.assert_allclose(stats[3],float(a["net_usdt"]))
    done = np.array([r["status"]=="done" for r in cases])
    returns = np.array([1e4*float(r["net"])/float(r["cost"]) if r["status"]=="done"
                        else np.nan for r in cases])
    days = np.array([r["day"] for r in cases])
    values = []
    for key in VARIANTS:
        included = done.copy()
        for name in FUSIONS.get(key,(key,)):
            included &= np.isfinite(data[name][n:,:,0]).mean(axis=1)>=.90
        if not included.any():
            continue
        actual = returns[included]
        ref,pred = scores["30s"][included], scores[key][included]
        low,high = paired_days(actual,ref,pred,days[included])
        def error(p):
            return np.sqrt(np.mean((actual-p)**2))
        values.append([key,len(actual),len(set(days[included])),error(ref),error(pred),
                       error(pred)-error(ref),low,high])
    save_csv(folder/"dense.csv","scale n days rmse30 rmse delta_bps low95 high95",values)
    print(len(scores),"models verified on",len(cases),"signals")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    args = parser.parse_args()
    review(args.folder,args.path)
