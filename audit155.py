"""Cross-check rolling statistics, signal chronology and all fixed tickets against 151."""
import json
import numpy as np
import score155 as z
from score155 import m,e,ROOT,q,LOAD,TEST,p


def recompute(window):
    close=window[:,11::12,:,1]
    traded=window[:,11::12,:,2]>0
    data=np.log(close[:,1:]/close[:,:-1])
    live=traded[:,1:]&traded[:,:-1]
    for i in range(8):
        choices=[]
        for j in range(8):
            both=live[...,i]&live[...,j]
            n=int(both.sum())
            if i==j or n<300:
                continue
            x,y=data[...,j][both],data[...,i][both]
            cov=np.cov(x,y,bias=True)
            if min(cov[0,0],cov[1,1])<=0:
                continue
            rho=cov[0,1]/np.sqrt(cov[0,0]*cov[1,1])
            beta=cov[0,1]/cov[0,0]
            intercept=y.mean()-x.mean()*beta
            sd=np.sqrt(np.mean((y-intercept-x*beta)**2))
            if rho>=.70 and sd>1e-10:
                choices.append((-rho,j,intercept,beta,sd,n))
        if choices:
            yield i,min(choices)


def first(data,pairs,shock):
    candidates=[]
    for i,(_,j,alpha,beta,sd,_) in pairs.items():
        px=data[:,: ,1]
        r=np.diff(np.log(px[:,i])-beta*np.log(px[:,j]))
        for end in range(13,268):
            if end*5>=shock:
                break
            if r[end-1]<p.COST or px[end,i]<=px[end-1,i] or px[end-1,j]<=px[end-13,j]:
                continue
            if any(min(data[end-13,k,2],data[end-1,k,2])<=0 or data[end,k,2]<50000 for k in (i,j)):
                continue
            gap=alpha-r[end-13:end-1].sum()
            remain=gap-r[end-1]
            if gap>=max(2*sd,4*p.COST) and remain>=2*p.COST:
                candidates.append((end*5,-remain/sd,i,j,gap,remain))
                break
    if candidates:
        return min(candidates)


def run():
    res=LOAD(ROOT/"result.json")
    m.check(res["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in res["files"].items()),"Run drift")
    pairs,signals=z.read()
    panel=p.bars.bars().reshape(len(m.DAYS),288,8,3)
    shock=q.read()
    net,paid=q.u.labels()
    rows=z.q.z.read(ROOT,"moves.csv")
    fixed={(r["day"],role):float(r[role+"_net"] or 0.) for r in rows for role in ("lag","peer")}
    count=0
    for d in TEST:
        n=m.DAYS.index(d)
        fitted=dict(recompute(panel[n-28:n]))
        for i,(neg,j,intercept,beta,sd,obs) in fitted.items():
            r=pairs[d,m.ASSETS[i]]
            m.check((r["start"],r["last"],r["peer"],int(r["count"]))==
                    (m.DAYS[n-28],m.DAYS[n-1],m.ASSETS[j],obs),"Bad history")
            np.testing.assert_allclose([float(r[k]) for k in ("corr","alpha","beta","sd")],
                                       [-neg,intercept,beta,sd],rtol=0.,atol=1e-10)
            count+=1
        data=np.vstack((panel[n-1,-1:],panel[n]))
        choice=first(data,fitted,shock[d].get(200,(1440,))[0])
        m.check((choice is None)==(d not in signals),"Missing occurrence")
        if choice is not None:
            t,_,i,j,gap,left=choice
            row=signals[d]
            m.check((int(row["minute"]),row["lag"],row["peer"])==(t,m.ASSETS[i],m.ASSETS[j]),"Wrong asset")
            e.match(float(row["gap"]),gap)
            e.match(float(row["left"]),left)
            for role,k in (("lag",i),("peer",j)):
                e.match(fixed[d,role],net[q.u.DAYS.index(d),(t-20)//5,k])
    m.check(count==len(pairs) and len(fixed)==len(signals)*2,"Incomplete ledger")
    info=dict(code=m.digest(m.BASE/"audit155.py"),source=m.digest(ROOT/"result.json"),pairs=count,
              days=len(TEST),fixed=len(fixed),labels=m.digest(q.u.ROOT/"labels.json"))
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
