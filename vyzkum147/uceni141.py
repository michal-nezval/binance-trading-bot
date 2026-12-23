"""Pokus 141: 30 modelů verze 97, každý na pevné náhodné polovině vlastností. python uceni.py [odzadu]
Jeden model = naučená polovina verze 97 (výhledy 1, 3 a 7 dní) na 10 z 21 vstupů, výběr default_rng(semínko 1..30), stejný pro všechna čtvrtletí i výhledy.
random_state zůstává 93 u všech, takže LightGBM vybírá pro všech 30 modelů stejné řádky. Kvůli času 100 stromů místo 150 (u všech stejně). Ukládá po čtvrtletích."""
import sys,time,os; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,lightgbm as lgb,modely108 as t,neutral94 as v,spolecne97 as sp
from pathlib import Path
H=Path(__file__).parent; TREES=100; r=t.rows(); ph,ba,ti=(np.asarray(r[k]) for k in("phase","basket","time")); Z=np.asarray(r["z"]); Y=np.asarray(r["y"])
SUB=np.stack([np.sort(np.random.default_rng(s).choice(Z.shape[1],Z.shape[1]//2,replace=False)) for s in range(1,31)])
def claim(f):
    if f.exists():
        try: os.kill(int(f.read_text()),0); return False
        except (ProcessLookupError,ValueError): f.unlink()
    try: h=os.open(f,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: return False
    os.write(h,str(os.getpid()).encode()); os.close(h); return True
Q=t.cuts(months=3)
for start,stop in (Q[::-1] if "odzadu" in sys.argv else Q):
    out=H/f"pred-{start:%Y-%m}.npz"
    if out.exists() or not claim(H/f"beru-{start:%Y-%m}"): continue
    at=t.today(r,start,stop); P=np.full((30,3,len(at)),np.nan,np.float32); a=time.time()
    for i,hold in enumerate(t.HOLDS):
        k=np.concatenate([np.flatnonzero((ph==h)&(ba==c)&(ti<=t.hours(start)-24*(hold+1))) for h in sp.PHASES for c in v.COUNTS]); zk,yk,za=Z[k],Y[k,i],Z[at]
        for m,sub in enumerate(SUB):
            g=lgb.LGBMRegressor(n_estimators=TREES,learning_rate=.03,num_leaves=15,min_child_samples=500*sp.TIMES,subsample=.7,subsample_freq=1,colsample_bytree=.6,reg_lambda=10*sp.TIMES,n_jobs=1,random_state=93,verbose=-1).fit(zk[:,sub],yk).booster_
            P[m,i]=g.predict(za[:,sub],num_threads=1)
    np.savez_compressed(H/"tmp-{}.npz".format(os.getpid()),P=P,at=at,SUB=SUB); os.replace(H/"tmp-{}.npz".format(os.getpid()),out); print(time.strftime("%T"),f"{start:%Y-%m}",len(k),"řádků",round(time.time()-a),"s",flush=True)
print("konec",flush=True)
