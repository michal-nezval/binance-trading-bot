"""Pokusy 120 a 121. python vyber.py  = vyvoj do konce 2024; python vyber.py --potvrdit 120|121 = leden 2025 az listopad 2026 jednou.
Vse na zaklade 97EU100C (skore 97 + ctvrtina Coinbase), bez nasobku pozic, naklady skutecne polovicni rozpeti (posledni snimek pred pulnoci) + 0,05 %."""
import sys; sys.path.insert(0,"/home/user/binance-trading-bot")
import json, pickle, numpy as np, pandas as pd, lab95 as l, neutral94 as v, kraken102 as k, open109 as o
from pathlib import Path
HERE=Path(__file__).parent
def load():
    f=HERE/"zaklad.pkl"
    if f.exists(): return pickle.loads(f.read_bytes())
    m=k.market(); lab,row,index=m["lab"],m["row"],m["index"]
    old,_=pickle.loads((l.LAB/"spolecne97-full.pkl").read_bytes()); s=o.mix(lab,old,o.signal(lab,"cbvse-full"))
    raw=json.loads((HERE/"rozpeti.json").read_text()); half=np.full(m["price"].shape,np.nan)
    pos={int(t.timestamp()):i for i,t in enumerate(index)}
    for j,a in enumerate(lab.p.names):
        for t,b,c in raw.get(a,[]):
            i=pos.get(t+86400)                          # snimek dne D-1 plati pro rozhodnuti v 0 UTC dne D
            if i is not None: half[i,j]=np.inf if not b or not c or c<=b*0 else (c-b)/(c+b)
    # obchodovala se v kazdem z poslednich tri dnu
    names=json.loads((k.ROOT/"names.json").read_text())["names"]; bars=np.load(k.ROOT/"bars.npy",mmap_mode="r"); col=[names.index(a) for a in lab.p.names]; vol=np.nan_to_num(np.asarray(bars[:,col,4],float)); n=len(vol)//24; day=vol[:n*24].reshape(n,24,-1).sum(1)>0
    al=pd.DataFrame(day).rolling(3).sum().shift(1).fillna(0).to_numpy()>=3; at=(index-k.START).days; al=al[at]
    d=dict(index=index,names=lab.p.names,price=m["price"],pay=m["pay"],med=m["med"],alive=m["alive"],alive3=al,slip=m["slip"],half=half,s={c:q[row] for c,q in s.items()},ok={c:q[row] for c,q in lab.ok.items()},sigma=lab.sigma[row],beta=lab.beta[row])
    f.write_bytes(pickle.dumps(d)); return d
def allowed(d,limit=None):
    if limit is None: return d["alive"]&(d["med"]>1e5)
    h=pd.DataFrame(np.where(np.isfinite(d["half"]),d["half"],np.nan)); med=h.rolling(30,min_periods=20).median().to_numpy()
    return d["alive3"]&(np.nan_to_num(med,nan=9)<=limit/1e4)&(np.nan_to_num(d["half"],nan=9,posinf=9)<=.005)
def neutral_w(d,use): return v.weights(list(d["s"].values()),[q&use for q in d["ok"].values()],d["sigma"],d["beta"])
def hedged(d,use,smooth=.2,cap=.05):
    n,m=d["sigma"].shape; out=np.zeros((n,m)); w=np.zeros(m); big=[d["names"].index(a) for a in("BTC","ETH")]
    for i in range(n):
        g=np.zeros(m); cnt=0
        for c in d["s"]:
            u=d["ok"][c][i]&use[i]
            if u.sum()>=10:
                raw=np.where(u,d["s"][c][i]/np.clip(d["sigma"][i],.3,3),0); g+=np.clip(raw/np.abs(raw).sum(),-cap,cap); cnt+=1
        any_=np.any([q[i]&use[i] for q in d["ok"].values()],0)
        if cnt:
            g/=cnt; b=np.where(np.isfinite(d["beta"][i]),d["beta"][i],1); left=(g*b).sum(); g[big]-=left/(b[big].sum()); g/=max(1,np.abs(g).sum()) if True else 1
            any_[big]=True
        w=np.where(any_,w+smooth*(g-w),0); out[i]=w
    return out
