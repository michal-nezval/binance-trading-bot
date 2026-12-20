"""Export the archived winner inputs and out-of-sample paired cases for inspection."""
import numpy as np
from winners51 import corpus,LEFT,DATES,ASSETS,NAMES,save_csv,utc,stamp,folds
from examples51 import episodes,SWITCH
from ungroup53 import OUT,pairs


def describe(t,index):
    day,quarter,a = index
    return ["USDC" if t[day]>=stamp(SWITCH+"-01") else "USDT",
            utc(int(t[day])+int(quarter)*900000),ASSETS[a]]


def main():
    with corpus() as data:
        t,x,y,c = data["t"],data["x"],data["y"],data["classes"]
    starts = episodes(c)
    # Asset is already present as a ticker, give its numerical code a separate column.
    header = "quote decision asset net_bp episode_start "+" ".join("asset_code" if k=="asset" else k for k in NAMES)
    save_csv(OUT/"winner_inputs.csv",header,
             ([*describe(t,k),y[k],int(starts[k]),*x[k]] for k in zip(*np.where(c==2))))
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        rank = data["rank"]
        np.testing.assert_array_equal(data["t"],DATES)
    x,y,c = x[t>=LEFT],y[t>=LEFT],c[t>=LEFT]
    matched = pairs(c,x,DATES)
    w,l = (tuple(ids.T) for ids in np.asarray(matched).transpose(1,0,2))
    metrics = ("r15","r60","r240","r1440","atr14","rsi14","bollinger_z","volume","buy_share","flow_hour",
               "btc_hour","breadth","relative_4h","dispersion")
    indices = [NAMES.index(k) for k in metrics]
    def row(j,kind,k):
        return [j,kind,*describe(DATES,k),y[k],rank[k],*x[k][indices]]
    save_csv(OUT/"paired_inputs.csv","pair_id outcome quote decision asset net_bp rank "+" ".join(metrics),
             (row(j,kind,k) for j,(win,loss) in enumerate(matched,1) for kind,k in (("win",win),("adverse",loss))))
    stats = []
    for k,i in zip(metrics,indices):
        a,b = x[w][:,i],x[l][:,i]
        stats.append([k,np.median(a),np.median(b),np.median(a-b),np.mean((a>b)+.5*(a==b))])
    save_csv(OUT/"profiles.csv","feature winner_median adverse_median median_difference fraction_higher",stats)
    by_fold = []
    for month,start,stop in folds():
        use = (DATES[w[0]]>=start)&(DATES[w[0]]<stop)
        if not np.all((DATES[l[0]][use]>=start)&(DATES[l[0]][use]<stop)):
            raise ValueError("Pairs cross folds")
        hit = (rank[w]>rank[l])+.5*(rank[w]==rank[l])
        by_fold.append([month,int(use.sum()),float(hit[use].mean())])
    save_csv(OUT/"folds.csv","first_month pairs correct",by_fold)


if __name__=="__main__":
    main()
