"""One prespecified hourly reversal regression with the unchanged account 27 policy."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import math
import numpy as np

from periodic27 import (ROOT,SOURCE,STEP,ASSETS,YEARS,NAMES,CAPITAL,BUFFER,edge,
                        replay,digest,utc,stamp,lower_priority,atomic,save_csv)
from periodic27_data import aggregate
from spot_archive import months
import usdc28

OUT = Path("reports/hour29")
H = 16


def target(times,fills):
    p = fills[:,:,0,0]
    valid = (fills[:,:,0,2]>0).all(1)
    if np.any(np.diff(times)<STEP):
        raise ValueError("Reordered time series")
    usable = valid[:-H]&valid[H:]&(times[H:]-times[:-H]==H*STEP)
    result = np.full(p.shape,np.nan)
    idx = np.flatnonzero(usable)
    result[idx] = 10000*(p[idx+H]/p[idx]-1)
    return result


def fit(x,y):
    """Balanced cross-sections make the common and relative regressors orthogonal."""
    if x.shape!=y.shape or x.ndim!=2 or len(x)==0 or not np.isfinite(x+y).all():
        raise ValueError("Require complete training panels")
    m = x.mean(axis=1,keepdims=True)
    d = x-m
    centered = m-m.mean()
    def slope(a):
        denom = np.square(a).sum()
        return min(0.,float(np.sum(a*(y-y.mean()))/denom)) if denom else 0.
    b = slope(np.broadcast_to(centered,x.shape))
    c = slope(d)
    return float(y.mean()-b*m.mean()),b,c


def components(x,coeff):
    a,b,c = coeff
    m = x.mean(axis=1,keepdims=True)
    return np.broadcast_to(b*m,x.shape),c*(x-m)


def train(t,x,fills):
    y = target(t,fills)
    result = {}
    for year in YEARS:
        start = stamp(f"{year}-01-01")
        window = (t>=stamp(f"{year-2}-01-01")) & (t+H*STEP+120000<start)
        use = window & np.isfinite(x).all(1) & np.isfinite(y).all(1)
        result[year] = fit(x[use],y[use])
        print(year,int(use.sum()),result[year],flush=True)
    return result


def usdc_month(m):
    raw = np.stack([usdc28.read(a,m) for a in ASSETS])
    bars,fills = aggregate(raw)
    return stamp(m+"-01")+np.arange(len(bars),dtype=np.int64)*STEP,bars,fills


def usdc():
    with ProcessPoolExecutor(2,initializer=lower_priority) as pool:
        blocks = list(pool.map(usdc_month,months("2025-12",usdc28.END)))
    t,b,f = (np.concatenate(a) for a in zip(*blocks))
    x = 10000*np.log(b[3:-1,:,3]/b[:-4,:,0])
    return t[4:],x,b[3:-1,:,3],f[4:]


def report(quote,t,x,marks,fills,coeff):
    if not np.isfinite(x).all() or np.any(np.diff(t)!=STEP):
        raise ValueError("Missing signal inputs")
    common,relative,scores = [np.full(x.shape,np.nan) for _ in range(3)]
    for year,params in coeff.items():
        test = (t>=stamp(f"{year}-01-01"))&(t<stamp(f"{year+1}-01-01"))
        common[test],relative[test] = components(x[test],params)
        scores[test] = params[0]+common[test]+relative[test]
    np.savez_compressed(OUT/(quote+".npz"),t=t,common=common,relative=relative,
                        scores=scores,actual=target(t,fills),volume=fills[:,:,0,2])
    summary,orders,trades,annual = [],[],[],[]
    for name,delay,slip in (("normal",1,BUFFER),("late",3,BUFFER),("costly",1,.0015)):
        buys,tx,curve,held,dd,missed = replay(t,scores,marks,fills,delay=delay,slip=slip)
        orders.extend([[name,*r] for r in buys])
        trades.extend([[name,*r] for r in tx])
        active = len({r[0]//86400000 for r in buys})
        n = len(t)//96
        if t[0]%86400000 or n*96!=len(t):
            raise ValueError("Incomplete days")
        daily = np.diff(curve[::96])
        net = float(curve[-1]-CAPITAL)
        if not math.isclose(daily.sum(),net,abs_tol=1e-8):
            raise ValueError("Inconsistent daily returns")
        recent = curve[-1]-curve[np.searchsorted(t,stamp("2026-01-01"))]
        # Extra 10 bp per side on unchanged entry/exit notionals (including final mark).
        turnover = sum(r[3] for r in buys)+sum(r[7]+r[8] for r in tx)
        if held is not None:
            turnover+=buys[-1][3]+net-sum(r[8] for r in tx)
        summary.append([quote,name,len(t),active,len(buys),len(tx),sum(r[8]>0 for r in tx),
                        net,recent,net-max(0.,daily.max()),dd,missed,ASSETS[held] if held is not None else "",
                        net-.001*turnover])
        for year in YEARS:
            ids = np.flatnonzero((t>=stamp(f"{year}-01-01"))&(t<stamp(f"{year+1}-01-01")))
            if len(ids):
                annual.append([quote,name,year,curve[ids[-1]+1]-curve[ids[0]],int(sum(scores[ids].max(1)>edge(slip)))])
        print(*summary[-1][:10],flush=True)
    save_csv(OUT/f"{quote}-entries.csv","mode time asset price cost score share",orders)
    save_csv(OUT/f"{quote}-exits.csv","mode start end asset reason hours price exit cost pnl share",trades)
    return summary,annual


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = json.loads((ROOT/"history.json").read_text())
    if meta["sha"]!=digest(ROOT/"history.npz") or meta["code"]!=SOURCE:
        raise ValueError("Rebuild history")
    with np.load(ROOT/"history.npz",allow_pickle=False) as history:
        if tuple(history["names"])!=NAMES or tuple(meta["assets"])!=ASSETS:
            raise ValueError("Feature mismatch")
        t,marks,fills = (history[k] for k in ("t","marks","fills"))
        x = history["x"][:,:,NAMES.index("r60")].astype(float)*10000
    coeff = train(t,x,fills)
    atomic(OUT/"coefficients.json",json.dumps(coeff,indent=2))
    use = t>=stamp("2024-01-01")
    summary,annual = report("USDT",t[use],x[use],marks[use],fills[use],coeff)
    # One cross-market check. No fitting on USDC or searching for alternative thresholds.
    t,x,marks,fills = usdc()
    use = t>=stamp("2026-01-01")
    more,other = report("USDC",t[use],x[use],marks[use],fills[use],coeff)
    save_csv(OUT/"summary.csv","quote mode checks days_with_buys buys exits wins net net_2026 ex_best_day dd_pct missed open extra_10bp_per_side",summary+more)
    save_csv(OUT/"annual.csv","quote mode year net above_costs",annual+other)
    atomic(OUT/"manifest.json",json.dumps(dict(history=meta["sha"],usdc=digest(usdc28.ROOT/"manifest.json"),
           source=digest(Path(__file__)),policy=digest(Path("periodic27.py")),fit_quote="USDT"),indent=2))


if __name__=="__main__":
    main()
