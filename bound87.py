"""Ex post ceilings. Never used as trading features, labels, or account decisions."""
from sizing87 import (np,OUT,DATES,MIN,SPEC,TICKETS,RECENT,utc,save_csv,check,rates,window)


def gain(prices,volumes,low,caps,bc,sc):
    # Relax entry to the best price for the whole permissible budget.
    # Match the most profitable available seller prints first, down to a fractional last fill.
    if not len(prices):
        return np.zeros_like(caps)
    order = np.argsort(prices)[::-1]
    margin = np.maximum(0.,sc*prices[order]-bc*low)
    available = volumes[order]
    cumulative = np.cumsum(available)
    profit = np.r_[0.,np.cumsum(available*margin)]
    quantity = caps/(low*bc)
    last = np.searchsorted(cumulative,quantity)
    partial = (quantity-np.r_[0.,cumulative][last])*np.r_[margin,0.][last]
    return profit[last]+partial


def optimize(values):
    n = len(values)
    # Jump to a later proposal only if the previous liquidation is complete before it.
    best = np.zeros(values.shape[1:])
    for i in reversed(range(n)):
        best[i] = (values[i,i+1:]+best[i+1:]).max(0)
    forward = np.zeros_like(best)
    for j in range(1,n+1):
        forward[j] = (forward[:j]+values[:j,j]).max(0)
    np.testing.assert_allclose(best[0],forward[-1],atol=1e-8,rtol=0.)
    return best[0]


def day_bounds(starts,info):
    check(len(starts)==len(info) and all(0<=i<j for i,j in zip(starts,[*starts[1:],1440])),
          "Invalid clock")
    delay,share,bc,sc = rates("normal")
    values = np.zeros((len(starts),len(starts)+1,2,len(TICKETS)))
    for i,(start,(buys,sells)) in enumerate(zip(starts,info)):
        entry = start+delay
        earliest = entry+1+delay
        l,r = np.searchsorted(buys[0],[entry*MIN,(entry+1)*MIN])
        if l==r:
            continue
        low = (buys[2][l:r]/buys[1][l:r]).min()
        caps = np.minimum(TICKETS,buys[2][l:r].sum()*share*bc)
        first = int(sells[0].searchsorted(earliest*MIN))
        for j,stop in enumerate([*starts[i+1:],1440],i+1):
            last = int(sells[0].searchsorted(stop*MIN))
            if first>=last:
                continue
            qty = sells[1][first:last]
            price = sells[2][first:last]/qty
            values[i,j,0] = TICKETS*max(price.max()/low-1.,0.)
            values[i,j,1] = gain(price,share*qty,low,caps,bc,sc)
    check((values[:,:,1]<=values[:,:,0]+1e-7).all(),"Unrealistic bound")
    return optimize(values)


def bounds(p,cache,realized):
    result = np.zeros((len(DATES),2,len(TICKETS)))
    for d in np.flatnonzero(p.max((1,2))>0):
        idx = np.flatnonzero(p[d].max(1)>0)
        result[d] = day_bounds([15*int(i) for i in idx],[cache[int(DATES[d]),int(p[d,i].argmax())][1] for i in idx])
    summary,ledger = [],[]
    check((np.diff(result,axis=2)>=-1e-7).all(),"Non-monotone ceiling")
    for i,ticket in enumerate(SPEC["tickets"]):
        for stop in (True,False):
            check((result[:,1,i]>=realized[stop,ticket]-1e-6).all(),"Observed trade above bound")
        for k,name in enumerate(("free","charged")):
            v = result[:,k,i]
            summary.append([ticket,name,v.sum(),v[~RECENT].sum(),v[RECENT].sum(),*window(v)])
            ledger.extend([ticket,name,utc(int(d))[:10],amount] for d,amount in zip(DATES,v))
            if i==0 or k==1:
                print(*summary[-1],flush=True)
    save_csv(OUT/"bound.csv","ticket method day upper",ledger)
    save_csv(OUT/"rolling.csv","ticket method full upper_2025 upper_2026 min365 max365 best_start best_end",summary)
