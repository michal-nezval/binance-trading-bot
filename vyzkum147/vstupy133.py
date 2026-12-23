"""Pět vlastností pokusu 132 pro libovolnou fázi dne. blocks(label, faze) -> {jméno: (dny, mince)}, řádek = rozhodnutí v index[d] + faze hodin."""
import sys; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,pandas as pd,lab95 as l,warnings; warnings.filterwarnings("ignore")
ST=pd.Timestamp("2020-06-01")
def load(lab):
    B=np.load(l.LAB/f"bars-{lab.label}.npy",mmap_mode="r"); N=len(lab.p.names); c=pd.DataFrame(np.asarray(B[:,:N,3],float)).ffill(limit=3).to_numpy(); q=np.nan_to_num(np.asarray(B[:,:N,5],float))
    r=np.vstack([np.full((1,N),np.nan),np.log(c[1:]/c[:-1])]); r[np.abs(r)>1]=np.nan; lq=np.log(np.where(q>0,q,np.nan)); return r,np.vstack([np.full((1,N),np.nan),lq[1:]-lq[:-1]])
def blocks(lab,raw,o):
    r,dq=raw; N=r.shape[1]; nd=(len(r)-o)//24; cut=lambda a:a[o:o+nd*24].reshape(nd,24,N); H,V=cut(r),cut(dq); idx=lab.p.index; days=pd.date_range(ST,periods=nd,freq="D"); prev=lab.ok[100][idx.get_indexer(days)]      # koš známý o půlnoci před začátkem bloku
    row=idx.get_indexer(days+pd.Timedelta(days=1)); keep=row>=0; mk=np.nanmean(np.where(prev[:,None],H,np.nan),2); R=H-mk[...,None]; fin=np.isfinite(H); s=lambda a:np.nansum(a,1); roll=lambda a,w,need:pd.DataFrame(a).rolling(w,min_periods=need).sum().to_numpy(); out={}
    def put(a): z=np.full((len(idx),N),np.nan); z[row[keep]]=a[keep]; return z
    n7=roll(fin.sum(1).astype(float),7,5); m1,m2,m3=(roll(s(H**k),7,5)/n7 for k in(1,2,3)); out["1 sikmost"]=put(-(m3-3*m1*m2+2*m1**3)/(m2-m1**2)**1.5)
    rel=np.where(fin.any(1),s(R),np.nan); f=pd.DataFrame(rel); out["4 den v tydnu"]=put(np.nanmean(np.stack([f.shift(7*k-1).to_numpy() for k in range(1,9)]),0)*np.where(np.isfinite(f.shift(34)),1,np.nan)); out["5 plynulost"]=put(roll(s(np.sign(R)),30,20)/roll(fin.sum(1).astype(float),30,20))
    both=np.isfinite(V)&fin; x,y=np.where(both,H,np.nan),np.where(both,V,np.nan); w=lambda a:roll(s(a),7,5); k=w(both.astype(float)); out["7 cena a objem"]=put(-(w(x*y)/k-w(x)*w(y)/k**2)/np.sqrt((w(x*x)/k-(w(x)/k)**2)*(w(y*y)/k-(w(y)/k)**2)))
    b=np.nan_to_num(np.where(keep[:,None],lab.beta[np.clip(row,0,None)],1),nan=1); g=pd.DataFrame(np.where(np.isfinite(rel),s(H)-b*s(mk)[:,None],np.nan)).shift(1).rolling(27,min_periods=20); out["8 vlastni sila"]=put((g.mean()/g.std()).to_numpy()); return out
