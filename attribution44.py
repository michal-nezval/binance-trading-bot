"""Paired opportunities. Retrospective diagnostics only, no portfolio or model selection."""
from pathlib import Path
import json
import numpy as np
from split42 import (BASE, OUT as SPLIT, SPEC, ASSETS, DAY, END, LAST, PLAN, LEFT, RIGHT,
                     digest, load, months, rates, stamp, targets, verify, save_csv, lower_priority, atomic)

OUT = Path("reports/attribution44")
SPAN = 28
N = 5000
METRICS = ("net","other_pairs","pair_advantage","market","prior_market","timing_advantage","no_slip",
           "chosen_fill_pct","other_fill_pct","equal_size_price","quantity_effect")


def daily(scores,returns,size,gross):
    n = len(scores)
    if (returns.shape!=(n+SPAN,LAST,len(ASSETS)) or size.shape!=scores.shape or gross.shape!=scores.shape
            or not all(np.isfinite(v).all() for v in (scores,returns,size,gross))):
        raise ValueError("Invalid panels")
    asset = np.argmax(scores,axis=2)
    selected = scores.max(axis=2)>0
    r = returns[SPAN:]
    def pick(values):
        return np.take_along_axis(values,asset[:,:,None],axis=2)[:,:,0]
    chosen = pick(r)
    others = (r.sum(axis=2)-chosen)/(len(ASSETS)-1)
    market = returns.mean(axis=2)
    prior = np.lib.stride_tricks.sliding_window_view(market[:-1],SPAN,axis=0).mean(axis=-1)
    market = market[SPAN:]
    # Value the same base quantity at the same unadjusted prices, with fees on both legs.
    _,_,buy,sell = rates("normal")
    fee = PLAN["fee"]
    no_slip = pick(size)/buy*((10000.+pick(gross))*(1-fee)-10000.*(1+fee))
    # Post-hoc attribution. Rescale both realized returns to the smaller filled
    # amount of each pair, without changing either exit path or forecasting its size.
    own = pick(size)
    peer = (size.sum(axis=2)-own)/(len(ASSETS)-1)
    common = np.minimum(own[:,:,None],size)
    equal = (common*(pick(gross)[:,:,None]-gross)).sum(axis=2)*sell/buy/(len(ASSETS)-1)
    components = np.stack((chosen,others,chosen-others,market,prior,market-prior,no_slip,
                           100*own,100*peer,equal,chosen-others-equal),axis=2)
    return np.column_stack((selected.sum(axis=1),(components*selected[:,:,None]).sum(axis=1)))


def intervals(days):
    if len(days)<SPAN or days[:,0].sum()==0:
        raise ValueError("Insufficient sample")
    n = len(days)
    rng = np.random.default_rng(4400)
    # Sum whole blocks, then one truncated block to keep the exact sample length.
    extended = np.concatenate((days,days[:SPAN]))
    prefix = np.vstack((np.zeros(days.shape[1]),extended.cumsum(0)))
    k,m = divmod(n,SPAN)
    starts = rng.integers(0,n,size=(N,k+1))
    sums = (prefix[starts[:,:k]+SPAN]-prefix[starts[:,:k]]).sum(1)
    sums += prefix[starts[:,-1]+m]-prefix[starts[:,-1]]
    valid = sums[:,0]>0
    bounds = np.quantile(sums[valid,1:]/sums[valid,:1],[.025,.975],axis=0)
    return days[:,1:].sum(axis=0)/days[:,0].sum(),bounds,int(valid.sum())


def evaluate(candidates,out):
    """Compare additional plan40-compatible score archives without overwriting the control."""
    lower_priority()
    out.mkdir(exist_ok=True,parents=True)
    meta = verify()
    size,gross,net,clock = [],[],[],[]
    for m in months("2024-12",END):
        with load(meta,"USDC",m) as block:
            y = block["y"]
            f,g = targets(block["day"],y)
            clock.extend(stamp(m+"-01")+np.arange(len(y),dtype=np.int64)*DAY)
            size.append(f)
            gross.append(g)
            net.append(y)
    t = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
    np.testing.assert_array_equal(clock[-len(t)-SPAN:],np.arange(LEFT-SPAN*DAY,RIGHT,DAY,dtype=np.int64))
    y = np.concatenate(net)[-len(t)-SPAN:]
    f,g = np.concatenate(size)[-len(t):],np.concatenate(gross)[-len(t):]
    rows = []
    hashes = {}
    for name,path in candidates:
        sha = digest(path/"scores.npz")
        if sha!=json.loads((path/"training.json").read_text())["scores"] or (name=="40" and sha!=SPEC["baseline_scores"]):
            raise ValueError("Changed predictions")
        hashes[name] = sha
        with np.load(path/"scores.npz",allow_pickle=False) as archive:
            np.testing.assert_array_equal(archive["t"],t)
            values = daily(archive["USDC"],y,f,g)
        for label,use in (("all",t>=LEFT),("2025",t<stamp("2026-01-01")),("2026",t>=stamp("2026-01-01"))):
            days = values[use]
            if not days[:,0].sum():
                rows.append([name,label,"no_signals",0,0,"",None,None,None,0])
                continue
            avg,bounds,n = intervals(days)
            for metric,mean,(low,high) in zip(METRICS,avg,bounds.T):
                unit = "pct" if metric.endswith("_pct") else "bp"
                rows.append([name,label,metric,int(days[:,0].sum()),int(np.count_nonzero(days[:,0])),unit,mean,low,high,n])
    save_csv(out/"paired.csv","model period metric opportunities active_days unit mean p025 p975 draws",rows)
    atomic(out/"result.json",json.dumps(dict(plan=json.loads(Path("plan44.json").read_text()),scores=hashes,
           extra="Post-hoc equal filled size and quantity attribution was added after the initial comparison.",
           source=digest(Path(__file__)),paired=digest(out/"paired.csv")),indent=2))


if __name__=="__main__":
    evaluate((("40",BASE),("42",SPLIT)),OUT)
