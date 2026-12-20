"""First five-minute BTC impulse per UTC day. Match all four alternative markets by time."""
import csv
import math
from dataclasses import replace

import numpy as np

from btc_minute_check import OUT
from daily_policy import SYMBOLS,EVENING,EVENING_WEIGHT
from daily_shock import quarantined
from engine import CAPITAL
from exits import Exit,MARKETS,fill
from market import STEP,stamp,utc
from minute_spot import ROOT,START,END,MINUTE
from regime_minute import month
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY,months

LEVELS=(.005,.01,.02)
HOLD=(5,30,210)
MODES=(*MARKETS,replace(MARKETS[0],label="immediate",delay=0))
STOP=EVENING//MINUTE


def excluded():
    with (OUT/"archives.csv").open(encoding="utf-8") as file:
        checked=list(csv.DictReader(file))
    if [r["month"] for r in checked]!=list(months(START,END)):
        raise ValueError("Incomplete BTC verification")
    for r in checked:
        checksum=(ROOT/("BTCUSDT-1m-"+r["month"]+".zip.CHECKSUM")).read_text().split()[0]
        if checksum!=r["sha256"]:
            raise ValueError("Changed BTC source")
    with (OUT/"differences.csv").open(encoding="utf-8") as file:
        rows=list(csv.DictReader(file))
    if len(rows)!=sum(int(r["differences"]) for r in checked):
        raise ValueError("BTC discrepancy count changed")
    days={stamp(r["time_utc"][:10]) for r in rows}
    return quarantined()|days|{d+DAY for d in days}


def detect(btc,*,fall=False):
    """Decision d is made using minutes through d-1. Compare five minutes to the prior hour."""
    if btc.shape!=(1440,8) or not np.isfinite(btc[:STOP]).all():
        raise ValueError("Incomplete BTC window")
    d=np.arange(65,STOP+1)
    change=btc[d-1,3]/btc[d-6,3]-1
    vol,buy=np.pad(btc[:,[5,7]].T.cumsum(1),((0,0),(1,0)))
    turnover=vol[d]-vol[d-5]
    typical=(vol[d-5]-vol[d-65])/12
    buyers=buy[d]-buy[d-5]
    liquid=(turnover>0)&(typical>0)
    pressure=(turnover>=2*typical)&((buyers<.45*turnover) if fall else (buyers>.55*turnover))
    impulse=-change if fall else change
    for level in LEVELS:
        for rule,mask in (("price",liquid),("flow",liquid&pressure)):
            hits=np.flatnonzero(mask&(impulse>=level))
            if len(hits):
                i=int(hits[0])
                yield rule,level,int(d[i]),change[i],turnover[i]/typical[i],buyers[i]/turnover[i]


def rank(raw,d):
    if not 65<=d<=STOP or raw.shape!=(4,1440,8):
        raise ValueError("Invalid spot grid")
    move=raw[:,d-1,3]/raw[:,d-6,3]-1
    if not np.isfinite(move).all():
        raise ValueError("Unknown preceding prices")
    # Equal returns use the declared order ETH, SOL, XRP, DOGE.
    return [(int(j),move[j]) for j in np.argsort(move,kind="stable")]


def execution_bars(raw,d):
    op,hi,lo,cl,base,quote,_,buy=raw[d:d+244].T
    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
    bars=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
    if len(bars)!=244 or not np.isfinite(bars).all():
        raise ValueError("Missing execution window")
    return bars


def replay(raw,d,cap):
    bars=execution_bars(raw,d)
    if not math.isfinite(cap):
        raise ValueError("Invalid purchase limit")
    for mode in MODES:
        for h in HOLD:
            # The time exit starts at min(hold+delay, end-30). Supply a matching end.
            policy=Exit("btc",hold=h+mode.delay if h==210 else h)
            marks,trade=fill(bars,CAPITAL*EVENING_WEIGHT,cap,policy,mode)
            qty,paid,price,sold,last,reason,residual=trade
            if not math.isclose(sold-paid,marks[-1],abs_tol=1e-8):
                raise ValueError("Unreconciled impulse trade")
            yield [mode.label,h,mode.delay,last,paid,sold,reason,residual,marks[-1]]


def run(fall=False):
    folder=OUT/"fall" if fall else OUT
    folder.mkdir(exist_ok=True,parents=True)
    a=panel()
    blocked=excluded()
    print("Blocked days",sum(FIRST<=day<LAST for day in blocked),flush=True)
    signals,ledger=[],[]
    for m in months(START,END):
        btc=month("BTC",m)
        alts=[month(s,m) for s in SYMBOLS]
        for off in range(0,len(btc),1440):
            day=stamp(m+"-01")+off*MINUTE
            if day in blocked:
                continue
            picks=list(detect(btc[off:off+1440],fall=fall))
            if not picks:
                continue
            raw=np.stack([x[off:off+1440] for x in alts])
            if not np.isfinite(raw).all():
                raise ValueError("Missing alternative market")
            cache={}
            for rule,threshold,d,rise,volume,share in picks:
                t=day+d*MINUTE
                k=(t-ORIGIN)//STEP
                for position,(j,change) in enumerate(rank(raw,d),1):
                    symbol=SYMBOLS[j]
                    prev=a[4,POOL.index(symbol),k-96:k]
                    if not np.isfinite(prev).all():
                        raise ValueError("Missing capacity input")
                    cap=min(.01*np.quantile(prev,.25),.02*prev[-1]/15)
                    key=[rule,threshold,utc(t),position,symbol]
                    signals.append([*key,rise,volume,share,change,rise-change,cap])
                    if (d,j) not in cache:
                        cache[d,j]=list(replay(raw[j],d,cap))
                    ledger.extend([*key,*row] for row in cache[d,j])
        if m.endswith("-12"):
            print(m,len(signals)//4,"events",flush=True)
    labels="rule threshold decision_utc rank asset "
    save_csv(folder/"signals.csv",labels+"btc_return volume_multiple taker_share asset_return lag capacity",signals)
    save_csv(folder/"trades.csv",labels+"market hold delay sale_offset paid proceeds reason residual pnl",ledger)
    print("Replayed",len(signals)//4,"events",len(ledger),"individual scenarios",flush=True)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--fall",action="store_true")
    run(parser.parse_args().fall)
