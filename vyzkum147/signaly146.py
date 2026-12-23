"""Pokus 146: signály podle PLAN146.md, vlastní zápis. label = dev | full. Řádek panelu D = konec dne, hodina h sítě je svíčka otevřená v START+h; posledních 24 svíček dne D končí v D 00:00."""
import sys,pickle; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,pandas as pd,lab95 as l,nova109 as n,open109 as o,cross93 as x,neutral94 as v,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
H=Path(__file__).parent; START=pd.Timestamp("2020-06-01")
def hours(lab):
    """Hodinové logaritmické výnosy bez průměru koše 100, tvar (den, 24, mince), a řádek panelu, kterým den končí."""
    f=l.LAB/("bars-dev.npy" if lab.label=="dev" else "bars-full-wide.npy"); B=np.load(f,mmap_mode="r"); N=len(lab.p.names); c=pd.DataFrame(np.asarray(B[:,:N,3],float)).ffill(limit=3).to_numpy()
    r=np.vstack([np.full((1,N),np.nan),np.log(c[1:]/c[:-1])]); nd=len(r)//24; r=r[:nd*24].reshape(nd,24,N); row=lab.p.index.get_indexer(START+pd.to_timedelta(np.arange(1,nd+1),"D")); assert (row>=0).all()
    ok=lab.ok[100]; member=ok[np.clip(row-1,0,None)]                  # koš známý na začátku dne
    m=np.nanmean(np.where(member[:,None],r,np.nan),2,keepdims=True); return r-m,row
def put(lab,a,row): z=np.full(lab.ok[100].shape,np.nan); z[row]=a; return z
def pct(a): return (pd.Series(a).rank().to_numpy()-.5)/len(a)-.5
def residual(ok,a,known,least=15):
    out=np.full(ok.shape,np.nan)
    for i in range(len(a)):
        k=ok[i]&np.isfinite(a[i])&np.isfinite([z[i] for z in known]).all(0)
        if k.sum()<least: continue
        Z=np.column_stack([np.ones(k.sum())]+[pct(z[i,k]) for z in known]); y=pct(a[i,k]); out[i,k]=y-Z@np.linalg.lstsq(Z,y,rcond=None)[0]
    return out
def session(lab,s97):
    """Dvě definice amerických hodin."""
    e,row=hours(lab); day=START+pd.to_timedelta(np.arange(len(e)),"D"); work=(day.dayofweek<5)[:,None]; e=np.nan_to_num(np.clip(e,-.5,.5)); hh=np.arange(24)[None]; roll=lambda a,w=14:pd.DataFrame(a).rolling(w,min_periods=w).sum().to_numpy()
    us=(work&(hh>=14)&(hh<=20))[...,None]; a=put(lab,roll((e*us).sum(1)),row)/lab.sigma; first=n.clean(lab,a)
    wide=(work&(hh>=12))[...,None]; f=5/14; A,B=roll((e*wide).sum(1)),roll((e*~wide).sum(1)); b=put(lab,A/np.sqrt(f)-B/np.sqrt(1-f),row)/lab.sigma
    p=np.log(pd.DataFrame(lab.p.close)); known=[s97[100],p.diff(7).to_numpy()/lab.sigma,p.diff(30).to_numpy()/lab.sigma,lab.sigma,np.asarray(lab.p.liquid,float)]; return first,residual(lab.ok[100],b,known)
def salience(lab,windows=(20,30,60)):
    ok=lab.ok[100]; p=np.log(pd.DataFrame(lab.p.close)); r=p.diff().to_numpy(); member=np.vstack([ok[:1],ok[:-1]]); m=np.nanmean(np.where(member,r,np.nan),1,keepdims=True); s=np.abs(r-m)/(np.abs(r)+np.abs(m)+.1); T=len(r); out=[]
    from numpy.lib.stride_tricks import sliding_window_view as win
    first=int(np.searchsorted(lab.p.index,pd.Timestamp("2020-06-01")))
    for w in windows:
        a=np.full(ok.shape,np.nan)
        for j in np.flatnonzero(ok[first:].any(0)):
            R,S=win(r[:,j],w),win(s[:,j],w); good=np.isfinite(R)&np.isfinite(S); cnt=good.sum(1); q=np.where(good,S,-np.inf); rank=(-q).argsort(1,kind="stable").argsort(1,kind="stable")+1; W=np.where(good,.7**rank,0); W/=np.where(W.sum(1,keepdims=True)>0,W.sum(1,keepdims=True),1); R0=np.where(good,R,0)
            a[w-1:,j]=np.where(cnt>=np.ceil(w*2/3),(W*R0).sum(1)-R0.sum(1)/np.maximum(cnt,1),np.nan)
        out.append(pd.DataFrame(np.where(ok,-a,np.nan)).rank(axis=1,pct=True).to_numpy())
    return n.clean(lab,np.where(np.isfinite(out).all(0),np.mean(out,0),np.nan))
def unit(ok,a): return x.rank(np.where(ok,a,np.nan),ok)
def mean_rank(ok,parts):
    """Průměr pořadí v koši 100, chybějící údaj je neutrální nula."""
    return np.where(ok,np.mean([np.nan_to_num(unit(ok,a)) for a in parts],0),np.nan)
def core(ok,F,L,share): return {c:unit(ok[c],(1-share)*F[c]+share*L[c]) for c in ok}
def mixed(lab,s,a,share=.25):
    keep,lab.s=lab.s,s
    try: return lab.mix(a,share)
    finally: lab.s=keep
