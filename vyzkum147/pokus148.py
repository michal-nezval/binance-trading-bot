"""Pokus 148 podle PLAN148.md. python zkouska.py priprava = jen data a pokrytí; bez přepínače i výnosy. Řádek D nese konec dne, plnění závěrem první hodiny po něm."""
import sys,json,pickle; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m140","/home/user/binance-trading-bot"]
import numpy as np,pandas as pd,cross93 as x,neutral94 as v,lab95 as l,trend91 as t,warnings; warnings.filterwarnings("ignore")
from pathlib import Path
from types import SimpleNamespace
import signal140 as g
H=Path(__file__).parent; START=pd.Timestamp("2017-08-01"); OUT=set("TUSD PAX USDC USDS BUSD DAI USDSB SUSD EUR GBP AUD WBTC BTCB PAXG USDP UST USDT RUB TRY NGN BVND BIDR IDRT ZAR UAH BKRW".split())
def prices():
    """Dolarové hodinové výnosy a obraty. Pár s vyšším obratem za posledních 30 dní, krok ceny nejvýš 1 % (jinak skáče jen zaokrouhlení)."""
    z=np.load(H/"spot.npz"); N=[str(a) for a in z["names"]]; C,Q=z["C"],np.nan_to_num(z["Q"]); pos={a:i for i,a in enumerate(N)}; btc=pd.Series(C[:,pos["BTCUSDT"]]).ffill(limit=12).to_numpy(); nd=len(C)//24
    coins=sorted(({a[:-3] for a in N if a.endswith("BTC")}|{a[:-4] for a in N if a.endswith("USDT")})-OUT); R,V,L=(np.full((nd*24,len(coins)),np.nan) for _ in range(3))
    for j,c in enumerate(coins):
        alt=[]
        for s,m in((c+"BTC",btc),(c+"USDT",np.ones(len(btc)))):
            if s not in pos: continue
            p=C[:,pos[s]]; p=np.where(p>0,p,np.nan); f=pd.Series(p).ffill(limit=3).to_numpy(); usd=f*m; q=Q[:,pos[s]]*np.nan_to_num(m); step=1e-8/f if s.endswith("BTC") else np.zeros(len(f)); r=np.r_[np.nan,np.log(usd[1:]/usd[:-1])]; day=q[:nd*24].reshape(nd,24).sum(1); alt.append((r,q,usd,step,pd.Series(day).rolling(30,min_periods=5).median().shift(1).fillna(0).to_numpy(),day))
        if not alt: continue
        good=[np.where(np.nanmax(np.where(np.isfinite(a[3][:nd*24]),a[3][:nd*24],-1).reshape(nd,24),1)<=.01,a[4],-1) for a in alt]; k=np.argmax(good,0); best=np.max(good,0); h=np.repeat(k,24); ok=np.repeat(best>=0,24); i=np.arange(nd*24)
        R[:,j]=np.where(ok,np.stack([a[0][:nd*24] for a in alt])[h,i],np.nan); L[:,j]=np.where(ok,np.stack([a[2][:nd*24] for a in alt])[h,i],np.nan); V[:,j]=np.sum([a[1][:nd*24] for a in alt],0)
    R[np.abs(R)>1]=np.nan; keep=np.isfinite(R).any(0); return [c for c,k in zip(coins,keep) if k],R[:,keep],V[:,keep],L[:,keep],nd
def panel():
    names,R,V,L,nd=prices(); idx=START+pd.to_timedelta(np.arange(nd)+1,"D"); r=R.reshape(nd,24,-1); fin=np.isfinite(r); day=np.where(fin.sum(1)>=12,np.nansum(r,1),np.nan); vol=V.reshape(nd,24,-1).sum(1); vol=np.where(vol>0,vol,np.nan)
    age=pd.DataFrame(np.isfinite(day)).cumsum().to_numpy(); close=np.exp(pd.DataFrame(day).fillna(0).cumsum().to_numpy()); close=np.where(age>0,close,np.nan); alive=pd.DataFrame(np.isfinite(day)).rolling(3).sum().to_numpy()==3; liquid=pd.DataFrame(np.nan_to_num(vol)).rolling(30).median().to_numpy()
    first=np.vstack([np.nan_to_num(r[1:,0]),np.zeros((1,r.shape[2]))]); fill=close*np.exp(first)                       # závěr první hodiny po rozhodnutí
    sig=t.volatility(close,30); can=(age>=30)&alive&(liquid>=1e5)&np.isfinite(sig)&(sig>.1); rank=np.where(can,-liquid,1).argsort(1,kind="stable").argsort(1,kind="stable"); ok=can&(rank<60)
    p=SimpleNamespace(names=names,index=idx,n=nd,close=close,liquid=liquid,next=np.zeros_like(close),price=lambda d:fill); return p,ok,sig,v.betas(close,ok),r,vol,V.reshape(nd,24,-1),L.reshape(nd,24,-1)
