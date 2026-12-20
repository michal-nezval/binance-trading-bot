"""Out-of-fold tests of winner recognition, hard negatives and portfolio economics."""
from pathlib import Path
import json
import numpy as np
from winners51 import (OUT,DATES,ASSETS,NAMES,DAY,LAST,LEFT,corpus,sources,folds,save_csv,
                       digest,atomic,utc,stamp,values,decide)
from examples51 import episodes
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import evaluate


def hard_pairs(classes,atr,dates):
    """One different-day example per episode, no reused loss. Outcomes never inform decisions."""
    starts = episodes(classes)
    periods = np.array([utc(int(d))[:7] for d in dates])
    for m in np.unique(periods):
        days = np.flatnonzero(periods==m)
        for a in range(len(ASSETS)):
            losses = np.argwhere(classes[days,:,a]==0)
            if not len(losses):
                continue
            d,i = days[losses[:,0]],losses[:,1]
            free = np.ones(len(d),dtype=bool)
            for idx,j in np.argwhere(starts[days,:,a]):
                b = days[idx]
                base = atr[b,j,a]
                if base<=0:
                    continue
                distances = np.abs(atr[d,i,a]/base-1.)
                valid = free & (d!=b) & (distances<=.10)
                if not valid.any():
                    continue
                k = np.argmin(np.where(valid,distances,np.inf))
                free[k]=False
                yield (b,j,a),(d[k],i[k],a)


def top(prob,eligible):
    ids = np.flatnonzero(eligible)
    chosen = ids[np.argsort(-prob.ravel()[ids],kind="stable")[:int(np.ceil(len(ids)*.01))]]
    mask = np.zeros_like(eligible)
    mask.ravel()[chosen] = True
    return mask


def stats(sample,group,mask,classes,y,prob):
    n = int(mask.sum())
    return [sample,group,n,int(mask.any((1,2)).sum()),int((classes[mask]==2).sum()),int((classes[mask]==0).sum()),
            *([float(v[mask].mean()) for v in (classes==2,classes==0,prob[...,2],prob[...,0],y)]
              if n else [None]*5)]


def evidence():
    with corpus() as data:
        t,y,c = data["t"],data["y"],data["classes"]
        atr = data["x"][t>=LEFT,:,:,NAMES.index("atr14")]
    use = t>=LEFT
    np.testing.assert_array_equal(t[use],DATES)
    truth,labels = y[use],c[use]
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        scores,p = data["USDC"],data["prob"]
        np.testing.assert_array_equal(data["t"],DATES)
    actual = np.zeros_like(truth,dtype=bool)
    for row in read("trades.csv",OUT):
        if row["quote"]=="USDC" and row["scenario"]=="normal":
            when = row["decision"]
            actual[(stamp(when[:10])-LEFT)//DAY,int(when[11:13])*4+int(when[14:])//15,ASSETS.index(row["asset"])] = True
    high = np.zeros_like(actual)
    valid = np.ones_like(actual)
    policy = (scores>0)&(np.arange(len(ASSETS))==scores.argmax(axis=2)[:,:,None])
    if np.any(actual & ~policy):
        raise ValueError("Entered opportunity not in policy")
    results = []
    for m,start,stop in folds():
        dates = (DATES>=start)&(DATES<stop)
        fit = t+DAY<start
        np.testing.assert_allclose(scores[dates],decide(p[dates],values(c[fit],y[fit])))
        mask = valid & dates[:,None,None]
        chosen = top(p[:,:,:,2],mask)
        high |= chosen
        for name,ids in (("all",mask),("top_1pct",chosen),("policy",mask&policy),("bought",mask&actual)):
            results.append(stats(m,name,ids,labels,truth,p))
    for period,dates in (("all",DATES>=LEFT),("2025",DATES<stamp("2026-01-01")),("2026",DATES>=stamp("2026-01-01"))):
        for name,ids in (("all",valid),("top_1pct",high),("policy",policy),("bought",actual)):
            results.append(stats(period,name,ids&dates[:,None,None],labels,truth,p))
    save_csv(OUT/"recognition.csv","period group examples days big_wins big_losses win_rate loss_rate predicted_win predicted_loss net_bp",results)
    pairs = []
    for win,loss in hard_pairs(labels,atr,DATES):
        def date(row):
            return utc(int(DATES[row[0]])+int(row[1])*900000)
        def margin(row):
            return p[row][2]-p[row][0]
        pairs.append([ASSETS[win[2]],date(win),date(loss),atr[win],atr[loss],truth[win],truth[loss],
                      p[win][2],p[loss][2],margin(win),margin(loss)])
    save_csv(OUT/"matched.csv","asset winner loser atr_win atr_loss net_win_bp net_loss_bp p_win p_loss_case margin_win margin_loss",pairs)
    def hit(a,b):
        return float(np.mean([(r[a]>r[b])+.5*(r[a]==r[b]) for r in pairs]))
    summary = dict(pairs=len(pairs),win_ranking=hit(7,8),margin_ranking=hit(9,10),
                   method="First winning episode observation vs one unused large loss on another day of the same month and asset, ATR within 10 percent. Post-hoc only.",
                   scores=digest(OUT/"scores.npz"),source=digest(Path(__file__)))
    atomic(OUT/"pairs.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    replay(OUT,sources())
    audit(OUT)
    evidence()
    evaluate((("51",OUT),),OUT/"attribution")
