"""Post-hoc sensitivity to outcome-based episode boundaries. No selection of orders."""
import numpy as np
from contrast52 import OUT,BASE,ASSETS,NAMES,ATR,corpus,DATES,LEFT,save_csv,symmetric
from market import utc
from attribution44 import intervals
from verify40 import read


def ungrouped(c,atr,dates):
    """Sample positives without an episode-start condition; same loss matching restrictions."""
    rng = np.random.default_rng(5201)
    m = np.array([utc(int(d))[:7] for d in dates])
    for month in np.unique(m):
        days = np.flatnonzero(m==month)
        for a in range(len(ASSETS)):
            losses = np.argwhere(c[days,:,a]==0)
            d,i = days[losses[:,0]],losses[:,1]
            free = np.ones(len(d),dtype=bool)
            for idx,j in rng.permutation(np.argwhere(c[days,:,a]==2)):
                b = days[idx]
                if atr[b,j,a]<=0:
                    continue
                gap = np.abs(atr[d,i,a]/atr[b,j,a]-1.)
                eligible = free & (d!=b) & (gap<=.10)
                if eligible.any():
                    k = np.argmin(np.where(eligible,gap,np.inf))
                    free[k] = False
                    yield (b,j,a),(d[k],i[k],a)


def main(out=OUT,name="52"):
    with corpus() as data:
        use = data["t"]>=LEFT
        x,c = data["x"][use],data["classes"][use]
    with np.load(out/"scores.npz",allow_pickle=False) as data:
        rank = data["rank"]
    with np.load(BASE/"scores.npz",allow_pickle=False) as data:
        prob = data["prob"]
    rows = []
    for sample,pairs in (("ungrouped",list(ungrouped(c,x[...,ATR],DATES))),("starts",symmetric(c,x,DATES))):
        w,l = (tuple(ids.T) for ids in np.asarray(pairs).transpose(1,0,2))
        for key,value in (("rank",rank),("margin",prob[...,2]-prob[...,0]),("return15",x[...,NAMES.index("r15")])):
            better = (value[w]>value[l])+.5*(value[w]==value[l])
            rows.append([sample,key,len(pairs),float(np.mean(better))])
    save_csv(out/"bias.csv","sample model pairs correct",rows)
    def daily(path):
        return np.array([float(r["net"]) for r in read("days.csv",path) if r["quote"]=="USDC" and r["scenario"]=="normal"])
    baseline,filtered = daily(BASE),daily(out)
    values = np.column_stack((np.ones(len(DATES)),baseline,filtered,filtered-baseline))
    mean,bounds,_ = intervals(values)
    save_csv(out/"profit.csv","variant net p025 p975",
             ([s,m*len(DATES),*(b*len(DATES))] for s,m,b in zip(("51",name,"change"),mean,bounds.T)))
    print(rows)


if __name__=="__main__":
    main()
