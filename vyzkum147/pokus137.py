"""Pokus 137, krok 1: výnos krátké pozice před uvolněním. Řádek je označený koncem dne a obchoduje se hned po něm, držení tedy řádky U-7 až U-1."""
import sys, hashlib; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np, pandas as pd, lab95 as l, cross93 as x
from pathlib import Path
H=Path(__file__).parent; assert hashlib.sha256((H/"udalosti.csv").read_bytes()).hexdigest()=="9ba7ee101c9c953f0794c11c4319fde222028ebf8118503b27471343f61e1ea0"
lab=l.Lab("full"); p=lab.p; P=p.price(x.NORMAL.delay); R=np.zeros_like(P); R[:-1]=P[1:]/P[:-1]-1; R=np.where(np.isfinite(R),R,0)
ok=lab.ok[60]; n=np.maximum(ok.sum(1),1); basket=(R*ok).sum(1)/n; bfund=(p.next*ok).sum(1)/n; pos={c:j for j,c in enumerate(p.names)}; day0=p.index[0]
def short(j,s,k=7):
    b=np.nan_to_num(lab.beta[s,j],nan=1.0); i=slice(s,s+k); return float((-R[i,j]+p.next[i,j]+b*(basket[i]-bfund[i])).sum())-.004
E=pd.read_csv(H/"udalosti.csv",parse_dates=["unlock"]); alle=E.groupby("coin").unlock.apply(list).to_dict(); d=E[E.ok].copy()
def row(e,shift=0):
    j=pos[e.coin]; u=(e.unlock-day0).days; c=[]
    for v in range(u-90,u+91):
        if min(abs(v-(q-day0).days) for q in alle[e.coin])>=20 and v-7>=0 and v<len(P)-2 and lab.ok[100][v-7,j]: c.append(short(j,v-7))
    return short(j,u-7+shift),np.mean(c) if len(c)>10 else np.nan,lab.base[u-7,j],len(c)
def cluster(v,m):
    v=np.asarray(v,float); g=pd.Series(v-v.mean()).groupby(np.asarray(m)).sum(); G=len(g); se=np.sqrt((g**2).sum()*G/(G-1))/len(v)
    from scipy import stats; t=v.mean()/se; return v.mean(),t,float(stats.t.sf(t,G-1)),G
def show(name,q):
    a=cluster(q.net,q.month); k=q.dropna(subset=["ctrl"]); c=cluster(k.net-k.ctrl,k.month) if len(k)>3 else (np.nan,)*4
    print(f"{name:22s} n {len(q):3d} průměr {a[0]*100:+.2f} % (t {a[1]:.2f}, náhoda {a[2]:.3f}, měsíců {a[3]}) medián {q.net.median()*100:+.2f} ziskových {(q.net>0).mean():.0%} odchylka {q.net.std()*100:.1f} nejhorší {q.net.min()*100:+.1f} | proti jiným dnům {c[0]*100:+.2f} (t {c[1]:.2f}, náhoda {c[2]:.3f}) | bez 3 nejlepších {q.net.sort_values()[:-3].mean()*100:+.2f} | každá mince jednou {q.groupby('coin').net.mean().mean()*100:+.2f} | váha 94 před vstupem {q.w0.mean()*100:+.2f} %")
if __name__=="__main__":
    use=["A","B"] if "--p" not in sys.argv else ["A","B","S","P"]
    d=d[d.cast.isin(use)]; d[["net","ctrl","w0","nc"]]=[row(e) for e in d.itertuples()]; d["month"]=d.unlock.dt.to_period("M").astype(str)
    pd.set_option("display.width",200); print(d[["coin","unlock","frac","cast","net","ctrl","w0","nc"]].round(4).to_string())
    show("A+B",d[d.cast.isin(["A","B"])]); show("A",d[d.cast=="A"]); show("B",d[d.cast=="B"])
    for s in(-3,-2,-1,1,2,3): print("posun",s,round(np.mean([row(e,s)[0] for e in d[d.cast.isin(['A','B'])].itertuples()])*100,2),end=" | ")
