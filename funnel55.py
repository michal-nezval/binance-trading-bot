"""Separate unexecuted forecast differences from actual simulated trade changes."""
import json
import numpy as np
from minute55 import BASE,OUT,PREVIOUS,DATES,ASSETS,check,digest
from winners51 import corpus,save_csv
from verify40 import read
from market import utc
from intraday40 import STEP,TICKET


def forecasts(folder):
    source = folder/"scores.npz"
    check(digest(source)==json.loads((folder/"training.json").read_text())["scores"],"Changed model")
    with np.load(source,allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        return data["USDC"]


def trades(folder):
    return {(r["decision"],r["asset"]):(float(r["net"]),float(r["budget"])) for r in read("trades.csv",folder)
            if r["quote"]=="USDC" and r["scenario"]=="normal"}


def main():
    base,a,b = map(forecasts,(BASE,PREVIOUS,OUT))
    best = (base>0)&(np.arange(len(ASSETS))==base.argmax(2)[...,None])
    with corpus() as f:
        use = f["t"]>=DATES[0]
        np.testing.assert_array_equal(f["t"][use],DATES)
        y,c = f["y"][use],f["classes"][use]
    with53,with55 = a>0,b>0
    check(not ((with53|with55)&~best).any(),"Additional candidate")
    ledger53,ledger55 = trades(PREVIOUS),trades(OUT)
    rows = []
    for i,j,h in zip(*np.where(best)):
        key = utc(int(DATES[i])+int(j)*STEP),ASSETS[h]
        old,new = [l.get(key,(None,None)) for l in (ledger53,ledger55)]
        rows.append([*key,int(with53[i,j,h]),int(with55[i,j,h]),c[i,j,h],y[i,j,h],
                     old[0],new[0],old[1],new[1]])
    for index,ledger in [(6,ledger53),(7,ledger55)]:
        check(sum(r[index] is not None for r in rows)==len(ledger),"Trade outside candidates")
        for r in rows:
            if r[index] is not None:
                check(r[index-4] and 0<r[index+2]<=TICKET,"Trade without an accepted signal or invalid budget")
                if r[index+2]==TICKET:
                    check(abs(r[index]-r[5]*TICKET/10000)<1e-6,"Execution mismatch")
    save_csv(OUT/"funnel.csv","decision asset accepted53 accepted55 class standalone_bp net53 net55 budget53 budget55",rows)
    summary = []
    for name,mask in [("51",best),("53",with53),("55",with55),("both",with53&with55),
                      ("only53",with53&~with55),("only55",with55&~with53)]:
        summary.append([name,int(mask.sum()),*np.bincount(c[mask],minlength=3)])
    save_csv(OUT/"candidates.csv","model candidates adverse other large_wins",summary)
    print(summary)


if __name__=="__main__":
    main()
