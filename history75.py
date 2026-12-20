"""Out-of-time historical proposals to train the continuation policy, without seeing 2025 returns."""
from pathlib import Path
import json
import numpy as np
from tails68 import (CONFIG,NAMES,LAST,ASSETS,corpus,training,decide,lower_priority,utc,save_csv,
                     check,digest,atomic,OUT as BASE,sources)
from winners51 import DAY,stamp,months,LEFT,DATES
from verify40 import read
from source71 import original

OUT = Path("reports/continuation75")
RULES = json.loads(Path("plan75.json").read_text())


def source_files():
    return {**sources(),**{f:digest(Path(f)) for f in ("history75.py","plan75.json","tails68.py","winners51.py")}}


def cutoff(t,start):
    check((np.diff(t)>0).all() and not np.any(t%DAY) and start%DAY==0,"Invalid clock")
    stop = int(np.searchsorted(t,start-DAY))
    check(stop>=350 and t[stop-1]+DAY<start,"Insufficient training")
    return stop


def predict(model,x,means):
    prob = model.predict(x.reshape(-1,len(NAMES)),num_threads=4)
    return decide(prob.reshape(-1,LAST,len(ASSETS),3),means)


def main():
    import lightgbm as lgb
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    before = source_files()
    with corpus() as data:
        t,x,y,residual = (data[k] for k in ("t","x","y","residual"))
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    begin = stamp("2023-01-01")
    eligible = (t>=begin)&(t<LEFT)
    scores = np.full(y[eligible].shape,np.nan)
    rows = []
    starts = list(months("2023-01","2025-01"))[::3]+["2025-01","2025-04"]
    for m,next_m in zip(starts,starts[1:]):
        start,stop = stamp(m+"-01"),stamp(next_m+"-01")
        n = cutoff(t,start)
        cut,c,means = training(y,residual,n)
        test = (t>=start)&(t<stop)
        if start==LEFT:
            path = BASE/f"model-{m}.txt"
            check(digest(path)==read("models.csv",BASE)[0]["sha"],"Changed model 68")
            model = lgb.Booster(model_file=str(path))
            np.testing.assert_allclose(predict(model,x[test],means),original()[:int(test.sum())],rtol=0,atol=1e-10)
            break
        train = lgb.Dataset(x[:n].reshape(-1,len(NAMES)),label=c.ravel(),
                            feature_name=list(NAMES),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,train,num_boost_round=80)
        path = OUT/f"model-{m}.txt"
        model.save_model(str(path))
        forecast = predict(lgb.Booster(model_file=str(path)),x[test],means)
        scores[test[eligible]] = forecast
        pos = forecast.max(2)>0
        rows.append([m,utc(t[n-1])[:10],n,c.size,cut,int(pos.sum()),int(pos.any(1).sum()),digest(path)])
        print(*rows[-1][:-1],flush=True)
        del train,model
    check(np.isfinite(scores).all() and before==source_files(),"Unfinished run")
    path = OUT/"earlier.npz"
    np.savez_compressed(path,t=t[eligible],scores=scores)
    save_csv(OUT/"earlier.csv","quarter last_fit days examples threshold_bp signals active_days sha",rows)
    atomic(OUT/"earlier.json",json.dumps(dict(scores=digest(path),verified_2025_q1=True,sources=before,
           params=CONFIG,version=lgb.__version__),indent=2))


if __name__=="__main__":
    main()
