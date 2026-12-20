"""Use all eight liquid pairs for fitting, keeping the three-pair test matched."""
import os
if __name__ in ("__main__","__mp_main__"):
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import numpy as np

from book26 import PILOT,ASSETS
from cnn26 import lower_priority,prepare,evaluate,digest,stamp,forward,normalize,windows
from long26 import (PATH, DATES_DEV, batch, folds, candles, pre, restore, SEEDS)
from report import atomic,save_csv

WIDE = PATH.with_name(PATH.name.replace("-".join(PILOT),"-".join(ASSETS)))
MODEL_STEPS = {"short":[12,48]}


def frozen(x):
    """Keep the original encoder fixed. No updates from later months."""
    manifest = json.loads((pre.PRE/"manifest.json").read_text())
    if manifest["source"]!=digest(Path("pretrain26.py")) or manifest["stop"]>"2026-11":
        raise ValueError("Check pretraining boundary")
    with np.load(pre.PRE/"weights.npz",allow_pickle=False) as w:
        z = windows(normalize(x,w["center"],w["scale"]))
        parts = []
        for seed in pre.SEEDS:
            p = [w[f"{int(w['best'])}_{seed}_{i}"] for i in range(4)]
            parts.append(forward(z,p)[2])
    return np.hstack(parts)


def linear(x,y,test):
    """Fixed strong ridge penalty with an unpenalized intercept."""
    center,scale = x.mean(axis=0),np.maximum(1e-6,x.std(axis=0))
    z = (x-center)/scale
    beta = np.linalg.solve(z.T@z+len(y)*np.eye(z.shape[1]),z.T@(y-y.mean()))
    return y.mean()+((test-center)/scale)@beta,dict(center=center,scale=scale,beta=beta,avg=y.mean())


def predict(pool,data,y,train,test,save=False):
    scores,w = batch(pool,data,y,train,test,MODEL_STEPS,save)
    for name in ("summary","combined"):
        a = data[name]
        scores[name],params = linear(a[train],y[train],a[test])
        w.update({name+"_"+k:v for k,v in params.items()})
    return scores,w


def fit_selection(pool,data,y,past,dest):
    history,errors = [],{}
    for start,train,val in folds(past):
        forecasts,_ = predict(pool,data,y,train,val)
        for name,p in forecasts.items():
            err = float(np.sqrt(np.mean((p-y[val])**2)))
            errors.setdefault(name,[]).append(err)
            history.append([start,len(train),len(val),name,err,int(sum(p>0))])
    save_csv(dest/"validation.csv","start train validation model rmse_bps positive",history)
    means = {k:float(np.mean(v)) for k,v in errors.items()}
    chosen = min(means,key=means.get)
    atomic(dest/"selection.json",json.dumps(dict(chosen=chosen,mean_rmse=means),indent=2))
    print("Selected",chosen,flush=True)


def matched(data,y,past,later,rows,args,original_rows):
    """Require identical input sequences, costs and outcomes on the original pairs."""
    ids = {ASSETS.index(k) for k in PILOT}
    train,test = [np.flatnonzero([i in ids for _,i in keys]) for keys in (past,later)]
    x,old_y,future,old_past,old_later = args
    if ([past[i] for i in train]!=old_past or [later[i] for i in test]!=old_later
            or [rows[i] for i in test]!=list(original_rows)):
        raise ValueError("Changed original sample")
    np.testing.assert_array_equal(y[train],old_y)
    np.testing.assert_array_equal(data[train],x)
    np.testing.assert_array_equal(data[len(y)+test],future)
    return train,test


def report(dest,subset,rows,scores,missing):
    summary,accounts,ledger = evaluate(rows,scores,missing)
    save_csv(dest/(subset+"-errors.csv"),"model n rmse_bps mae_bps positive wins cnn_minus_model low95 high95",summary)
    save_csv(dest/(subset+"-accounts.csv"),"sample days model status trades wins net_usdt without_best_day_usdt closed_dd_pct",accounts)
    save_csv(dest/(subset+"-ledger.csv"),"sample model signal asset exit predicted_bps cost net cash",ledger)
    save_csv(dest/(subset+"-predictions.csv"),"signal asset status "+" ".join(scores),
             ([r["signal"],r["asset"],r["status"],*(p[i] for p in scores.values())] for i,r in enumerate(rows)))
    return summary,accounts


