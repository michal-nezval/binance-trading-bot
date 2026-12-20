"""Paired, chronological prediction study. No access to live trading or account state."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

from models26 import TREES, lower_priority, ridge, tree
import numpy as np

from book26 import OUT, PILOT, VERSION
from market import stamp
from mass24_minutes import ASSETS, CACHE, COLUMNS, FEATURES
from report import atomic, save_csv
from review_book26 import audit
from spot_archive import DAY
from ws_paper import BUY, CAPITAL, LIMIT, MIN

PILOT_PATH = OUT/(VERSION+"-2026-11-01-2026-12-01-"+"-".join(PILOT)+".csv")
SNAP = ("pressure","spread_bps","log_depth")
CHANGE = ("depth_change","pressure_change","pressure_mean","pressure_std","spread_change")
EXTRA = ("flow", *SNAP, *CHANGE)
SETS = {"minute":len(FEATURES), "flow":len(FEATURES)+1,
        "snapshot":len(FEATURES)+1+len(SNAP), "dynamic":len(FEATURES)+len(EXTRA)+2}
PRIMARY = "catboost"  # Lowest booster error in the earlier, pre-November minute study.


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def vector(row, minute):
    """Explicit allowlist. Execution, checkpoint and outcome fields never enter features."""
    signal, quote, receipt = (int(row[k]) for k in ("signal","quote_ms","received_ms"))
    if not (signal <= min(quote,receipt) and max(quote,receipt) <= signal+5000):
        raise ValueError("Invalid signal snapshot")
    if len(minute)!=len(FEATURES):
        raise ValueError("Wrong number of minute inputs")
    if any(row[k] in (None,"") for k in EXTRA):
        return None
    data = np.array([*minute, *(float(row[k]) for k in EXTRA),
                     row["support"]=="held", row["support"]=="faded"],dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("Non-finite inputs")
    return data


def dataset(path):
    manifest = json.loads(path.with_suffix(".inputs.json").read_text(encoding="utf-8"))
    if digest(path)!=manifest["data_sha256"]:
        raise ValueError("Ledger mismatch")
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    audit(rows)
    m = {}
    hashes = {}
    for month in sorted({r["day"][:7] for r in rows}):
        p = CACHE/(month+".npz")
        hashes[month] = digest(p)
        with np.load(p,allow_pickle=False) as archive:
            if tuple(archive["columns"])!=COLUMNS:
                raise ValueError("Wrong minute cache schema")
            for record in archive["rows"]:
                key = (int(record[0]), ASSETS[int(record[1])])
                if key in m:
                    raise ValueError("Duplicate minute candidate")
                m[key] = record[6:]
    valid, features, ignored, incomplete = [], [], Counter(), []
    missing_days = sorted({r["day"] for r in rows if r["status"]!="done"})
    for row in rows:
        if not row["quote_ms"]:
            if row["status"]=="done":
                raise ValueError("Missing signal snapshot")
            ignored[row["status"]]+=1
            continue
        x = vector(row,m[int(row["signal"]),row["asset"]])
        if x is None:
            ignored["missing_inputs"]+=1
            if row["day"] not in missing_days:
                missing_days.append(row["day"])
            continue
        if row["entry"] and max(int(row["received_ms"]),int(row["quote_ms"]))>=int(row["entry"]):
            raise ValueError("Input not strictly before entry")
        if row["status"]!="done":
            ignored[row["status"]]+=1
            incomplete.append((row,x))
            continue
        valid.append(row)
        features.append(x)
    y = np.array([10000*float(r["net"])/float(r["cost"]) for r in valid])
    return valid,np.array(features),y,incomplete,dict(inputs=manifest,minutes=hashes,
            excluded=ignored,missing_days=sorted(missing_days))


def splits(rows, start, check):
    """Expanding daily development folds, then a single frozen evaluation block."""
    days = np.array([stamp(r["day"]) for r in rows])
    closed = np.array([int(r["exit"]) for r in rows])
    if not start<check or not (days>=check).any():
        raise ValueError("Missing check period")
    for boundary in range(start,check+1,DAY):
        future = days==boundary if boundary<check else days>=check
        if future.any():
            past = (days<boundary) & (closed<boundary)
            if not past.any():
                raise ValueError("No previous outcomes")
            yield "dev" if boundary<check else "check",past,future


def forecasts(x, y, future):
    yield "mean","mean",np.full(len(future),y.mean())
    for kind,n in SETS.items():
        a = np.ascontiguousarray(x[:,:n])
        b = np.ascontiguousarray(future[:,:n])
        yield "ridge",kind,ridge(a,y,b)
        for model in TREES:
            yield model,kind,tree(model,a,y,b)


def paired_days(y, ref, pred, day):
    """RMSE difference, resampling identical complete days in both arms."""
    _, groups = np.unique(day,return_inverse=True)
    count = np.bincount(groups)
    idx = np.random.default_rng(26).integers(len(count),size=(2000,len(count)))
    def errors(estimate):
        totals = np.bincount(groups,weights=(estimate-y)**2)
        return np.sqrt(totals[idx].sum(1)/count[idx].sum(1))
    return np.quantile(errors(pred)-errors(ref),[.025,.975])


def analyze(rows,x,y,start,check):
    periods = {"dev":[], "check":[]}
    for phase,past,future in splits(rows,start,check):
        results = {(m,k):p for m,k,p in forecasts(x[past],y[past],x[future])}
        if any(len(p)!=sum(future) or not np.isfinite(p).all() for p in results.values()):
            raise ValueError("Invalid prediction")
        periods[phase].append((np.flatnonzero(future),int(past.sum()),results))
    summary, predictions, paired = [], [], []
    for phase,folds in periods.items():
        if not folds:
            raise ValueError("Empty evaluation period")
        idx = np.concatenate([f[0] for f in folds])
        ntrain = np.concatenate([np.full(len(ids),n) for ids,n,_ in folds])
        days = np.array([rows[i]["day"] for i in idx])
        actual = y[idx]
        scores = {key:np.concatenate([f[2][key] for f in folds]) for key in folds[0][2]}
        def error(p):
            return np.sqrt(np.mean((p-actual)**2))
        for (model,kind),pred in scores.items():
            mask = pred>0
            summary.append([phase,model,kind,len(days),len(set(days)),error(pred),
                            np.mean(abs(pred-actual)),pred.mean(),actual.mean(),mask.sum(),
                            sum(actual[mask]>0),actual[mask].mean() if mask.any() else None])
            for i,n,p,a in zip(idx,ntrain,pred,actual):
                r = rows[i]
                predictions.append([phase,model,kind,r["signal"],r["asset"],n,p,a])
            if kind=="dynamic":
                for other in ("minute","snapshot","mean"):
                    ref = scores[("mean","mean") if other=="mean" else (model,other)]
                    lo,hi = paired_days(actual,ref,pred,days)
                    paired.append([phase,model,other,error(pred)-error(ref),lo,hi])
    return summary, predictions, paired


def account(rows, scores):
    """Replay the frozen check model only. Stop on any selected unresolved exposure."""
    cash = peak = CAPITAL
    ready = dd = 0
    counts = Counter()
    daily = defaultdict(float)
    trades = []
    for r, score in zip(rows,scores,strict=True):
        t = int(r["signal"])
        if score<=0 or t<ready or counts[r["day"]]>=3:
            continue
        ready = t+MIN
        if r["status"]=="skip":
            continue
        if r["status"]!="done":
            return ["unresolved",len(trades),None,None,None,None],trades
        # Preserve the recorded L2 fill and its VWAP, never increase the original notional.
        cost = float(r["cost"])
        amount = min(cash*LIMIT,cost)
        if amount<10*BUY:
            continue
        pnl = float(r["net"])*amount/cost
        cash += pnl
        peak = max(peak,cash)
        dd = max(dd,100*(1-cash/peak))
        counts[r["day"]]+=1
        daily[r["day"]]+=pnl
        trades.append([r["signal"],r["asset"],r["exit"],score,amount,pnl,cash])
        ready = int(r["exit"])+30*MIN
    return ["complete",len(trades),sum(t[-2]>0 for t in trades),cash-CAPITAL,
            cash-CAPITAL-max([0.,*daily.values()]),dd],trades


def check_accounts(rows,x,y,incomplete,check,recorded,missing_days):
    # Gaps may become known only after buying. Score those entries before examining status.
    past = [i for i,r in enumerate(rows) if int(r["exit"])<check]
    candidates = [(r,v) for r,v in zip(rows,x) if int(r["signal"])>=check]
    candidates.extend((r,v) for r,v in incomplete if int(r["signal"])>=check)
    candidates.sort(key=lambda pair:(int(pair[0]["signal"]),ASSETS.index(pair[0]["asset"])))
    signals, features = zip(*candidates)
    original = {(m,k,t,a):p for phase,m,k,t,a,_,p,_ in recorded if phase=="check"}
    stats,ledger = [],[]
    complete = np.array([r["day"] not in missing_days for r in signals])
    for model,kind,pred in forecasts(x[past],y[past],np.array(features)):
        for r,p in zip(signals,pred):
            if r["status"]=="done":
                ref = original[model,kind,r["signal"],r["asset"]]
                if not np.isclose(p,ref,atol=1e-5):
                    raise ValueError("Replayed forecast differs from fixed model")
        for label,mask in (("all",np.ones(len(signals),dtype=bool)),("complete_days",complete)):
            if mask.any():
                sample = [r for r,use in zip(signals,mask) if use]
                summary,trades = account(sample,pred[mask])
                stats.append([label,len({r["day"] for r in sample}),model,kind,*summary])
                ledger.extend([[label,model,kind,*t] for t in trades])
    return stats,ledger


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    parser.add_argument("--dev",default="2026-11-08")
    parser.add_argument("--check",default="2026-11-22")
    args = parser.parse_args()
    lower_priority()
    rows,x,y,incomplete,meta = dataset(args.path)
    print("Paired examples",len(rows),"excluded",meta["excluded"],flush=True)
    summary, predictions, paired = analyze(rows,x,y,stamp(args.dev),stamp(args.check))
    accounts,ledger = check_accounts(rows,x,y,incomplete,stamp(args.check),predictions,meta["missing_days"])
    import catboost, lightgbm, xgboost
    meta.update(dev=args.dev,check=args.check,primary=PRIMARY,
                packages={p.__name__:p.__version__ for p in (np,catboost,lightgbm,xgboost)},
                code={f:digest(Path(__file__).with_name(f)) for f in
                      ("book_models26.py","models26.py","contest26.py","review_book26.py")})
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = OUT/"experiments"/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(exist_ok=True,parents=True)
    save_csv(dest/"summary.csv","period model features examples days rmse_bps mae_bps "
             "forecast_bps actual_bps positive wins positive_actual_bps",summary)
    save_csv(dest/"predictions.csv","period model features signal asset train forecast_bps actual_bps",predictions)
    save_csv(dest/"paired.csv","period model reference dynamic_minus_ref_bps low95 high95",paired)
    save_csv(dest/"accounts.csv","sample days model features status trades wins net_usdt without_best_day_usdt closed_dd_pct",accounts)
    save_csv(dest/"ledger.csv","sample model features signal asset exit predicted_bps cost net cash",ledger)
    atomic(dest/"manifest.json",raw)
    print(dest)


if __name__=="__main__":
    main()