def account(d,w,times=1.0):
    known=np.isfinite(d["half"]); cost=np.where(known,np.minimum(np.where(known,d["half"],0),.03),d["slip"]*1.5)
    # prazdna strana knihy: obchod za 3 %
    cost=np.where(np.isinf(d["half"]),.03,cost)
    return pd.DataFrame(k.account(w,d["price"],d["pay"],.0005,cost*times),d["index"]).assign(net=lambda e:e["gross"]+e.fund-e.cost)
def stats(e):
    c=(1+e.net).cumprod(); return f"rocne {(c.iloc[-1]**(365.25/len(e))-1)*100:+5.1f} Sharpe {e.net.mean()/e.net.std()*365**.5:+.2f} propad {(1-c/np.maximum(c.cummax(),1)).max()*100:4.1f} naklady {e.cost.mean()*36500:4.1f} obrat {e.turnover.mean():.3f} roky {({int(y):round(float((1+g).prod()-1)*100,1) for y,g in e.net.groupby(e.index.year)})}"
def compare(new,base):
    q=l.compare(new.net,base.net); dd=new.net*(base.net.std()/new.net.std())-base.net; mo=dd.groupby(dd.index.to_period("M")).sum(); return f"rozdil {q['rozdil']*100:+5.1f} t {dd.mean()/dd.std()*len(dd)**.5:+.2f} nahoda {q['nahoda']:.3f} roky {({a[1:]:round(float(b)*100,1) for a,b in q.items() if a[0]=='r' and a[1:].isdigit()})} bez nejlepsiho mesice {(dd.sum()-mo.max())/len(dd)*36500:+.1f} mesicu + {int((mo>0).sum())}/{len(mo)}"
def bycoin(d,w,b,a,z):
    f=lambda q:(q*np.nan_to_num(np.vstack([d["price"][1:]/d["price"][:-1]-1,np.zeros((1,q.shape[1]))]))-q*d["pay"])[(d["index"]>=a)&(d["index"]<=z)].sum(0)
    x=pd.Series(f(w)-f(b),d["names"]).sort_values(ascending=False); return f"mince nejvic {x.head(4).mul(100).round(1).to_dict()} nejmin {x.tail(3).mul(100).round(1).to_dict()} bez tri nejlepsich {(x.sum()-x.head(3).sum())*100:+.1f} z {x.sum()*100:+.1f}"
def main():
    d=load(); sure=sys.argv[sys.argv.index("--potvrdit")+1] if "--potvrdit" in sys.argv else None
    base=neutral_w(d,allowed(d)); W={}
    if sure in(None,"120"): W|={"120 do 15 b":neutral_w(d,allowed(d,15))}|({} if sure else {"soused 10 b":neutral_w(d,allowed(d,10)),"soused 25 b":neutral_w(d,allowed(d,25))})
    if sure in(None,"121"): W|={"121 zajisteni":hedged(d,allowed(d))}
    n=lambda w,a,z:((np.abs(w)>1e-6)&((d["index"]>=a)&(d["index"]<=z))[:,None]).sum(1)[(d["index"]>=a)&(d["index"]<=z)].mean()
    spans={"120":("2025-01-01","2026-11-28"),"121":("2025-01-01","2026-11-28")} if sure else {"120":("2023-07-01","2024-12-31"),"121":("2022-04-22","2024-12-31")}
    for key,(a,z) in spans.items():
        if sure and key!=sure: continue
        print(f"\n=== {key}: {a} az {z}")
        for times in(1,1.5):
            eb=account(d,base,times)[a:z]; print(f"skluz x{times} dnesni pravidlo   minci {n(base,a,z):.0f} | {stats(eb)}")
            for name,w in W.items():
                if (key=="121")!=(name[:3]=="121"): continue
                e=account(d,w,times)[a:z]; print(f"skluz x{times} {name:17s} minci {n(w,a,z):.0f} hruba {np.abs(w[(d['index']>=a)&(d['index']<=z)]).sum(1).mean():.2f} | {stats(e)}\n      {compare(e,eb)}\n      {bycoin(d,w,base,a,z) if times==1 else ''}")
if __name__=="__main__": main()
