"""Pokus 140, signál podle PLAN140.md. Žádné výnosy nového signálu, jen data, pokrytí a zarovnání.
Řádek panelu D = konec dne D-1 (rozhodnutí v D 00:00). Hodnota kalendářního dne X je celá známá v řádku X+1, s dvoudenní rezervou platí od řádku X+3."""
import sys,json; sys.path.insert(0,"/home/user/binance-trading-bot")
import numpy as np,pandas as pd,lab95 as l,pickle,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
from burzy109 import OTHER
import nova109 as n
H=Path(__file__).parent; LAG=2; WINDOW,NEED,MIN=30,20,20
# Mince s vlastním řetězcem (vlastní síť první nebo druhé vrstvy). Ostatní mince s údajem jsou tokeny. Zapsáno před výpočtem výnosů.
CHAIN=set("ADA ALGO APE APT ARB ASTR ATOM AVAX AXL BCH BNB BTC BTT CELO CFX CHZ DASH DGB DOGE DOT DYDX DYM EGLD EOS ETC ETH FIL FLOW FTM GAS HBAR ICP IMX INJ IOTX KAVA LTC LUNA LUNC MANTA MATIC NEAR NEO OP POL RIF RON RONIN RUNE SCR SEI SOL STRK STX SUI TIA TOMO TRX VIC WAVES WLD XEM XLM XRP XTZ XVG ZEC ZK".split())
MORE={"AVAX":"avaxc","SHIB":"shib_eth","LRC":"lrc_eth","FLOW":"flow_native"}      # Coin Metrics je vede pod názvem sítě
def tables(label="dev"):
    z=n.table("zasoba" if label=="dev" else "zasoba-full"); u=n.table("vyuziti" if label=="dev" else "vyuziti-full"); more=json.loads((H/"data"/("adresy-navic.json" if label=="dev" else "adresy-navic-full.json")).read_text())
    return z["CapMrktEstUSD"],z["AdrActCnt"]|{c:more[k] for c,k in MORE.items()},u["fees"]
def frame(lab,x,lag=LAG):
    """Přejmenovaná mince navazuje na staré jméno. Nula nebo záporná hodnota je chybějící údaj."""
    pick={c:{d:v for k in(OTHER.get(c),c) if k and x.get(k) for d,v in x[k].items()} for c in lab.p.names}
    return n.frame(lab,pick,lag).where(lambda q:q>0)
def wrong(lab,cap,known=None):
    """Mince, u které se tržní hodnota nehýbe s cenou na Binance, je jiný projekt nebo chybná řada. Jen kontrola dat, stejný den proti stejnému dni."""
    C=np.log(frame(lab,cap,0)); P=np.log(pd.DataFrame(lab.p.close,lab.p.index,lab.p.names)); a,b=C.diff(),P.diff(); m=lab.ok[100]; a,b=a.where(m),b.where(m); k=(a.notna()&b.notna()).sum(); return pd.DataFrame(dict(dni=k,shoda=a.corrwith(b))),C-P
def parts(lab,label="dev"):
    cap,adr,fee=tables(label); bad,_=wrong(lab,cap); bad=set(bad.index[(bad.dni>=20)&(bad.shoda<.5)]); keep=lambda f:f.drop(columns=[]).assign(**{c:np.nan for c in bad})
    C,A,F=(keep(frame(lab,x)) for x in(cap,adr,fee)); r=lambda q:q.rolling(WINDOW,min_periods=NEED).mean()
    return dict(adresy=r(A)/r(C),poplatky=r(F)*WINDOW/C.ffill(limit=3)),bad      # dny bez poplatků nesnižují součet
def ranks(lab,q):
    """Pořadí -0,5 až 0,5 v koši 100, zvlášť řetězce a tokeny, průměr dostupných pořadí."""
    ok=lab.ok[100]; group=np.array([c in CHAIN for c in lab.p.names]); out=[]
    for v in q.values():
        a=np.where(ok&np.isfinite(v.to_numpy()),v.to_numpy(),np.nan); o=np.full(a.shape,np.nan)
        for g in(group,~group):
            f=pd.DataFrame(a[:,g]); o[:,g]=f.rank(axis=1).sub(.5).div(f.notna().sum(axis=1).replace(0,np.nan),axis=0).sub(.5)
        out.append(o)
    return np.nanmean(out,0),out
