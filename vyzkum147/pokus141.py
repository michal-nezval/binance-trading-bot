"""Pokus 141, vývoj 2021 až 2024. python mereni.py zaklad = jen kontrola základu a zarovnání, bez argumentu celé měření."""
import sys; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m120","/home/user/binance-trading-bot"]
import numpy as np,pandas as pd,pickle,lab95 as l,modely108 as t,neutral94 as v,cross93 as x,vyber as q,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
H=Path(__file__).parent; lab=l.Lab("dev"); idx=lab.p.index; s97,ok97=pickle.loads((l.LAB/"spolecne97-dev.pkl").read_bytes()); wb=lab.weights(s97)
A,Z="2022-04-22","2024-12-31"; d=q.load(); use=q.allowed(d); base=q.neutral_w(d,use)
print("ZÁKLAD 97 Binance 2021-2024:",{m.label:round(x.stats(x.evaluate(lab.p,wb,m,"2021-01-02"))["cagr"]*100,2) for m in x.MARKETS},"| poslední den",x.evaluate(lab.p,wb,x.NORMAL,"2021-01-02").index[-1]); print("ZÁKLAD 97EU100C Kraken:",q.stats(q.account(d,base,1)[A:Z]))
r=t.rows()
if sys.argv[1:]==["zaklad"]:
    B=np.load(l.LAB/"bars-dev.npy",mmap_mode="r"); st=pd.Timestamp("2020-06-01")            # hodinové svíčky: 3 = close, 4 = množství, 5 = obrat
    for a,day in(("BTC","2021-03-05"),("SOL","2022-07-01"),("LINK","2023-11-11"),("ADA","2024-12-01")):
        i,j=idx.get_loc(pd.Timestamp(day)),lab.p.names.index(a); h=int((idx[i]-st)/pd.Timedelta(hours=1)); print(a,idx[i],"close hodiny končící v popisku",float(B[h-1,j,3]),"p.close",float(lab.p.close[i,j]),"| VWAP první hodiny po popisku",round(float(B[h,j,5]/B[h,j,4]),6),"price(0)",round(float(lab.p.price(0)[i,j]),6))
    k=np.asarray(r["phase"])==0; tm=pd.to_datetime(np.asarray(r["time"])[k],unit="h"); print("řádky učebnice fáze 0: čas == popisek panelu",bool((tm==idx[np.asarray(r["day"])[k]]).all()))
    n=[ (np.asarray(r["phase"])==0)&(np.asarray(r["basket"])==c) for c in v.COUNTS]; print("koše učebnice == lab.ok",[bool((lambda m:(m==lab.ok[c]).all())(np.isin(np.arange(lab.ok[c].size).reshape(lab.ok[c].shape),np.ravel_multi_index((np.asarray(r["day"])[k_],np.asarray(r["coin"])[k_]),lab.ok[c].shape)))) for c,k_ in zip(v.COUNTS,n)])
    mine=t.score(lab,t.ranked(lab,"stromy97")); i=(idx>="2021-01-01")&(idx<"2025-01-01"); print("skóre z učebnice proti verzi 97, největší odchylka",{c:float(np.abs(mine[c][i]-s97[c][i]).max()) for c in s97}); sys.exit()
# 1) pořadí mince v každém z 30 modelů (průměr pořadí výhledů 1, 3 a 7 dní jako ve verzi 97), v každém koši zvlášť
F=[np.load(H/f"pred-{a:%Y-%m}.npz") for a,_ in t.cuts(months=3)]; at=np.concatenate([f["at"] for f in F]); P=np.concatenate([f["P"] for f in F],2); assert np.isfinite(P).all() and P.shape[:2]==(30,3); print("předpovědi",P.shape)
f=H/"poradi.npz"; R={c:np.full((30,)+lab.ok[c].shape,np.nan,np.float32) for c in v.COUNTS}
for m in range(30):
    parts=[]
    for i in range(3): b=t.blank(lab); t.put(b,r,at,P[m,i]); parts.append({c:x.rank(b[c],lab.ok[c]) for c in v.COUNTS})
    for c in v.COUNTS: R[c][m]=np.where(lab.ok[c],x.rank(np.where(lab.ok[c],np.mean([p[c] for p in parts],0),np.nan),lab.ok[c]),np.nan)