surge=lambda a,n=7,f=56:np.log(a.rolling(n,min_periods=n-2).mean()/a.shift(n).rolling(f,min_periods=f//2).mean())
def clean(ok,a,known,least=15):
    out=np.full(ok.shape,np.nan); rk=lambda q:(pd.Series(q).rank().to_numpy()-.5)/len(q)-.5
    for i in range(len(a)):
        k=ok[i]&np.isfinite(a[i])&np.isfinite([z[i] for z in known]).all(0)
        if k.sum()<least: continue
        Z=np.column_stack([np.ones(k.sum())]+[rk(z[i,k]) for z in known]); y=rk(a[i,k]); out[i,k]=y-Z@np.linalg.lstsq(Z,y,rcond=None)[0]
    return out
def signals(p,ok,sig,r,vol,Vh,Lh):
    nd,N=ok.shape; c=np.log(pd.DataFrame(p.close)); known=[c.diff(7).to_numpy(),c.diff(30).to_numpy(),surge(pd.DataFrame(vol)).to_numpy()]
    lv=np.log(np.where(Vh>0,Vh,np.nan)).reshape(nd*24,N); dv=np.vstack([np.full((1,N),np.nan),lv[1:]-lv[:-1]]).reshape(nd,24,N); both=np.isfinite(dv)&np.isfinite(r); X,Y=np.where(both,r,np.nan),np.where(both,dv,np.nan); w=lambda a:pd.DataFrame(np.nansum(a,1)).rolling(7,min_periods=5).sum().to_numpy(); k=w(both.astype(float)); k=np.where(k>=60,k,np.nan)
    s135=-(w(X*Y)/k-w(X)*w(Y)/k**2)/np.sqrt((w(X*X)/k-(w(X)/k)**2)*(w(Y*Y)/k-(w(Y)/k)**2))
    cm=json.loads((H/"cm.json").read_text()); A={"BCC":"BCH","BCHABC":"BCH","BCHSV":"BSV","XRB":"NANO","IOTA":"MIOTA"}; site=json.loads((H.parent/"m140/oponent/site.json").read_text()); app=json.loads((l.LAB/"m109/vyuziti.json").read_text())["fees"]; last=pd.DataFrame(Lh[:,-1],p.index,p.names)
    def table(d,lag=2): f=pd.DataFrame({q:pd.Series(d[A.get(q,q)],dtype=float) for q in p.names if A.get(q,q) in d}); f.index=pd.to_datetime(f.index)+pd.Timedelta(days=1+lag); return f.reindex(index=p.index,columns=p.names).where(lambda z:z>0)
    fee={}
    for q in p.names:
        e={}
        for src in(site,app):
            for d_,y in src.get(A.get(q,q),{}).items():
                if d_<"2021-01-01": e[d_]=e.get(d_,0)+max(y,0)
        if e: fee[A.get(q,q)]=e
    cap=table(cm["CapMrktEstUSD"]); a,b=np.log(table(cm["CapMrktEstUSD"],0)).diff(),np.log(last).diff(); n_=(a.notna()&b.notna()).sum(); bad=[q for q in p.names if n_[q]>=20 and a[q].corr(b[q])<.5]; same=np.log(table(cm["PriceUSD"],0)/last).abs().median(); bad=sorted(set(bad)|set(same.index[same>.2]))
    drop=lambda f:f.assign(**{q:np.nan for q in bad}); m30=lambda f:f.rolling(30,min_periods=20).mean(); parts=[(m30(drop(table(cm["AdrActCnt"])))/m30(drop(cap))).to_numpy(),(m30(drop(table(fee)))*30/drop(cap).ffill(limit=3)).to_numpy()]; group=np.array([q in g.CHAIN|set(site)|{"BCC","BCHABC","BCHSV","XRP","XMR","NANO","IOTA","LSK","STEEM","WAVES","ZEC","DASH","XEM"} for q in p.names]); rr=[]
    for q in parts:
        q=np.where(ok,q,np.nan); o=np.full(q.shape,np.nan)
        for h in(group,~group): f=pd.DataFrame(q[:,h]); o[:,h]=f.rank(axis=1).sub(.5).div(f.notna().sum(axis=1).replace(0,np.nan),axis=0).sub(.5)
        rr.append(o)
    s140=np.nanmean(rr,0); s143=-np.log(drop(table(cm["CapMVRVCur"]))).rolling(7,min_periods=5).mean().to_numpy(); print("vyřazené řady",bad); return {"135 cena a objem":clean(ok,s135,known),"140 hodnota":clean(ok,s140,known),"143 zisk držitelů":clean(ok,s143,known)}
def main():
    p,ok,sig,beta,r,vol,Vh,Lh=panel(); S=signals(p,ok,sig,r,vol,Vh,Lh); idx=p.index; use=(idx>="2018-01-02")&(idx<="2020-12-30"); Y=idx.year; cnt=lambda a:pd.Series(a.sum(1),idx)[use].groupby(Y[use]).mean().round(1).to_dict()
    print("mincí v koši",cnt(ok),{k:cnt(ok&np.isfinite(a)) for k,a in S.items()},"kolísání medián",round(float(np.nanmedian(sig[ok])),2)); pickle.dump((ok,S),open(H/"signaly.pkl","wb"))
    if "priprava" in sys.argv: return
    unit=lambda a:x.rank(np.where(ok,a,np.nan),ok); c=np.log(pd.DataFrame(p.close)); mom=unit(np.mean([unit(((c-c.shift(k))/sig).to_numpy()) for k in(7,14,30)],0)); comp=unit(np.mean([np.nan_to_num(unit(a)) for a in S.values()],0)); W=lambda s:v.weights([s],[ok],sig,beta); A,Z="2018-01-02","2020-12-30"
    def coins(w,m): pr=p.price(0); q=np.zeros_like(pr); q[:-1]=pr[1:]/pr[:-1]-1; q=np.where(np.isfinite(q),q,0); pn=w*q; dr=np.vstack([np.zeros((1,w.shape[1])),w[:-1]*(1+q[:-1])])/(1+np.concatenate([[0],pn[:-1].sum(1)]))[:,None]; return pd.Series((pn-np.abs(w-dr)*(m.fee+m.slip))[use].sum(0),p.names).sort_values(ascending=False)
    def alone(name,s):
        w=W(s)
        for m in x.MARKETS[:2]:
            e=x.evaluate(p,w,m,A)[:Z]; n=e.net; d=coins(w,m); print(f"{name:20s} {m.label:6s} hrubě {e['gross'].mean()*36500:+6.1f} čistě {n.mean()*36500:+6.1f} % ročně, Sharpe {n.mean()/n.std()*365**.5:+.2f} t {n.mean()/n.std()*len(n)**.5:+.2f} náhoda {l.chance(n):.3f} roky {(n.groupby(n.index.year).sum()*100).round(1).to_dict()} bez tří nejlepších {(d.sum()-d.head(3).sum())/len(n)*36500:+.1f} {list(d.index[:3])} obrat {e.turnover.mean():.3f} citlivost {v.tilt(p,ok,n)['beta']:+.3f}")
        return w
    print("=== SAMOSTATNĚ"); alone("SLOŽENÝ (rozhoduje)",comp); [alone(k,unit(a)) for k,a in S.items()]; wb=alone("síla měn (základ)",mom); mixed=unit(.75*mom+.25*comp); wn=W(mixed); print("=== PŘÍSADA K SÍLE MĚN")
    for m in x.MARKETS[:2]: e,f=x.evaluate(p,wn,m,A)[:Z].net,x.evaluate(p,wb,m,A)[:Z].net; q=l.compare(e,f); print(m.label,{k:round(float(u)*100,1) if k!="nahoda" else round(float(u),3) for k,u in q.items()})
if __name__=="__main__": main()
