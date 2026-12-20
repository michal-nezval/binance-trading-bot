"""Offline opportunity generation on closed bars. No exchange or account access."""
import os
if __name__ in ("__main__","__mp_main__"):
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from market import utc,stamp
from minute_spot import read,EXCLUDED,START,MINUTE
from models26 import inputs,lower_priority
from partial26 import FOLDER,MONTH,DATES
from report import save_csv,atomic
from spot_archive import months,ASSETS,DAY
from ws_minutes import signals,simulate,Rule,N,CAPITAL,LIMIT,FEE,BUFFER

OUT = Path("reports/regime26/waves")
SETUPS = ("market_flush","isolated_flush","compression","pullback")
EXITS = ("hour","swing")
FRICTION = {"base":Rule("base"),"late":Rule("late",delay=3),"costly":Rule("costly",slip=.0015)}
VALIDATION = "2025-01"
RECENT = "2026-11"
END = "2027-01"


def detect(raw):
    """Produce (last closed minute, asset) in chronological and then rank order."""
    x = raw.reshape(len(ASSETS),-1,5,8)
    if x.shape[1]!=288:
        raise ValueError("Expected one UTC day")
    close = x[:,:,-1,3]
    high,low = x[:,:,:,1].max(2),x[:,:,:,2].min(2)
    vol,buy = x[:,:,:,5].sum(2),x[:,:,:,7].sum(2)
    # t is a closed five-minute bucket. No new signals after 22:50 UTC.
    t = np.arange(24,274)
    def prior(a,n):
        return sliding_window_view(a,n,axis=1)[:,t-n]
    c,prev = close[:,t],close[:,t-1]
    h,l = prior(high,6).max(2),prior(low,6).min(2)
    top = prior(high,24).max(2)
    floor = np.minimum(low[:,t],prior(low,2).min(2))
    typical = prior(vol,24).mean(2)
    active = (prior(vol,24).min(2)>0)&(vol[:,t]>0)&(typical>0)
    demand = buy[:,t]>=.53*vol[:,t]
    turnover = vol[:,t]/np.maximum(typical,1.)
    impulse = c/prev-1
    change = c/close[:,t-6]-1
    breadth = (change>0).sum(axis=0)
    fall = 1-floor/h
    bounce = c/floor-1
    panic = (fall>=.02).sum(axis=0)>=5
    recovery = active & (impulse>0) & (bounce>=.005) & (c<h*.99) & (fall>=.03)
    recovery &= (np.maximum(vol[:,t],prior(vol,2).max(2))>=2*typical)
    # Use the most dislocated asset, once it stops dropping.
    broad = recovery & panic & (impulse[0]>=0)
    single = recovery & ~panic & (change[0]>-.008) & (change<np.median(change,axis=0)-.018)
    # Break from a quiet range into high turnover, with broader participation.
    breakout = active & demand & (h/l-1<.012) & (c>h*1.002) & (turnover>=2.5) & (breadth>=5)
    # Former leader reclaims its one-hour volume-weighted price after a pullback.
    quote = prior(vol,12).sum(2)
    base = prior(x[:,:,:,4].sum(2),12).sum(2)
    vwap = quote/np.maximum(base,1e-12)
    trend = top/close[:,t-24]-1
    retest = active & demand & (trend>=.025) & (prev<vwap) & (c>=vwap) & (c<=top*.993)
    retest &= (close[0,t]>=close[0,t-24]) & (turnover>=1)
    result = {}
    for name,mask,rank in zip(SETUPS,(broad,single,breakout,retest),(fall,fall,turnover,trend),strict=True):
        indices = np.argwhere(mask)
        pairs = sorted((int(t[j])*5+4,-rank[a,j],int(a)) for a,j in indices)
        result[name] = [(i,a) for i,_,a in pairs]
    return result


def swing(raw,events,rule,cash,eligible):
    """Same execution and sizing as the original simulator, wider exit and 4h cap."""
    buy,sell = (1+FEE)*(1+rule.slip),(1-FEE)*(1-rule.slip)
    orders = []
    for i,a in events:
        if i+1<eligible:
            continue
        book = raw[a]
        entry = i+1+rule.delay
        eligible = entry+1
        cost = min(cash*LIMIT,.01*book[entry-1,5]*buy)
        if cost<10*buy or book[entry,5]<=0:
            continue
        price = book[entry,0]
        qty = cost/buy/price
        # Leave time to find an executable minute after the delayed sale.
        limit = min(entry+240,N-15)
        window = book[entry:limit]
        stop = (window[:,2]<=price*.98)&(window[:,5]>0)
        take = (window[:,3]*qty*sell>=cost*1.035)&(window[:,5]>0)
        hit = np.flatnonzero(stop|take)
        decision,reason = limit,"time"
        if len(hit):
            decision = entry+int(hit[0])+1
            reason = "stop" if stop[hit[0]] else "target"
        exit_at = decision+rule.delay
        while exit_at<N and book[exit_at,5]<=0:
            exit_at+=1
        if exit_at>=N:
            raise ValueError("Unverifiable exit")
        proceeds = qty*book[exit_at,0]*sell
        gross = proceeds/sell-cost/buy
        pnl = proceeds-cost
        cash+=pnl
        eligible = exit_at+30
        participation = max(cost/buy/book[entry,5],proceeds/sell/book[exit_at,5])
        orders.append([ASSETS[a],i+1,entry,decision,exit_at,reason,cost,proceeds,gross,pnl,participation])
        if len(orders)==3:
            break
    return orders,cash,eligible


