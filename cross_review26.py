"""Verify paired forecasts and replay positive predictions without overlapping positions."""
import argparse
from collections import defaultdict
from pathlib import Path
import json
import math
import numpy as np

from book_models26 import PILOT_PATH, account, dataset, paired_days
from cross_models26 import FIRST, CHECK, END, KINDS, MODELS, digest, forecast, lookup, months, stamp
from cross26 import OUT as CROSS, CORR, VOLUME
from models26 import lower_priority, target
from report import save_csv, atomic
from review26 import replay
from spot_archive import ASSETS, DAY


def metrics(period, actual, dates, scores):
    def error(pred):
        return np.sqrt(np.mean((pred-actual)**2))
    for model,pred in scores.items():
        family = model.split("_")[0]
        ref = scores["mean" if model=="mean" else family+"_base"]
        positive = pred>0
        lo,hi = paired_days(actual,ref,pred,dates) if model!="mean" and pred is not ref else (0.,0.)
        yield [period,model,len(actual),len(set(dates)),error(pred),error(pred)-error(ref),lo,hi,
               int(positive.sum()),int((actual[positive]>0).sum()),
               actual[positive].mean() if positive.any() else None]


def groups(period,extra,actual):
    # Descriptive cuts, not used to fit or select any strategy.
    masks = {"all":np.ones(len(actual),dtype=bool), "broad_fall":extra[:,3]>=4/6,
             "isolated":extra[:,3]<=1/6,"high_btc_corr":extra[:,0]>=.7,
             "turnover_and_count_2x":(extra[:,5]>=np.log(2))&(extra[:,6]>=np.log(2))}
    for label,mask in masks.items():
        if mask.any():
            yield [period,label,int(mask.sum()),int((actual[mask]>0).sum()),actual[mask].mean()]


def without_best(trades):
    daily = defaultdict(float)
    for r in trades:
        daily[int(r[0])//DAY] += r[-2]
    return math.fsum(daily.values())-max([0.,*daily.values()])


def minute(folder, first, end, label):
    names = ["mean"]+[m+"_"+k for m in MODELS for k in KINDS]
    blocks = []
    for month in months(first,end):
        with np.load(folder/(month+".npz"),allow_pickle=False) as data:
            blocks.append({k:data[k] for k in ["execution","extra",*names]})
    def combine(k):
        return np.concatenate([r[k] for r in blocks])
    execution = combine("execution")
    if np.any(np.diff(execution[:,0])<0):
        raise ValueError("Nonchronological candidates")
    filled = execution[:,3]>0
    actual = target(execution[filled])
    dates = execution[filled,0].astype(np.int64)//DAY
    scores, accounts, ledger = {}, [], []
    for name in names:
        p = combine(name)
        scores[name] = p[filled]
        trades,dd = replay(execution,p)
        net = math.fsum(t[-2] for t in trades)
        accounts.append([label,name,"complete",len(trades),sum(t[-2]>0 for t in trades),net,
                         without_best(trades),dd])
        ledger.extend([[label,name,*t] for t in trades])
    return list(metrics(label,actual,dates,scores)),accounts,ledger,list(groups(label,combine("extra")[filled],actual))


def book_sample(path, cutoff):
    """Include unknown outcomes in account decisions, never in fitting or forecast errors."""
    valid,x,y,incomplete,meta = dataset(path)
    if any(r["day"][:7]!="2026-11" for r in valid):
        raise ValueError("Expected November pilot")
    table = lookup("2026-11")
    def join(r,v):
        return np.r_[v,table[int(r["signal"]),ASSETS.index(r["asset"])]]
    past = [(join(r,v),a) for r,v,a in zip(valid,x,y) if int(r["exit"])<cutoff]
    future = [(r,join(r,v)) for r,v in list(zip(valid,x))+incomplete if int(r["signal"])>=cutoff]
    future.sort(key=lambda t:(int(t[0]["signal"]),ASSETS.index(t[0]["asset"])))
    train, outcome = map(np.array,zip(*past))
    rows,features = zip(*future)
    features = np.array(features)
    if not np.isfinite(train).all() or not np.isfinite(features).all():
        raise ValueError("Missing pilot indicators")
    full = forecast(train,outcome,features)
    done = np.array([r["status"]=="done" for r in rows])
    days = np.array([r["day"] for r in rows])
    actual = np.array([1e4*float(r["net"])/float(r["cost"]) for r in rows if r["status"]=="done"])
    short = {k:v[done] for k,v in full.items()}
    accounts, ledger = [], []
    for label,include in [("book",np.ones(len(rows),dtype=bool)),
                          ("book_complete_days",~np.isin(days,meta["missing_days"]))]:
        for name,p in full.items():
            result, trades = account([r for r,use in zip(rows,include) if use],p[include])
            accounts.append([label,name,*result])
            ledger.extend([[label,name,*t] for t in trades])
    k = len(CORR)+len(VOLUME)
    return list(metrics("book",actual,days[done],short)),accounts,ledger,list(groups("book",features[done,-k:],actual))


def main(folder):
    lower_priority()
    manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    if any(digest(Path(__file__).with_name(k))!=v for k,v in manifest["code"].items()):
        raise ValueError("Minute experiment has changed")
    results = [minute(folder,FIRST,CHECK,"dev"),minute(folder,CHECK,END,"check"),
               book_sample(PILOT_PATH,stamp("2026-11-22"))]
    files = [("errors","period model n days rmse_bps delta_bps low95 high95 positive wins positive_bps"),
             ("accounts","period model status trades wins net_usdt without_best_day_usdt closed_dd_pct"),
             ("ledger","period model signal asset exit predicted_bps cost net cash"),
             ("groups","period segment n wins actual_bps")]
    for (name,header),items in zip(files,zip(*results)):
        save_csv(folder/(name+".csv"),header,[r for rows in items for r in rows])
    atomic(folder/"review.json",json.dumps(dict(book=digest(PILOT_PATH),
        indicator=digest(CROSS/"2026-11.npz"),
        code={f:digest(Path(__file__).with_name(f)) for f in
              ("cross_review26.py","review26.py","book_models26.py")}),indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    main(parser.parse_args().folder)
