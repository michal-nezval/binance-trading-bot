"""Pokus 140, potvrzení na Binance podle opravy v PLAN140.md. Bez --otevrit jen kontroluje shodu s vývojem, s ním jednou spočítá leden 2025 až listopad 2026."""
import sys,json; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m140","/tmp/claude-0/s/039803612003/scratchpad/lab/m120","/home/user/binance-trading-bot"]
import numpy as np,pandas as pd,lab95 as l,open109 as o,vyber as q,cross93 as x,pickle,signal140 as g,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
H=Path(__file__).parent; J=lambda n:json.loads((H/(n+".json")).read_text()); lab=l.Lab("full"); idx=lab.p.index; ok=lab.ok[100]
cm,nav,app,net=J("zasoba"),J("navic"),J("aplikace"),J("site"); fee={c:dict(v) for c,v in app.items()}
for c,v in net.items():
    if c in{"RUNE","DYDX","TIA","AXL"}: continue
    t=fee.setdefault(c,{})
    for d,y in v.items(): t[d]=t.get(d,0)+max(y,0)
g.tables=lambda label="full":(cm["CapMrktEstUSD"],cm["AdrActCnt"]|{c:nav[k] for c,k in g.MORE.items()},fee); g.CHAIN=g.CHAIN|set(net)
s=pickle.loads((l.LAB/"spolecne97-full.pkl").read_bytes())[0]; a,raw,each,qq,bad=g.build(lab,s[100],"full"); Y=idx.year; k=np.isfinite(raw)&ok
print("vyřazené řady",sorted(bad)); print("mincí s údajem",pd.Series(k.sum(1)).groupby(Y).mean().round(1).loc[2021:].to_dict(),"dnů pod 20",pd.Series(k.sum(1)<20).groupby(Y).sum().loc[2021:].to_dict())
W=np.load(H.parent/"oponent/oprava-vahy.npz"); print("oponent uložil",{n:W[n].shape for n in W.files})
wb,wn=lab.weights(s),lab.weights(o.mix(lab,s,a))
def coins(w,k,m):
    pr=lab.p.price(m.delay); r=np.zeros_like(pr); r[:-1]=pr[1:]/pr[:-1]-1; r=np.where(np.isfinite(r),r,0); pnl=w*r; drift=np.vstack([np.zeros((1,w.shape[1])),w[:-1]*(1+r[:-1])])/(1+np.concatenate([[0],pnl[:-1].sum(1)]))[:,None]; return (pnl-w*lab.p.next-np.abs(w-drift)*(m.fee+m.slip))[k]
def show(A,Z):
    for m in x.MARKETS:
        e,f=x.evaluate(lab.p,wn,m,"2021-01-02")[A:Z],x.evaluate(lab.p,wb,m,"2021-01-02")[A:Z]; k=(idx>=e.index[0])&(idx<=e.index[-1]); d=pd.Series((coins(wn,k,m)*(f.net.std()/e.net.std())-coins(wb,k,m)).sum(0)/len(e)*36500,lab.p.names).sort_values(ascending=False)
        print("BINANCE",m.label,"97:",q.stats(f),"\n   nové:",q.stats(e),"\n  ",q.compare(e,f),"\n   mince",d.head(4).round(2).to_dict(),"nejmíň",d.tail(3).round(2).to_dict(),f"bez tří nejlepších {d.sum()-d.head(3).sum():+.2f} z {d.sum():+.2f}")
print("=== VÝVOJ, má sedět s oponentem (+2,2 %)"); show("2021-01-02","2024-12-31")
if "--otevrit" in sys.argv: print("=== POTVRZENÍ"); show("2025-01-01","2026-11-30")