def prepare_month(job):
    month,bad = job
    if month==MONTH:
        with np.load(FOLDER/(MONTH+".npz"),allow_pickle=False) as archive:
            if tuple(archive["assets"])!=ASSETS or tuple(archive["dates"])!=DATES:
                raise ValueError("Wrong interim archive")
            panel = archive["values"]
    else:
        panel = np.stack([read(a,month).reshape(-1,N,8) for a in ASSETS])
    start = stamp(month+"-01")
    flags = [signals(x)[0] for x in panel]
    days = []
    for j in range(panel.shape[1]):
        day = start+j*DAY
        if day in bad:
            continue
        raw = panel[:,j]
        if not np.isfinite(raw).all():
            raise ValueError("Unknown candle gap")
        events = detect(raw)
        events["original"] = sorted((int(i),a) for a,f in enumerate(flags) for i in np.flatnonzero(f[j]))
        days.append((day,events))
    return start,panel,days


def replay(first,end,pool,bad):
    # Independent portfolios, each initialized once at the beginning of the period.
    state,ledger,daily,signals_log,hashes = {},[],[],[],{}
    for start,panel,days in pool.map(prepare_month,[(m,bad) for m in months(first,end)]):
        month = utc(start)[:7]
        hashes[month] = sha256(panel.tobytes()).hexdigest()
        for day,events in days:
            raw = panel[:,(day-start)//DAY]
            date = utc(day)[:10]
            for name,options in events.items():
                if name!="original":
                    signals_log.extend([date,name,i+1,ASSETS[a]] for i,a in options)
                for exit_name,func in (("hour",simulate),("swing",swing)):
                    for mode,rule in FRICTION.items():
                        key = (name,exit_name,mode)
                        cash,ready = state.get(key,(CAPITAL,day))
                        orders,balance,until = func(raw,options,rule,cash,(ready-day)//MINUTE)
                        state[key] = balance,day+until*MINUTE
                        ledger.extend([[date,*key,*o] for o in orders])
                        daily.append([date,*key,len(options),len(orders),balance-cash])
        if month.endswith("-12"):
            print(month,"replayed",flush=True)
    return daily,ledger,signals_log,hashes


def stats(daily,ledger):
    result = []
    for key in sorted({tuple(r[1:4]) for r in daily}):
        days = [r for r in daily if tuple(r[1:4])==key]
        trades = [r for r in ledger if tuple(r[1:4])==key]
        net = np.array([r[-1] for r in days])
        closed = np.array([r[-2] for r in trades])
        equity = CAPITAL+np.cumsum(np.r_[0.,closed])
        dd = (1-equity/np.maximum.accumulate(equity)).max()*100
        if not np.isclose(closed.sum(),net.sum(),atol=1e-7):
            raise ValueError("Ledger mismatch")
        gross = sum(r[-3] for r in trades)
        used = sum(r[-5] for r in trades)
        result.append([*key,len(days),sum(r[-2]>0 for r in days),len(trades),int(sum(closed>0)),
                       gross,net.sum(),10000*net.sum()/used if used else None,
                       net.sum()-max(0.,net.max()),dd,sum(r[-1]>.01 for r in trades)])
    return result


def choose(daily,summary):
    """Require positive net after removing best day, under delay and cost stress."""
    eligible = {"cash":0.}
    for setup in SETUPS:
        for horizon in EXITS:
            group = [r for r in summary if r[:2]==[setup,horizon]]
            if {r[2] for r in group}!=set(FRICTION) or min(r[4] for r in group)<30:
                continue
            years = {}
            for d,s,h,m,_,_,pnl in daily:
                if (s,h,m)==(setup,horizon,"base"):
                    years[d[:4]] = years.get(d[:4],0.)+pnl
            if sum(v>0 for v in years.values())>=2 and min(r[10] for r in group)>0:
                eligible[setup+"_"+horizon] = float(min(r[10] for r in group))
    return max(eligible,key=eligible.get),eligible


def run():
    lower_priority()
    _,disputed = inputs()
    bad = set(EXCLUDED)|set(disputed)
    code = {p:sha256(Path(p).read_bytes()).hexdigest() for p in
            ("waves26.py","ws_minutes.py","minute_spot.py","partial26.py","ws_paper.py","liquidity.py")}
    info = dict(code=code,excluded=sorted(bad),assets=ASSETS,fee=FEE,buffer=BUFFER,limit=LIMIT,
                boundaries=[START,VALIDATION,RECENT,END],through=DATES[-1],data={})
    folder = OUT/sha256(json.dumps(info,sort_keys=True).encode()).hexdigest()[:16]
    folder.mkdir(parents=True,exist_ok=True)
    print(folder,flush=True)
    header = "setup horizon costs days active_days trades wins gross net bps_by_cost without_best_day closed_dd_pct participation_over_1pct"
    with ProcessPoolExecutor(2,initializer=lower_priority) as pool:
        for phase,first,end in (("dev",START,VALIDATION),("check",VALIDATION,RECENT),("recent",RECENT,END)):
            daily,ledger,signals_log,hashes = replay(first,end,pool,bad)
            info["data"].update(hashes)
            summary = stats(daily,ledger)
            if phase=="dev":
                chosen,eligible = choose(daily,summary)
                atomic(folder/"selection.json",json.dumps(dict(chosen=chosen,eligible=eligible),indent=2))
                print("Locked",chosen,flush=True)
            save_csv(folder/(phase+".csv"),header,summary)
            save_csv(folder/(phase+"-days.csv"),"day setup horizon costs events trades net",daily)
            save_csv(folder/(phase+"-signals.csv"),"day setup signal_min asset",signals_log)
            save_csv(folder/(phase+"-trades.csv"),"day setup horizon costs asset signal_min entry_min decision_min exit_min reason cost proceeds gross net participation",ledger)
            print(phase,len(daily)//len(summary),"days",flush=True)
    atomic(folder/"manifest.json",json.dumps(info,indent=2))


if __name__=="__main__":
    run()
