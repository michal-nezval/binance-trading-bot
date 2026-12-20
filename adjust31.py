"""Use only settled out-of-training forecasts to calibrate account 27."""
from pathlib import Path
import csv
import json
import math
import numpy as np

from calibration30 import (ASSETS, DAY, MODELS, ROOT, NAMES, STEP, START, END, panel,
                           predict, digest, stamp, months, lower_priority, atomic,
                           save_csv, targets, replay, CAPITAL, edge, usdc28, OUT as CONTROL)
from periodic27 import FEE, LIMIT, STOP, costs, utc

OUT = Path("reports/adjust31")
PLAN = json.loads(Path("plan31.json").read_text())
CFG = PLAN["calibration"]


def shrink(x,y):
    denom = np.sum(x*x)
    if not denom:
        return 0.
    return float(np.clip(np.sum(x*y)/denom,0.,1.))


def coefficients(t,p,y,start):
    mask = ((t>=start-CFG["past_days"]*DAY)&(t+CFG["label_delay_minutes"]*60000<start)
            &np.isfinite(y).all(1)&np.isfinite(p).all(1))
    if mask.sum()<CFG["min_complete_rows"]:
        raise ValueError("Too few mature cross-sections")
    x,z = p[mask],y[mask]
    px,py = x.mean(1,keepdims=True),z.mean(1,keepdims=True)
    return int(mask.sum()),int(t[mask][-1]),shrink(px,py),shrink(x-px,z-py)


def apply(p,b,c):
    common = p.mean(1,keepdims=True)
    return b*common+c*(p-common)


def fit(meta):
    with np.load(ROOT/"history.npz",allow_pickle=False) as data, \
            np.load(MODELS/"predictions.npz",allow_pickle=False) as original:
        t,p = original["t"],original["scores"]
        ids = data["t"]>=stamp("2024-01-01")
        np.testing.assert_array_equal(data["t"][ids],t)
        if np.any(np.diff(t)!=STEP) or tuple(data["names"])!=NAMES:
            raise ValueError("Discontinuous training data")
        y = targets(data["fills"][ids])
        np.testing.assert_allclose(y,data["y"][ids],equal_nan=True)
        # Verify the calibration year as well as both evaluation years.
        import lightgbm as lgb
        path = MODELS/"model-2024.txt"
        if digest(path)!=meta["weights"]["2024"]:
            raise ValueError("2024 model mismatch")
        model = lgb.Booster(model_file=str(path))
        use = t<START
        x = data["x"][ids][use].reshape(-1,len(NAMES))
        np.testing.assert_allclose(model.predict(x,num_threads=2),p[use].ravel(),atol=1e-8,rtol=0.)
    result = {}
    for month in months(PLAN["start"][:7],PLAN["end_exclusive"][:7]):
        start = stamp(month+"-01")
        result[start] = coefficients(t,p,y,start)
    save_csv(OUT/"slopes.csv","month observations last_signal_utc common relative",
             [[utc(s)[:7],n,utc(last),b,c] for s,(n,last,b,c) in result.items()])
    return result,t,p


def adjust(t,p,params):
    result = np.full_like(p,np.nan,dtype=float)
    starts = list(params)
    for s,e in zip(starts,starts[1:]+[END]):
        ids = (t>=s)&(t<e)
        result[ids] = apply(p[ids],*params[s][-2:])
    if not np.isfinite(result).all():
        raise ValueError("Missing out-of-sample scores")
    return result


