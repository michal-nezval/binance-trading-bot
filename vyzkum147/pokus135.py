import sys; sys.path[:0]=["/home/user/binance-trading-bot","/tmp/claude-0/s/039803612003/scratchpad/lab/m133"]
import numpy as np,pandas as pd,lab95 as l,pickle,vstupy as f,inspect,warnings; warnings.filterwarnings("ignore")
import builtins
lab=l.Lab("full"); N=len(lab.p.names); B=np.load(l.LAB/"bars-full-wide.npy",mmap_mode="r"); print("dny",lab.p.index[0].date(),lab.p.index[-1].date(),"mince",N,"hodiny",B.shape,flush=True)
c=pd.DataFrame(np.asarray(B[:,:N,3],float)).ffill(limit=3).to_numpy(); q=np.nan_to_num(np.asarray(B[:,:N,5],float)); r=np.vstack([np.full((1,N),np.nan),np.log(c[1:]/c[:-1])]); r[np.abs(r)>1]=np.nan; lq=np.log(np.where(q>0,q,np.nan)); raw=(r,np.vstack([np.full((1,N),np.nan),lq[1:]-lq[:-1]])); del c,q,lq
a=f.blocks(lab,raw,0)["7 cena a objem"]
i=[lab.p.index.get_loc(pd.Timestamp(x)) for x in("2023-05-05","2025-03-01","2026-08-15")]; h=[int((lab.p.index[k]-pd.Timestamp("2020-06-01"))/pd.Timedelta(hours=1)) for k in i]
print("zarovnání: close hodiny před rozhodnutím proti dennímu close",[float(np.nanmax(np.abs(np.asarray(B[x-1,:N,3],float)[lab.ok[100][k]]/lab.p.close[k][lab.ok[100][k]]-1))) for x,k in zip(h,i)])
dev=l.Lab("dev"); z=np.load("/tmp/claude-0/s/039803612003/scratchpad/lab/m132/signaly.npz")["7 cena a objem"]; col=[lab.p.names.index(n) for n in dev.p.names if n in lab.p.names]; dc=[j for j,n in enumerate(dev.p.names) if n in lab.p.names]; rw=lab.p.index.get_indexer(dev.p.index); k=(dev.p.index>="2021-01-01")&(rw>=0); print("shoda signálu s vývojem",float(np.nanmax(np.abs(a[rw[k]][:,col]-z[k][:,dc]))))
s97=pickle.loads((l.LAB/"spolecne97-full.pkl").read_bytes())[0]; s94=lab.s
def mix(s): lab.s=s; o=lab.mix(a); lab.s=s94; return o
src=inspect.signature(lab.measure); print("measure",src)
def table(w,b,x,y):
    import cross93 as X
    out=[]
    for m in l.MARKETS if hasattr(l,"MARKETS") else [X.NORMAL]: pass
    return None
np.savez_compressed("/tmp/claude-0/s/039803612003/scratchpad/lab/m135/vahy.npz",w97=lab.weights(s97),w97p=lab.weights(mix(s97)),w94=lab.weights(s94),w94p=lab.weights(mix(s94))); print("váhy uloženy")
