"""Pokus 143, vývoj podle PLAN143.md: Binance 2021-2024 proti verzi 97, Kraken 2022-04-22 až 2024-12-31 proti 97EU100C. Jediná varianta. Roky 2025 a 2026 se tu nepočítají."""
import sys; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m143","/tmp/claude-0/s/039803612003/scratchpad/lab/m120","/home/user/binance-trading-bot"]
import numpy as np,pandas as pd,lab95 as l,open109 as o,vyber as q,cross93 as x,pickle,signal143 as g,warnings; warnings.filterwarnings("ignore")
lab=l.Lab("dev"); idx=lab.p.index; ok=lab.ok[100]; s=pickle.loads((l.LAB/"spolecne97-dev.pkl").read_bytes())[0]; a,_=g.build(lab,s[100]); A,Z="2021-01-02","2024-12-31"
def coins(w,k,m):
    """Čistý výnos po mincích, stejný výpočet jako cross93.evaluate."""
    pr=lab.p.price(m.delay); r=np.zeros_like(pr); r[:-1]=pr[1:]/pr[:-1]-1; r=np.where(np.isfinite(r),r,0); pnl=w*r; drift=np.vstack([np.zeros((1,w.shape[1])),w[:-1]*(1+r[:-1])])/(1+np.concatenate([[0],pnl[:-1].sum(1)]))[:,None]; return (pnl-w*lab.p.next-np.abs(w-drift)*(m.fee+m.slip))[k]
P=pd.DataFrame(lab.p.price(0),idx,lab.p.names)
for h in(1,7,30):
    y=(P.shift(-h)/P-1).where(ok&np.isfinite(a)); c=pd.DataFrame(a,idx,lab.p.names).where(y.notna()).rank(axis=1).corrwith(y.rank(axis=1),axis=1)[A:pd.Timestamp("2024-12-30")-pd.Timedelta(days=h)]; print(f"přesnost {h} d {c.mean():+.4f} t {c.mean()/c.std()*(c.count()/h)**.5:+.1f} roky {c.groupby(c.index.year).mean().round(4).to_dict()}")
wb,wn=lab.weights(s),lab.weights(o.mix(lab,s,a)); T={}
for m in x.MARKETS:
    e,f=x.evaluate(lab.p,wn,m,A),x.evaluate(lab.p,wb,m,A); assert str(e.index[-1])<"2025"; r=l.compare(e.net,f.net); T[m.label]=r; k=(idx>=e.index[0])&(idx<=e.index[-1]); u,v=coins(wn,k,m),coins(wb,k,m); assert np.allclose(u.sum(1),e.net) and np.allclose(v.sum(1),f.net)
    d=pd.Series((u*(f.net.std()/e.net.std())-v).sum(0)/len(e)*36500,lab.p.names).sort_values(ascending=False); T[m.label]["bez3"]=d.sum()-d.head(3).sum(); print("BINANCE",m.label,"97:",q.stats(f)); print("   nové:",q.stats(e)); print("  ",q.compare(e,f)); print("   mince",d.head(5).round(2).to_dict(),"nejmíň",d.tail(5).round(2).to_dict(),f"bez tří nejlepších {T[m.label]['bez3']:+.2f} z {d.sum():+.2f} % ročně")
n,w_=T["normal"],T["worse"]; yr=[bool(n[f"r{z}"]>0) for z in(2021,2022,2023,2024)]
C={"rozdíl aspoň +1,5 %":bool(n["rozdil"]>=.015),"aspoň 3 roky ze 4 kladné":sum(yr)>=3,"kladný při horších nákladech":bool(w_["rozdil"]>0),"kladný bez tří nejlepších mincí":bool(n["bez3"]>0),"náhoda pod 5 %":bool(n["nahoda"]<.05)}; print("PODMÍNKY BINANCE",C,"PROŠEL" if all(C.values()) else "NEPROŠEL")
d=q.load(); row=idx.get_indexer(d["index"]); col=[lab.p.names.index(c) if c in lab.p.names else -1 for c in d["names"]]; full=np.full((len(row),len(col)),np.nan); r_=row>=0; full[r_]=a[row[r_]][:,col]; full[:,np.array(col)<0]=np.nan
use=q.allowed(d); base=q.neutral_w(d,use); t={}
for c,b in d["s"].items(): z=d["ok"][c]; rk=lambda v:x.rank(np.where(z,v,np.nan),z); t[c]=rk(.75*b+.25*rk(x.rank(full,z)))
w=q.neutral_w(d|dict(s=t),use); A,Z="2022-04-22","2024-12-31"; k=(d["index"]>=A)&(d["index"]<=Z); inb=np.any([z&use for z in d["ok"].values()],0)[k]; print("KRAKEN mincí v koši",inb.sum(1).mean().round(1),"z toho s údajem",(inb&np.isfinite(full[k])).sum(1).mean().round(1))
for c in(1,1.5): f,e=q.account(d,base,c)[A:Z],q.account(d,w,c)[A:Z]; print(f"KRAKEN x{c} dnes {q.stats(f)}\n          nové {q.stats(e)}\n          {q.compare(e,f)}\n          {q.bycoin(d,w,base,A,Z)}")
np.savez_compressed(g.H/"vahy-dev.npz",wn=wn.astype("f4"),wb=wb.astype("f4"),kn=w.astype("f4"),kb=base.astype("f4"))
