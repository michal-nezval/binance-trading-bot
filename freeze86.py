"""Freeze one USDC candidate and require exact replay of its latest historical quarter."""
from pathlib import Path
import json
import numpy as np
from wide78 import BASE,OUT as WIDE,corpus,read,DATES,stamp,check,atomic,digest,decide,NAMES,FIELDS
from source81 import RULE,signals

OUT = Path("reports/forward86")
FILES = [BASE/"model-2026-10.txt",WIDE/"single-2026-10.txt"]


def score(x,teacher,model,means):
    if x.ndim!=4 or x.shape[-1]!=len(NAMES) or not np.isfinite(x).all():
        raise ValueError("Invalid closed-bar features")
    shape = x.shape[:-1]
    prob = teacher.predict(x.reshape(-1,len(NAMES)),num_threads=2).reshape(*shape,3)
    earlier = decide(prob,means).max(2)>0
    counts = np.zeros_like(earlier,dtype=int)
    for k in range(1,5):
        counts[:,k:] += earlier[:,:-k]
    extras = np.stack((prob[...,0],prob[...,2],prob@means,np.broadcast_to(counts[...,None],shape)),axis=-1)
    z = np.concatenate((x,extras.astype(np.float32)),axis=-1)
    return model.predict(z.reshape(-1,len(FIELDS)),num_threads=2).reshape(shape)


def main():
    import lightgbm as lgb
    teachers = read("models.csv",BASE)
    teacher = teachers[-1]
    direct, = [r for r in read("models.csv",WIDE) if r["quarter"]=="2026-10" and r["label"]=="single"]
    check([teacher["sha"],direct["sha"]]==[digest(f) for f in FILES],"Changed predictors")
    means = np.array([float(teacher["mean_"+name]) for name in ("loss","other","win")])
    start = stamp("2026-10-01")
    with corpus() as data:
        x = data["x"][data["t"]>=start]
    pred = score(x,*(lgb.Booster(model_file=str(f)) for f in FILES),means)
    with np.load(WIDE/"single"/"scores.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(pred,data["USDC"][DATES>=start])
    reference = signals()["single"][DATES>=start]
    np.testing.assert_array_equal(np.where(pred.max(2)>RULE["reserve_bp"],pred.max(2),0.),reference.max(2))
    paths = FILES+[Path(f) for f in ("freeze86.py","wide78.py","periodic27.py","winners51.py","plan40.json",
                                    "plan80.json","plan81.json","prints81.py","sequence67.py","stop79.py","replay40.py")]
    manifest = dict(start_utc="2026-12-21",candidate="81 single",mode="paper only",means=means.tolist(),
        threshold_bp=RULE["reserve_bp"],fields=FIELDS,replayed=pred.size,version=lgb.__version__,
        protocol="No refitting. Report every full UTC day including no-trade days and gaps. Compare to holding BTC/USDC and cash. Require plan40 USDC gates before considering further steps. No orders.",
        sha={str(f):digest(f) for f in paths})
    OUT.mkdir(exist_ok=True,parents=True)
    path = OUT/"frozen.json"
    text = json.dumps(manifest,indent=2)
    if path.exists():
        check(path.read_text()==text,"Frozen model changed")
    else:
        atomic(path,text)
    print(pred.size,reference.max(2).astype(bool).sum(),digest(path))


if __name__=="__main__":
    main()
