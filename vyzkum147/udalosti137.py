"""Pokus 137, krok 0: události z kalendáře podle zveřejněného detektoru studie, vlastní zápis. Žádné ceny kolem událostí."""
import json, sys, collections, statistics, hashlib
from pathlib import Path
import numpy as np, pandas as pd
R=Path(__file__).parent/"data"; DAY=86400
sys.path.insert(0,"/home/user/binance-trading-bot"); import lab95 as l
OUT={"BTC","ETH","SOL","BNB","LTC","DOGE","BCH","ETC","XMR","ZEC"}
def steps(doc):
    """{den: přírůstek}, bez částí, které se do oběhu nedostanou."""
    skip=set((doc.get("categories") or {}).get("noncirculating",[])); d=collections.defaultdict(float)
    for s in doc["documentedData"]["data"]:
        if s["label"] in skip: continue
        last=0.0
        for r in s["data"]:
            v=float(r["unlocked"] or 0); d[int(r["timestamp"])//DAY]+=v-last; last=v
    return d
def cliffs(doc):
    d=steps(doc); cum,frac=0.0,{}
    for t in sorted(d):
        if cum>0 and d[t]>0: frac[t]=d[t]/cum
        cum+=d[t]
    c={t:f for t,f in frac.items() if f>=.01 and f>=5*max(1e-9,statistics.median(frac.get(t+k,0) for k in range(-5,6) if k))}
    return [(t,f) for t,f in c.items() if not any(u!=t and abs(u-t)<=14 and (g>f or g==f and u<t) for u,g in c.items())]
def main():
    lab=l.Lab("full"); p=lab.p; day0=p.index[0]; pos={n:j for j,n in enumerate(p.names)}; rows=[]
    for c,slug,name,_ in json.load(open(R/"mapa.json")):
        if c.removeprefix("1000") in OUT: continue
        for t,f in cliffs(json.loads((R/"e"/(slug.replace("/","_")+".json")).read_text())):
            u=pd.Timestamp(t*DAY,unit="s"); i=(u-day0).days-7            # řádek s koncem dne U-7 se obchoduje hned po této půlnoci
            if f<.1 or not 0<=i<len(p.index)-7: continue
            j=pos[c]; rows.append(dict(coin=c,slug=slug,unlock=u,frac=f,basket=bool(lab.ok[100][i,j]),basket60=bool(lab.ok[60][i,j]),age=int(p.age[i,j]),fresh=bool(p.d["fresh"][i,j])))
    d=pd.DataFrame(rows).sort_values(["unlock","coin"]).drop_duplicates(["coin","unlock"])
    pub=pd.read_csv(R.parent/"studie/trades.csv"); pub["unlock"]=pd.to_datetime(pub.unlock); known={(a,b) for a,b in zip(pub.coin,pub.unlock)}
    base=lambda c:{"POL":"POL","MATIC":"POL"}.get(c.removeprefix("1000"),c.removeprefix("1000"))
    d["studie"]=[any((base(c),u+pd.Timedelta(days=k)) in known or ("k"+base(c),u+pd.Timedelta(days=k)) in known for k in range(-3,4)) for c,u in zip(d.coin,d.unlock)]
    d["ok"]=d.basket&(d.age>=37); d["cast"]=np.where(d.unlock<"2023-03-01","A",np.where(d.unlock<"2025-01-01",np.where(d.studie,"S","B"),"P"))
    return d
if __name__=="__main__":
    d=main(); d.to_csv(R.parent/"udalosti.csv",index=False); print("otisk",hashlib.sha256((R.parent/"udalosti.csv").read_bytes()).hexdigest())
    pd.set_option("display.width",200,"display.max_rows",400)
    print("všech skoků >= 10 % s kontraktem:",len(d),"| v koši 100 a dost starých:",int(d.ok.sum())); q=d[d.ok]
    print(q.groupby([q.unlock.dt.year,"cast"]).size().unstack(fill_value=0).to_string()); print("mimo koš podle roku:",d[~d.ok].groupby(d.unlock.dt.year).size().to_dict())
    print(q[q.cast.isin(["A","B"])][["coin","unlock","frac","age","cast"]].to_string())
