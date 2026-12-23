"""Pokus 146: obě poloviny skóre verze 97 zvlášť pro roky 2025 a 2026 (rozběh od října 2024). Stejné učení jako spolecne97.scores, jen úsporné na paměť. Žádné výnosy účtu."""
import sys,pickle,gc,time; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,pandas as pd,lab95 as l,spolecne97 as s97,cross93 as x,neutral94 as v,lightgbm as lgb
from pathlib import Path
H=Path(__file__).parent; lab=l.Lab("full"); names=lab.p.names; ok0={c:lab.ok[c].copy() for c in v.COUNTS}; rows,home=[],None; t0=time.time()
for hour in s97.PHASES:
    p=s97.Phase("full",hour,names); a=s97.table(p,v.COUNTS); part=[]
    for c in v.COUNTS:
        q=a[c]; k=q["ok"]; d=np.broadcast_to(np.arange(len(k))[:,None],k.shape)[k].astype(np.int32); part.append((d,q["z"][k].astype(np.float32),{h:q["y"][h][k].astype(np.float32) for h in s97.HOLDS}))
    if home is None:
        home={c:dict(ok=a[c]["ok"],fixed=a[c]["fixed"]) for c in v.COUNTS}; index0=p.index; assert all((home[c]["ok"]==ok0[c]).all() for c in v.COUNTS)
    rows.append((p.index,part)); del p,a; gc.collect(); print("fáze",hour,sum(len(q[0]) for q in part),round(time.time()-t0),flush=True)
cuts=list(pd.date_range("2024-10-01",index0[-1],freq="3MS"))+[index0[-1]+pd.Timedelta(days=1)]; out={(c,h):np.full(ok0[c].shape,np.nan,np.float32) for c in v.COUNTS for h in s97.HOLDS}
f=H/"pred-cast.pkl"; done=pickle.loads(f.read_bytes()) if f.exists() else {}
for start,stop in zip(cuts[:-1],cuts[1:]):
    for h in s97.HOLDS:
        key=(str(start.date()),h)
        if key not in done:
            tx,ty=[],[]
            for index,part in rows:
                last=np.flatnonzero(index<=start-pd.Timedelta(days=h+1))[-1]
                for d,z,y in part: k=d<=last; tx.append(z[k]); ty.append(y[h][k])
            X,Y=np.concatenate(tx),np.concatenate(ty); del tx,ty
            g=lgb.LGBMRegressor(n_estimators=150,learning_rate=.03,num_leaves=15,min_child_samples=500*s97.TIMES,subsample=.7,subsample_freq=1,colsample_bytree=.6,reg_lambda=10*s97.TIMES,n_jobs=3,random_state=93,verbose=-1).fit(X,Y).booster_; n=len(X); del X,Y; gc.collect(); res={}
            for c,(d,z,_) in zip(v.COUNTS,rows[0][1]):
                k=(d>=np.searchsorted(index0,start))&(d<np.searchsorted(index0,stop)); res[c]=g.predict(z[k],num_threads=3)
            done[key]=res; f.write_bytes(pickle.dumps(done)); print(key,n,round(time.time()-t0),flush=True)
        for c,(d,z,_) in zip(v.COUNTS,rows[0][1]):
            i0,i1=np.searchsorted(index0,start),np.searchsorted(index0,stop); m=np.zeros(ok0[c].shape,bool); m[i0:i1]=ok0[c][i0:i1]; out[c,h][m]=done[key][c]
L,F={},{}
for c in v.COUNTS:
    o=ok0[c]; n=lambda q:x.rank(np.where(o,q,np.nan),o); L[c]=n(np.mean([x.rank(out[c,h],o) for h in s97.HOLDS],0)); F[c]=home[c]["fixed"]
old=pickle.loads((l.LAB/"spolecne97-full.pkl").read_bytes())[0]; w=(index0>="2024-10-01")
for c in v.COUNTS:
    o=ok0[c]; mix=x.rank(np.where(o,F[c]+L[c],np.nan),o); d=np.abs(mix-old[c])[w]; print("koš",c,"největší odchylka od uloženého skóre 97",float(np.nanmax(d)),"průměr",float(np.nanmean(d)))
pickle.dump((F,L,index0),open(H/"pulky-full.pkl","wb")); print("KONEC",round(time.time()-t0))