def clean(lab,a,score):
    """Zbytek pořadí po odečtení skóre 97, výnosu za 30 dní a obratu (30denní medián, stejně jako v pokusu 132). Méně než 20 mincí = bez názoru."""
    known=[score,np.log(pd.DataFrame(lab.p.close)).diff(30).to_numpy(),np.log(np.asarray(lab.p.liquid,float)+1)]; ok=lab.ok[100]; out=np.full(ok.shape,np.nan); rk=lambda v:(pd.Series(v).rank().to_numpy()-.5)/len(v)-.5
    for i in range(len(a)):
        k=ok[i]&np.isfinite(a[i])
        if k.sum()<MIN: continue
        k&=np.isfinite([z[i] for z in known]).all(0); Z=np.column_stack([np.ones(k.sum())]+[rk(z[i,k]) for z in known]); y=rk(a[i,k]); out[i,k]=y-Z@np.linalg.lstsq(Z,y,rcond=None)[0]
    return out
def build(lab,score,label="dev"):
    q,bad=parts(lab,label); a,each=ranks(lab,q); return clean(lab,a,score),a,each,q,bad
if __name__=="__main__":
    lab=l.Lab("dev"); idx=lab.p.index; ok=lab.ok[100]; print("panel",idx[0],idx[-1],ok.shape); cap,adr,fee=tables()
    t,sup=wrong(lab,cap); print("SHODA kapitalizace s cenou:",t[t.dni>=20].shoda.describe().round(3).to_dict()); print(t[(t.dni>=20)&(t.shoda<.9)].sort_values("shoda").round(2).to_string())
    j=sup.where(ok).diff().abs(); print("skoky množství >30 % za den:",{c:[(str(d.date()),round(float(sup[c].diff()[d]),2)) for d in j.index[j[c]>.3]][:4] for c in j if (j[c]>.3).any() and (c in adr or c in fee)})
    s=pickle.loads((l.LAB/"spolecne97-dev.pkl").read_bytes())[0]; a,raw,each,q,bad=build(lab,s[100]); print("vyřazené řady",bad)
    w=(idx>="2021-01-01"); Y=idx[w].year
    g=np.array([c in CHAIN for c in lab.p.names]); cnt={"koš":ok.sum(1),"adresy":(np.isfinite(each[0])&ok).sum(1),"poplatky":(np.isfinite(each[1])&ok).sum(1),"aspoň jeden":(np.isfinite(raw)&ok).sum(1),"z toho řetězce":(np.isfinite(raw)&ok)[:,g].sum(1),"z toho tokeny":(np.isfinite(raw)&ok)[:,~g].sum(1),"po očištění":np.isfinite(a).sum(1),"obojí":(np.isfinite(each[0])&np.isfinite(each[1])&ok).sum(1)}
    print("\nPOKRYTÍ KOŠE 100, průměr mincí denně\n",pd.DataFrame({k:pd.Series(v[w]).groupby(Y).mean() for k,v in cnt.items()}).round(1).T.to_string()); c=np.where(ok,1,0)
    print("dní s méně než 20 mincemi",pd.Series(cnt["aspoň jeden"][w]<20).groupby(Y).sum().to_dict()); print("bez skupiny (tokeny s údajem):",sorted(lab.p.names[j] for j in np.flatnonzero((np.isfinite(raw)&ok)[w].any(0)) if lab.p.names[j] not in CHAIN)); print("řetězce s údajem:",sorted(lab.p.names[j] for j in np.flatnonzero((np.isfinite(raw)&ok)[w].any(0)) if lab.p.names[j] in CHAIN))
    np.savez_compressed(H/"signal-dev.npz",a=a.astype("f4"),raw=raw.astype("f4"))
