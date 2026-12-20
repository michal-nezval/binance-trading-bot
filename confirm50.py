"""Separate follow-up test of positive price confirmation with the same BTC forecasts."""
from pathlib import Path
import json
import math
import numpy as np
from refit49 import OUT as BASE,replay
from trail48 import DATES,DAY,END,PLAN,LAST,stamp,months,save_csv,verify,load,check,digest,atomic,rates,uncertainty
from verify40 import read
from timing45 import BTC,exclusive,score

OUT = Path("reports/confirm50")
RULES = json.loads(Path("plan50.json").read_text())


def sources():
    return {f:digest(Path(f)) for f in ("confirm50.py","plan50.json","refit49.py",str(BASE/"scores.npz"),
                                        str(BASE/"targets.npz"),"trail48.py","replay40.py")}


def confirm(p,closes):
    if p.shape!=closes.shape or p.shape[1]!=LAST or not np.isfinite(closes).all():
        raise ValueError("Invalid close alignment")
    accepted = np.zeros_like(p)
    keep = (p[:,1:]>0)&(p[:,:-1]>0)&(closes[:,1:]>closes[:,:-1])
    accepted[:,1:] = np.where(keep,p[:,1:],0.)
    return accepted


def filtered():
    meta = verify()
    check(digest(BASE/"scores.npz")==RULES["scores"],"Refit has changed")
    out = {}
    with np.load(BASE/"scores.npz",allow_pickle=False) as archive:
        np.testing.assert_array_equal(archive["t"],DATES)
        for q in ("USDC","USDT"):
            series = []
            for m in months("2024-12",END):
                with load(meta,q,m) as data:
                    series.append(data["bars"][:,BTC,3])
            # At quarter i the previous close is the end of bar i-1.
            close = np.concatenate(series)[-len(DATES)*96-1:-1].reshape(-1,96)[:,:LAST]
            out[q] = exclusive(confirm(archive[q][:,:,BTC],close))
    return out


def diagnostics():
    costs,opportunities = [],[]
    day_values = []
    with np.load(BASE/"targets.npz",allow_pickle=False) as data:
        actual = score(data["size"][-len(DATES):],data["gross"][-len(DATES):])
    for path in (BASE,OUT):
        chosen = np.zeros_like(actual,dtype=bool)
        trades = [r for r in read("trades.csv",path) if r["quote"]=="USDC" and r["scenario"]=="normal"]
        rows = [r for r in read("days.csv",path) if r["quote"]=="USDC" and r["scenario"]=="normal"]
        np.testing.assert_array_equal([stamp(r["day"]) for r in rows],DATES)
        day_values.append(np.array([float(r["net"]) for r in rows]))
        for r in trades:
            when = r["decision"]
            chosen[(stamp(when[:10])-DATES[0])//DAY,int(when[11:13])*4+int(when[14:])//15] = True
        _,_,buy,_ = rates("normal")
        for group in ("all","2025","2026","trail","risk","close"):
            part = [r for r in trades if group in ("all",r["decision"][:4],r["reason"])]
            gross = math.fsum(float(r["proceeds_before_costs"])-float(r["cost"])/buy for r in part)
            net = math.fsum(float(r["net"]) for r in part)
            costs.append([path.name,group,len(part),gross,gross-net,net])
        with np.load(path/"scores.npz",allow_pickle=False) as data:
            pred = data["USDC"][:,:,BTC]
        for label,mask in (("positive",pred>0),("entered",chosen),("not_entered",(pred>0)&~chosen)):
            opportunities.append([path.name,label,int(mask.sum()),pred[mask].mean() if mask.any() else None,
                                  actual[mask].mean() if mask.any() else None])
    save_csv(OUT/"costs.csv","model group trades gross costs net",costs)
    save_csv(OUT/"opportunities.csv","model group count score_per_filled_bp net_per_requested_bp",opportunities)
    save_csv(OUT/"difference.csv","delta p025 p975",[uncertainty(day_values[1]-day_values[0])])


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    file = OUT/"scores.npz"
    np.savez_compressed(file,t=DATES,**filtered())
    atomic(OUT/"training.json",json.dumps(dict(spec=RULES,trainer=sources(),scores=digest(file)),indent=2))
    benchmark, = [r for r in read("simulation.csv",BASE) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    replay(OUT,OUT.name,sources,RULES,benchmark)
    diagnostics()


if __name__=="__main__":
    main()
