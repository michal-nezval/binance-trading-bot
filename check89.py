"""Verify all saved predictors, input ordering, causality and original quote-only features."""
from pathlib import Path
import json
import numpy as np
from train89 import (OUT,SPEC,ASSETS,FIELDS,EXTRA,panel,folds,cutoff,WIDTH,DATES,DAY,digest,utc,atomic,
                     check,lower_priority)
from flow89 import trajectory,tether,circle
from verify40 import read


def main():
    import lightgbm as lgb
    lower_priority()
    t,x,y = panel()
    rows = read("models.csv",OUT)
    training = json.loads((OUT/"training.json").read_text())
    check(training["spec"]==SPEC and training["models"]==digest(OUT/"models.csv") and
          training["sha"]==digest(OUT/"predictions.npz"),"Changed evidence")
    checked = 0
    with np.load(OUT/"predictions.npz") as data:
        forecast = {arm:data[arm] for arm in WIDTH}
    for m,start,stop in folds():
        end = cutoff(t,start)
        mask = (t>=start)&(t<stop)
        z = x[mask]
        risk = np.maximum(.003,z[...,FIELDS.index("atr14")].astype(float))
        use = (DATES>=start)&(DATES<stop)
        for arm,width in WIDTH.items():
            increments = []
            for name in ("first","increment"):
                r, = [v for v in rows if (v["quarter"],v["arm"],v["label"])==(m,arm,name)]
                check(r["last_fit"]==utc(int(t[end-1]))[:10] and int(r["examples"])==y[:end,...,0].size,
                      "Training cutoff mismatch")
                path = OUT/f"{arm}-{m}-{name}.txt"
                check(digest(path)==r["sha"],"Changed model")
                model = lgb.Booster(model_file=str(path))
                check(model.feature_name()==list((FIELDS+EXTRA)[:width]),"Feature mismatch")
                values = model.predict(z[...,:width].reshape(-1,width),num_threads=3).reshape(risk.shape)
                increments.append(values*risk)
            net = np.stack((125*increments[0],125*increments[0]+875*increments[1]),axis=-1)
            np.testing.assert_array_equal(net,forecast[arm][use])
            checked += net.size
    # Rebuild pre-midnight, month-boundary and midday slices without any later records.
    cases = 0
    for m,prev in (("2025-01","2024-12"),("2025-10","2025-09"),("2026-11","2026-10")):
        from market import stamp
        begin = stamp(m+"-01")
        d = int(np.searchsorted(t,begin))
        streams = []
        for loader in (circle,tether):
            streams.append(np.stack([np.vstack((loader(a,prev)[-60:],loader(a,m)[:1440])) for a in ASSETS],axis=1))
        for i in (0,1,2,48,93):
            end = 60+15*i
            features = trajectory(*(stream[:end] for stream in streams),np.array([end]))
            np.testing.assert_array_equal(features[0],x[d,i,:,len(FIELDS):])
            cases += 1
    info = dict(models=len(rows),scores=checked,causal_slices=cases,code=digest(Path(__file__)),
                training=digest(OUT/"training.json"))
    atomic(OUT/"verified.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