def diagnostics(q,t,y,base,new):
    index = np.arange(len(t))
    original,decision = base.argmax(1),new.argmax(1)
    selected = base.max(1)>edge()
    accepted = new.max(1)>edge()
    rows = []
    # If relative shrinkage is zero, all assets tie. Evaluate the symbol that
    # the policy actually selects. Preserve the old same-symbol comparison too.
    for label,mask,best in (("original",selected,original),
                            ("retained",selected&accepted,decision),
                            ("retained_original_asset",selected&accepted,original),
                            ("removed",selected&~accepted,original),
                            ("added",~selected&accepted,decision)):
        raw = base[index,best]
        observed = y[index,best]
        revised = new[index,best]
        use = mask & np.isfinite(observed)
        def avg(a):
            return float(a[use].mean()) if use.any() else None
        def rmse(a):
            return math.sqrt(avg(np.square(a-observed))) if use.any() else None
        rows.append([q,label,int(mask.sum()),int(use.sum()),avg(raw),avg(revised),avg(observed),
                     rmse(raw),rmse(revised),len(set(t[use]//DAY))])
    return rows


def exclude(t,fills,days):
    # Account 27 uses the prior minute's turnover only to size new buys.
    # Retain scores, prices and execution volume, including for overnight sales.
    if not days:
        return fills
    result = fills.copy()
    result[np.isin(t//DAY,days),:,:,1] = 0.
    return result


def simulate(q,t,p,m,f,scenario,rule):
    delay,slip = PLAN["scenarios"][scenario]
    buys,tx,curve,held,dd,missed = replay(t,p,m,f,delay=delay,slip=slip)
    net = float(curve[-1]-CAPITAL)
    if held is None and not math.isclose(net,math.fsum(r[8] for r in tx),abs_tol=1e-7):
        raise ValueError("Unbalanced ledger")
    pnl = {}
    for r in tx:
        day = r[0]//DAY
        pnl[day] = pnl.get(day,0.)+r[8]
    top = sorted(pnl,key=pnl.get,reverse=True)[:3]
    after = None
    open_after = None
    if rule=="adjusted":
        revised,_,reduced,left,_,_ = replay(t,p,m,exclude(t,f,top),delay=delay,slip=slip)
        if any(b[0]//DAY in top for b in revised):
            raise ValueError("Excluded purchase")
        after = float(reduced[-1]-CAPITAL)
        open_after = left is not None
    recent = curve[-1]-curve[np.searchsorted(t,stamp("2026-01-01"))]
    gross = sum(r[7]/costs(slip)[0]*(r[6]/r[5]-1) for r in tx)
    closed_net = math.fsum(r[8] for r in tx)
    values = dict(quote=q,policy=rule,scenario=scenario,days=len({r[0]//DAY for r in buys}),
        buys=len(buys),exits=len(tx),wins=sum(r[8]>0 for r in tx),gross_closed=gross,
        costs_closed=gross-closed_net,net=net,net_2026=recent,dd_pct=dd,ex3=after,
        open=ASSETS[held] if held is not None else "",open_ex3=open_after,missed=missed,
        large_buys=sum(r[-1]>.01 for r in buys),large_sales=sum(r[-1]>.01 for r in tx),
        removed=" ".join(utc(d*DAY)[:10] for d in top) if rule=="adjusted" else "")
    return values,tx


def passed(base,v):
    return bool(v["days"]>=PLAN["min_entry_days"] and v["dd_pct"]<PLAN["max_drawdown_pct"]
            and min(v["net"],v["net_2026"],v["ex3"])>0 and v["net"]>base["net"]
            and not v["open"] and not v["open_ex3"])


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = json.loads((CONTROL/"inputs.json").read_text())
    if (meta["history"]!=digest(ROOT/"history.npz") or meta["usdc"]!=digest(usdc28.ROOT/"manifest.json")
            or any(digest(Path(n))!=h for n,h in meta["sources"].items())
            or (FEE,LIMIT,STOP,CAPITAL)!=(PLAN["fee"],.0125,.03,10000.)
            or (START,END)!=(stamp(PLAN["start"]),stamp(PLAN["end_exclusive"]))):
        raise ValueError("Control inputs changed")
    with (CONTROL/"simulation.csv").open() as f:
        control = {r["quote"]:r for r in csv.DictReader(f)}
    params,prior,stored = fit(dict(weights=meta["models"]))
    summary,diagnostic,trades,checks = [],[],[],{}
    for q in (PLAN["reference"],PLAN["primary"]):
        t,x,m,f = panel(q)
        np.testing.assert_array_equal(t,np.arange(START,END,STEP))
        p = predict(t,x,meta["models"])
        if q=="USDT":
            np.testing.assert_allclose(p,stored[(prior>=START)&(prior<END)],rtol=0,atol=1e-8)
        new = adjust(t,p,params)
        diagnostic.extend(diagnostics(q,t,targets(f),p,new))
        for scenario in PLAN["scenarios"]:
            base,old = simulate(q,t,p,m,f,scenario,"original")
            if scenario=="normal" and (abs(base["net"]-float(control[q]["net"]))>1e-7
                                       or base["buys"]!=int(control[q]["buys"])):
                raise ValueError("Original result mismatch")
            newrow,tx = simulate(q,t,new,m,f,scenario,"adjusted")
            checks[q+"-"+scenario] = passed(base,newrow)
            summary.extend([base,newrow])
            trades.extend([[q,scenario,*r] for r in tx])
            print(q,scenario,base["net"],newrow,flush=True)
    save_csv(OUT/"simulation.csv"," ".join(summary[0]),[list(r.values()) for r in summary])
    save_csv(OUT/"errors.csv","quote selection candidates valid original_bp adjusted_bp actual_bp rmse_original rmse_adjusted days",diagnostic)
    save_csv(OUT/"exits.csv","quote scenario start_ms end_ms asset reason hours entry_px exit_px cost net share",trades)
    atomic(OUT/"result.json",json.dumps(dict(checks=checks,passed=all(checks.values()),
            plan=PLAN,control=meta,source=digest(Path(__file__))),indent=2))


if __name__=="__main__":
    main()
