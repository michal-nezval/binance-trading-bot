"""Pokus 143, signál podle PLAN143.md a volby.txt. Jen data, pokrytí a očištění, žádné výnosy nového signálu.
Hodnota kalendářního dne X je celá známá v řádku X+1, s dvoudenní rezervou platí od řádku X+3."""
import sys,json; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,pandas as pd,lab95 as l,nova109 as n,pickle,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
from burzy109 import OTHER
H=Path(__file__).parent; LAG,WINDOW,NEED,MIN=2,7,5,15
MORE={"AVAX":"avaxc","SHIB":"shib_eth","MATIC":"matic_eth","POL":"pol_eth"}; DROP={"ICX","QTUM","VET","ZIL","LRC","KNC","GAS"}
def table(name="mvrv.json",kind="CapMVRVCur"):
    x=json.loads((H/"data"/name).read_text())[kind]; t={a.upper():v for a,v in x.items() if "_" not in a and a!="avaxc"}|{c:x[a] for c,a in MORE.items()}; return {c:v for c,v in t.items() if c not in DROP}
def frame(lab,x,lag=LAG):
    pick={c:{d:v for k in(OTHER.get(c),c) if k and x.get(k) for d,v in x[k].items()} for c in lab.p.names if c not in DROP}
    return n.frame(lab,pick,lag).where(lambda q:q>0)
def raw(lab,x): return -np.log(frame(lab,x)).rolling(WINDOW,min_periods=NEED).mean()
def known(lab,score):
    c=np.log(pd.DataFrame(lab.p.close)); return [score,c.diff(7).to_numpy(),c.diff(30).to_numpy(),np.log(np.asarray(lab.p.liquid,float)+1)]
def clean(lab,a,score):
    """Zbytek pořadí po odečtení skóre 97, výnosu za 7 a 30 dní a obratu (30denní medián). Méně než 15 mincí s údajem = den bez signálu."""
    z_=known(lab,score); ok=lab.ok[100]; out=np.full(ok.shape,np.nan); rk=lambda v:(pd.Series(v).rank().to_numpy()-.5)/len(v)-.5
    for i in range(len(a)):
        k=ok[i]&np.isfinite(a[i])
        if k.sum()<MIN: continue
        k&=np.isfinite([z[i] for z in z_]).all(0); Z=np.column_stack([np.ones(k.sum())]+[rk(z[i,k]) for z in z_]); y=rk(a[i,k]); out[i,k]=y-Z@np.linalg.lstsq(Z,y,rcond=None)[0]
    return out
def build(lab,score,x=None): r=raw(lab,x or table()).to_numpy(); return clean(lab,r,score),r
if __name__=="__main__":
    lab=l.Lab("dev"); I=lab.p.index; N=lab.p.names; ok=lab.ok[100]; s=pickle.loads((l.LAB/"spolecne97-dev.pkl").read_bytes())[0]; a,r=build(lab,s[100]); w=(I>="2021-01-01")&(I<"2025"); Y=I[w].year; has=np.isfinite(r)&ok
    g=lambda v:pd.Series(v[w]).groupby(Y); c=has.sum(1); liq=np.nan_to_num(np.asarray(lab.p.liquid,float)); e=np.abs(lab.weights(s))
    print("velikosti košů",list(lab.ok)); print("POKRYTÍ KOŠE 100 PO LETECH\n",pd.DataFrame({"mincí v koši":g(ok.sum(1)).mean(),"s údajem":g(c).mean(),"nejmíň":g(c).min(),"nejvíc":g(c).max(),"dní pod 15":g(c<MIN).sum(),"po očištění":g(np.isfinite(a).sum(1)).mean(),"podíl obratu %":g((liq*has).sum(1)/(liq*ok).sum(1)*100).mean(),"podíl vah účtu 97 %":g((e*has).sum(1)/e.sum(1)*100).mean()}).round(1).T.to_string())
    for y in(2021,2022,2023,2024): m=(I.year==y); d=pd.Series(has[m].sum(0),N); print(y,"mince s údajem aspoň 30 dní v koši:",sorted(d.index[d>=30]))
    d=pd.Series((ok&~has)[w].sum(0),N).sort_values(ascending=False); print("největší mince bez údaje (dní v koši):",d.head(25).to_dict())
    np.savez_compressed(H/"signal-dev.npz",a=a,raw=r)