span=(idx>="2021-01-01")&(idx<"2025-01-01"); D,SM={},{}
for c in v.COUNTS: e=R[c].std(0); e[~span]=np.nan; D[c]=e; SM[c]=pd.DataFrame(e).rolling(5,min_periods=1).mean().to_numpy(); SM[c]=np.where(lab.ok[c],SM[c],np.nan)
np.savez_compressed(H/"neshoda.npz",**{str(c):a.astype("f4") for c,a in SM.items()}); sigma=lab.p.sigma()
# 2) přehled signálu: souvislost s kolísáním a přesnost
ok=lab.ok[100]; rk=lambda a:pd.DataFrame(np.where(ok&span[:,None],a,np.nan),idx).rank(axis=1,pct=True); sr,vr=rk(SM[100]),rk(sigma); print("neshoda: průměrná směrodatná odchylka pořadí",round(float(np.nanmean(D[100])),4),"| souvislost pořadí neshody s kolísáním",round(sr.corrwith(vr,axis=1).mean(),3),"se skóre 97",round(sr.corrwith(rk(s97[100]),axis=1).mean(),3),"s |skóre 97|",round(sr.corrwith(rk(np.abs(s97[100])),axis=1).mean(),3),"den na den",round(sr.corrwith(sr.shift(1),axis=1).mean(),3))
ens=x.rank(np.where(ok,np.nanmean(R[100],0),np.nan),ok); print("souvislost průměru 30 modelů s naučenou půlkou 97",round(rk(ens).corrwith(rk(t.ranked(lab,"stromy97")[100]),axis=1).mean(),3)); pr=lab.p.price(0)
for h in(1,3,7):
    y=np.full_like(pr,np.nan); y[:-h]=pr[h:]/pr[:-h]-1; yr=rk(y); line=[]
    for n,a in(("−neshoda",-sr),("−kolísání",-vr)): c=a.corrwith(yr,axis=1)["2021-01-05":"2024-12-22"]; line.append(f"{n} {c.mean():+.4f} t {c.mean()/c.std()*(len(c)/h)**.5:+.1f} {c.groupby(c.index.year).mean().round(3).to_dict()}")
    print(f"přesnost {h} d:"," | ".join(line))
# 3) skóre a peníze
def mix(s,a,oks): return {c:(lambda n:n(.75*s[c]+.25*n(x.rank(a[c],oks[c]))))(lambda b,c=c:x.rank(np.where(oks[c],b,np.nan),oks[c])) for c in s}
sig={"neshoda":{c:-SM[c] for c in v.COUNTS},"kontrola kolísání":{c:-sigma for c in v.COUNTS}}; res={}; W={}
pd.set_option("display.width",250),pd.set_option("display.max_columns",40)
for n,a in sig.items():
    W[n]=lab.weights(mix(s97,a,lab.ok)); y=pd.DataFrame(lab.measure(W[n],wb)).set_index("market"); res[n]=y; print(f"\nBINANCE 2021-2024 {n} proti 97\n"+y[["rocne","sharpe","sharpe94","dd","dd94","obrat","beta","rozdil","nahoda","r2021","r2022","r2023","r2024","korelace"]].rename(columns=dict(sharpe94="sharpe97",dd94="dd97")).round(4).to_string())
np.savez_compressed(H/"vahy.npz",**{k.split()[0]:w.astype("f4") for k,w in W.items()},zaklad=wb.astype("f4"))
for m in x.MARKETS: e,g=(x.evaluate(lab.p,W[k],m,"2021-01-02") for k in sig); u=l.compare(e.net,g.net); print("neshoda proti kontrole",m.label,{k:round(float(b),4) for k,b in u.items()})
g,c=res["neshoda"],res["kontrola kolísání"]; T={"rozdíl aspoň +1,5 %":g.rozdil.normal>=.015,"kladný při horších nákladech":g.rozdil.worse>0,"lepší než kontrola":g.rozdil.normal>c.rozdil.normal,"náhoda pod 10 %":g.nahoda.normal<.10}; print("\nPODMÍNKY",{k:bool(b) for k,b in T.items()},"=>","PROŠLO" if all(T.values()) else "NEPROŠLO")
# 4) Kraken 97EU100C pro přehled, jen do konce roku 2024
row=idx.get_indexer(d["index"]); col=np.array([lab.p.names.index(a) if a in lab.p.names else -1 for a in d["names"]]); k=row>=0
def move(a): z=np.full((len(row),len(col)),np.nan); z[k]=a[row[k]][:,col]; z[:,col<0]=np.nan; return z
print("koše Krakenu a vývoje se liší v",{c:int((np.nan_to_num(move(lab.ok[c].astype(float)))[k]!=d["ok"][c][k]).sum()) for c in v.COUNTS},"políčkách")
for n,a in sig.items():
    w=q.neutral_w(d|dict(s=mix(d["s"],{c:move(b) for c,b in a.items()},d["ok"])),use)
    for tm in(1,1.5): f,e=q.account(d,base,tm)[A:Z],q.account(d,w,tm)[A:Z]; print(f"KRAKEN x{tm} {n}\n   dnes {q.stats(f)}\n   nově {q.stats(e)}\n   {q.compare(e,f)}")
