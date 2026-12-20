"""Extend the value-of-waiting experiment to every asset and quarter using past-only base predictions."""
from pathlib import Path
import json
import numpy as np
from history75 import (ASSETS,DAY,LEFT,DATES,BASE,NAMES,LAST,OUT as HISTORY,training,months,stamp,utc,
                       decide,save_csv,read,corpus,lower_priority,atomic,digest,check,cutoff)
from winners51 import folds,verify,dataset,CONTROL,VERSION
from periodic27 import PARAMS

OUT = Path("reports/wide78")
SPEC = json.loads(Path("plan78.json").read_text())
FIELDS = NAMES+("prob_loss","prob_win","expected_bp","recent_signals")
CONFIG = dict(PARAMS,num_threads=4)
ARMS = ("single","joint")


def sources():
    paths = [Path(p) for p in ("plan78.json","wide78.py","tails68.py","periodic27.py","winners51.py",
                               "examples51.py","walk40.py","plan40.json","data/examples51/manifest.json")]
    paths += [BASE/"scores.npz",HISTORY/"earlier.npz",BASE/"models.csv",HISTORY/"earlier.csv",CONTROL/"manifest.json"]
    return {str(p):digest(p) for p in paths}


def marginal(net,last,scores):
    if net.shape!=last.shape or net.shape!=scores.shape or net.ndim!=3:
        raise ValueError("Mismatched opportunity data")
    days,n,assets = net.shape
    if not (np.isfinite(net).all() and np.isfinite(scores).all() and
            np.all((last==-1)|(last>=15*np.arange(n)[None,:,None])) and
            np.all((last>=0)|(net==0)) and np.all(last<1440)):
        raise ValueError("Bad label clock")
    suffix = np.zeros((days,n+1))
    adv = np.zeros_like(net,dtype=float)
    d = np.arange(days)
    for i in reversed(range(n)):
        # A fill at the decision minute is still unknown then.
        free = np.clip(last[:,i,:]//15+1,i+1,n)
        accept = net[:,i,:]+suffix[d[:,None],free]
        skip = suffix[:,i+1]
        adv[:,i,:] = accept-skip[:,None]
        best = scores[:,i,:].argmax(1)
        suffix[:,i] = np.where(scores[d,i,best]>0,accept[d,best],skip)
    return adv,suffix


def additions(model,x,means,reference):
    prob = model.predict(x.reshape(-1,len(NAMES)),num_threads=4).reshape(-1,LAST,len(ASSETS),3)
    scores = decide(prob,means)
    np.testing.assert_allclose(scores,reference,atol=1e-10,rtol=0.)
    active = scores.max(2)>0
    recent = np.zeros_like(active,dtype=np.int32)
    for i in range(1,5):
        recent[:,i:] += active[:,:-i]
    return np.stack((prob[...,0],prob[...,2],prob@means,np.broadcast_to(recent[...,None],scores.shape)),axis=-1)


def panels(lgb):
    with corpus() as data:
        t,x,y,residual,last = (data[k] for k in ("t","x","y","residual","last"))
    check(digest(HISTORY/"earlier.npz")==json.loads((HISTORY/"earlier.json").read_text())["scores"],"Stale history")
    check(digest(BASE/"scores.npz")==json.loads((BASE/"training.json").read_text())["scores"],"Stale model")
    use = t>=stamp("2023-01-01")
    dates = t[use]
    with np.load(HISTORY/"earlier.npz",allow_pickle=False) as history,np.load(BASE/"scores.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(np.r_[history["t"],data["t"]],dates)
        scores = np.concatenate((history["scores"],data["USDC"]))
        transfer = data["USDT"]
    np.testing.assert_array_equal(dates[dates>=LEFT],DATES)
    clock,z,_ = dataset(verify(),"USDT")
    np.testing.assert_array_equal(clock[clock>=LEFT],DATES)
    z = z[clock>=LEFT]
    other = np.concatenate((z,np.zeros_like(z[...,:1])),axis=-1)
    vals = np.full((*scores.shape,4),np.nan,dtype=np.float32)
    extra = np.full((*transfer.shape,4),np.nan,dtype=np.float32)
    starts = list(months("2023-01","2026-12"))[::3]+["2026-12"]
    refs = {r["quarter"]:r["sha"] for r in read("earlier.csv",HISTORY)}
    refs.update({r["first_month"]:r["sha"] for r in read("models.csv",BASE)})
    for m,next_m in zip(starts,starts[1:]):
        start,stop = stamp(m+"-01"),stamp(next_m+"-01")
        n = cutoff(t,start)
        _,_,means = training(y,residual,n)
        path = (HISTORY if start<LEFT else BASE)/f"model-{m}.txt"
        check(digest(path)==refs[m],"Changed teacher")
        model = lgb.Booster(model_file=str(path))
        idx = (dates>=start)&(dates<stop)
        vals[idx] = additions(model,x[(t>=start)&(t<stop)],means,scores[idx])
        if start>=LEFT:
            ids = (DATES>=start)&(DATES<stop)
            extra[ids] = additions(model,other[ids],means,transfer[ids])
    check(np.isfinite(vals).all() and np.isfinite(extra).all(),"Missing scores")
    adv,suffix = marginal(y[use],last[use],scores)
    return dates,np.concatenate((x[use],vals),axis=-1),np.concatenate((other,extra),axis=-1),y[use],adv,suffix


def joint(single,advantage):
    return np.where((single>0)&(advantage>0),advantage,0.)


def main():
    import lightgbm as lgb
    lower_priority()
    before = sources()
    OUT.mkdir(exist_ok=True,parents=True)
    dates,x,transfer,net,adv,suffix = panels(lgb)
    shape = (len(DATES),LAST,len(ASSETS))
    output = {key:{q:np.full(shape,np.nan) for q in ("USDC","USDT")} for key in ("single","advantage")}
    totals = []
    for year in range(2023,2027):
        use = (dates>=stamp(str(year)+"-01-01"))&(dates<stamp(str(year+1)+"-01-01"))
        changes = np.abs(adv[use]-net[use])>1e-7
        totals.append([year,int(use.sum()),net[use].size,int(changes.sum()),int((suffix[use,:-1]!=0).any(1).sum())])
    save_csv(OUT/"inventory.csv","year days examples changed continuation_days",totals)
    rows = []
    for m,start,stop in folds():
        end = cutoff(dates,start)
        use = (DATES>=start)&(DATES<stop)
        for label,target in (("single",net),("advantage",adv)):
            train = lgb.Dataset(x[:end].reshape(-1,len(FIELDS)),label=target[:end].ravel(),
                                feature_name=list(FIELDS),categorical_feature=["asset","usdc"])
            model = lgb.train(CONFIG,train,num_boost_round=80)
            file = OUT/f"{label}-{m}.txt"
            model.save_model(str(file))
            stored = lgb.Booster(model_file=str(file))
            for q,panel in (("USDC",x[-len(DATES):]),("USDT",transfer)):
                pred = stored.predict(panel[use].reshape(-1,len(FIELDS)),num_threads=4)
                output[label][q][use] = pred.reshape(-1,LAST,len(ASSETS))
            rows.append([m,label,utc(int(dates[end-1]))[:10],end,target[:end].size,
                         int((output[label]["USDC"][use].max(2)>0).sum()),digest(file)])
            print(*rows[-1][:-1],flush=True)
            del train,model,stored
    check(before==sources() and all(np.isfinite(a).all() for part in output.values() for a in part.values()),"Stale forecasts")
    output["joint"] = {q:joint(output["single"][q],output["advantage"][q]) for q in ("USDC","USDT")}
    save_csv(OUT/"models.csv","quarter label last_fit days examples positive_slots sha",rows)
    for name,panel in output.items():
        folder = OUT/name
        folder.mkdir(exist_ok=True)
        path = folder/"scores.npz"
        np.savez_compressed(path,t=DATES,**panel)
        atomic(folder/"training.json",json.dumps(dict(spec=SPEC,params=CONFIG,fields=FIELDS,trees=80,version=lgb.__version__,
               trainer=before,sources=VERSION,manifest=digest(CONTROL/"manifest.json"),scores=digest(path)),indent=2))


if __name__=="__main__":
    main()
