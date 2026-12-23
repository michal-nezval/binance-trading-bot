"""Pokus 146, měření na úplném panelu. Bez přepínače jen vývoj 2021 až 2024, --otevrit jednou leden 2025 až listopad 2026."""
import sys; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m120"]
from signaly import *
import vyber as q_
def build():
    lab=l.Lab("full"); ok=lab.ok; idx=lab.p.index; n.turnover=o.turnover; s97=pickle.loads((l.LAB/"spolecne97-full.pkl").read_bytes())[0]; F,L,_=pickle.load(open(H/"pulky-full.pkl","rb")); F={c:np.asarray(F[c],float) for c in ok}; L={c:np.asarray(L[c],float).copy() for c in ok}
    dev=l.Lab("dev"); g=np.load(l.LAB/"m108/pred-stromy97.npz"); old=idx<="2024-12-31"; r=dev.p.index.get_indexer(idx[old]); col=[dev.p.names.index(a) if a in dev.p.names else -1 for a in lab.p.names]; miss=np.array(col)<0
    for c in ok:
        a=g[str(c)].astype(float); z=np.full((old.sum(),len(col)),np.nan); z[r>=0]=a[r[r>=0]][:,col]; z[:,miss]=np.nan; assert not (ok[c][old]&(idx[old]>="2021-01-01")[:,None])[:,miss].any(); L[c][old]=unit(ok[c][old],z)
    w=(idx>="2021-01-01"); print("shoda půlek se skóre 97, průměrná odchylka po letech",{int(y):[round(float(np.abs(core(ok,F,L,.5)[c]-s97[c])[w&(idx.year==y)][ok[c][w&(idx.year==y)]].mean()),5) for c in ok] for y in sorted(set(idx[w].year))})
    cb=o.signal(lab,"cbvse-full"); a,b=session(lab,s97); sal=salience(lab); u=mean_rank(ok[100],[a,b]); q=mean_rank(ok[100],[u,sal]); base=mixed(lab,s97,cb); new=mixed(lab,mixed(lab,core(ok,F,L,2/3),cb),q)
    parts={"2/3 naučená":mixed(lab,core(ok,F,L,2/3),cb),"americké hodiny":mixed(lab,base,u),"nápadné dny":mixed(lab,base,sal)}; return lab,base,new,parts
def coins(lab,w,k,m):
    pr=lab.p.price(m.delay); r=np.zeros_like(pr); r[:-1]=pr[1:]/pr[:-1]-1; r=np.where(np.isfinite(r),r,0); pnl=w*r; drift=np.vstack([np.zeros((1,w.shape[1])),w[:-1]*(1+r[:-1])])/(1+np.concatenate([[0],pnl[:-1].sum(1)]))[:,None]; return (pnl-w*lab.p.next-np.abs(w-drift)*(m.fee+m.slip))[k]
def binance(lab,name,s,sb,A,Z,markets=x.MARKETS):
    wn,wb=lab.weights(s),lab.weights(sb); idx=lab.p.index
    for m in markets:
        e,f=(x.evaluate(lab.p,w,m,"2021-01-02")[A:Z] for w in(wn,wb)); k=(idx>=e.index[0])&(idx<=e.index[-1]); d=pd.Series((coins(lab,wn,k,m)*(f.net.std()/e.net.std())-coins(lab,wb,k,m)).sum(0)/len(e)*36500,lab.p.names).sort_values(ascending=False)
        print(f"BINANCE {name} {m.label}\n   dnes {q_.stats(f)}\n   nově {q_.stats(e)}\n   {q_.compare(e,f)}\n   mince {d.head(4).round(2).to_dict()} nejmíň {d.tail(3).round(2).to_dict()} bez tří nejlepších {d.sum()-d.head(3).sum():+.2f} z {d.sum():+.2f}",flush=True)
def kraken(lab,name,s,sb,A,Z,times=(1,1.5)):
    d=q_.load(); row=lab.p.index.get_indexer(d["index"]); assert list(d["names"])==list(lab.p.names); use=q_.allowed(d); dev_=max(float(np.nanmax(np.abs(sb[c][row]-d["s"][c]))) for c in d["s"]); w,b=(q_.neutral_w(d|dict(s={c:z[c][row] for c in d["s"]}),use) for z in(s,sb))
    for t in times: f,e=q_.account(d,b,t)[A:Z],q_.account(d,w,t)[A:Z]; print(f"KRAKEN {name} x{t} (základ sedí na {dev_:.1e})\n   dnes {q_.stats(f)}\n   nově {q_.stats(e)}\n   {q_.compare(e,f)}\n   {q_.bycoin(d,w,b,A,Z)}",flush=True)
if __name__=="__main__":
    lab,base,new,parts=build(); pickle.dump(dict(base=base,new=new,parts=parts),open(H/"skore-full.pkl","wb"))
    print("=== VÝVOJ"); binance(lab,"SLOŽENÁ",new,base,"2021-01-02","2024-12-31"); kraken(lab,"SLOŽENÁ",new,base,"2022-04-22","2024-12-31")
    for k,s in parts.items(): binance(lab,k,s,base,"2021-01-02","2024-12-31",[x.NORMAL]); kraken(lab,k,s,base,"2022-04-22","2024-12-31",(1,))
    if "--otevrit" in sys.argv:
        print("=== POTVRZENÍ"); binance(lab,"SLOŽENÁ",new,base,"2025-01-01","2026-11-30"); kraken(lab,"SLOŽENÁ",new,base,"2025-01-01","2026-11-28"); print("--- jen pro vysvětlení")
        for k,s in parts.items(): binance(lab,k,s,base,"2025-01-01","2026-11-30",[x.NORMAL]); kraken(lab,k,s,base,"2025-01-01","2026-11-28",(1,))