def overview(dest,reports,train):
    chosen = json.loads((dest/"selection.json").read_text())["chosen"]
    lines = ["# Trénink na osmi párech", "",
             f"Do 9. prosince 2026 jsme měli {train} dokončených příkladů pro trénink. "
             f"Podle průměru chyb ze tří předchozích období jsme vybrali `{chosen}`.",
             "Kontrola zahrnuje 10.–19. prosinec. Původní tři páry už byly v tomto období testovány.",
             "RMSE měří chybu v bazických bodech. Nižší hodnota je lepší. "
             "Zisk uvádíme v USDT po nákladech. Pomlčka označuje neuzavřenou simulaci.",
             "", "Na původních třech párech označuje cnn síť trénovanou jen na nich. "
             "Na všech osmi a na dodatečných pěti označuje cnn síť trénovanou na osmi párech. "
             "Obě prošly daty 48krát. Model short_48 umožňuje přímé srovnání na původních párech."]
    for label,(summary,accounts) in reports.items():
        stats = {r[2]:r for r in accounts if r[0]=="all"}
        lines += ["",f"## {label}","","| Model | Příklady | RMSE | Obchody | Čistý výsledek |",
                  "|---|---:|---:|---:|---:|"]
        for name,n,error,*_ in summary:
            row = stats[name]
            result = f"{row[6]:+.2f}" if row[3]=="complete" else "—"
            lines.append(f"| {name} | {n} | {error:.2f} | {row[4]} | {result} |")
    lines += ["","Skupiny se překrývají a mají samostatné simulace. Výsledky nelze sčítat. "
              "Modely neřídí žádný účet.", ""]
    atomic(dest/"vysledky.md","\n".join(lines))


def run():
    lower_priority()
    check = stamp(DATES_DEV[-1])
    args,base,future_base,rows,meta = prepare(WIDE,check)
    ref,_,_,ref_rows,ref_meta = prepare(PATH,check)
    x,y,future,past,later = args
    keys = past+later
    data = {"short":np.concatenate([x,future]),"summary":np.vstack([base,future_base])}
    small,subset = matched(data["short"],y,past,later,rows,ref,ref_rows)
    features = frozen(candles(keys))
    data["combined"] = np.hstack([data["summary"],features])
    files = [Path(f+".py") for f in ("wide26","long26","cnn26","horizon_inputs26","pretrain26",
             "partial26","book_models26","sequence26","review_book26")]
    files.extend([pre.PRE/"manifest.json",pre.PRE/"weights.npz"])
    meta.update(dev=DATES_DEV,steps=MODEL_STEPS,seeds=SEEDS,numpy=np.__version__,
                reference=ref_meta["ledger"],files={str(f):digest(f) for f in files},
                inputs_sha={k:sha256(v.tobytes()).hexdigest() for k,v in data.items()})
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = WIDE.parent/"wide"/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,len(y),len(rows),flush=True)
    train,test = np.arange(len(y)),np.arange(len(y),len(keys))
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        fit_selection(pool,data,y,past,dest)
        scores,w = predict(pool,data,y,train,test,True)
        restricted,_ = batch(pool,data,y,small,test[subset],MODEL_STEPS)
    np.savez_compressed(dest/"weights.npz",**w)
    with np.load(dest/"weights.npz",allow_pickle=False) as saved:
        for n in MODEL_STEPS["short"]:
            pred = restore(saved,future,"short",n)
            np.testing.assert_allclose(scores[f"short_{n}"],pred,atol=1e-8)
        for k in ("summary","combined"):
            center,scale,beta,avg = [saved[k+"_"+p] for p in ("center","scale","beta","avg")]
            np.testing.assert_allclose(scores[k],avg+((data[k][test]-center)/scale)@beta,atol=1e-8)
    # On all eight pairs, the reference is the 48-step eight-pair model.
    # On original pairs, use the three-pair 48-step baseline for paired differences.
    selected = {k:p[subset] for k,p in scores.items()}
    selected["cnn"] = restricted["short_48"]
    selected["restricted_12"] = restricted["short_12"]
    selected["restricted_mean"] = restricted["mean"]
    original = report(dest,"original",ref_rows,selected,ref_meta["missing_days"])
    scores["cnn"] = scores.pop("short_48")
    full = report(dest,"all",rows,scores,meta["missing_days"])
    extra = np.flatnonzero([r["asset"] not in PILOT for r in rows])
    added = report(dest,"added",[rows[i] for i in extra],{k:v[extra] for k,v in scores.items()},meta["missing_days"])
    overview(dest,{"Všech osm párů":full,"ADA, LINK a DOGE":original,
                   "BTC, ETH, BNB, SOL a XRP":added},len(y))
    atomic(dest/"manifest.json",raw)
    print(dest,"verified",flush=True)


if __name__=="__main__":
    run()
