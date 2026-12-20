"""Causal selection of a daily paper trade. No numerical packages needed for live scoring."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

from market import STEP,utc
from spot_archive import DAY
from weekly_policy import MIDNIGHT,EXTENSION,DYNAMIC,EXTENSION_LABEL,MIDNIGHT_ACCOUNTS

SYMBOLS=("ETH","SOL","XRP","DOGE")
SLOTS=(0,16,32,48,64,78)
MODEL=Path("data/daily-model.json")
VERSION=1
HURDLE=.003
EVENING=78*STEP
EVENING_WEIGHT=.025
TAKE=.006
LABEL="Večerní výběr"
MIDNIGHT_LABEL="Půlnoční výběr"
QUICK_EXIT="Výběr zisku najednou"
PRIORITY={14:("priority","priority"),15:("dailyRetry","daily-retry"),16:("smallEvening","small-evening"),
          17:("quickProfit","quick-profit"),18:("weekly","weekly"),19:("weeklyEarly","weekly-early"),
          MIDNIGHT:("weeklyMidnight","weekly-midnight"),EXTENSION:("weeklyTrend","weekly-trend"),
          DYNAMIC:("weeklyDynamic","weekly-dynamic")}


def laggard(db,t,*,account=13):
    """Rank the four last closed 4h returns, with the same tie order as the replay."""
    if t%DAY!=(0 if account in MIDNIGHT_ACCOUNTS else EVENING):
        return None
    prices={(a,start):p for a,start,p in db.execute(
        "SELECT asset,t,c FROM quotes WHERE t IN (?,?)",(t-17*STEP,t-STEP))}
    moves={}
    for symbol in SYMBOLS:
        start=prices.get((symbol,t-17*STEP))
        end=prices.get((symbol,t-STEP))
        if not (start and end and 0<start<math.inf and 0<end<math.inf):
            return None
        moves[symbol]=end/start-1
    return min(moves,key=moves.get)


def closed_days(db,account=13,*,settled_before=None):
    """Count a multi-asset entry once and only after all of its sales have settled."""
    days={}
    entries={}
    for t,asset,side,qty,pnl,reason in db.execute(
            "SELECT t,asset,side,qty,pnl,reason FROM fills WHERE account=? ORDER BY rowid",(account,)):
        if side=="BUY":
            if asset in entries:
                # A second fill increases the open quantity of this position.
                row,left,kind=entries[asset]
                entries[asset]=(row,left+qty,kind)
                continue
            day=utc(t)[:10]
            kind=("extension" if reason.startswith(EXTENSION_LABEL) else
                  "midnight" if reason.startswith(MIDNIGHT_LABEL) else
                  "evening" if reason.startswith(LABEL) else "base")
            row=days.setdefault(day,dict(kind=kind,open=0,net=0.,last=t,evening=0.,midnight=0.,base=0.,extension=0.))
            if row["kind"]!=kind:
                row["kind"]="base+extension" if row["kind"]=="extension" and account==EXTENSION else "both"
            entries[asset]=(row,qty,kind)
            row["open"]+=1
        elif side=="SELL":
            row,left,kind=entries[asset]
            row["net"]+=pnl
            row[kind]+=pnl
            row["last"]=t
            if left-qty<1e-12:
                row["open"]-=1
                del entries[asset]
            else:
                entries[asset]=(row,left-qty,kind)
    return [[d,r["kind"],r["net"],utc(r["last"])]+([r["base"],r["evening"]+r["midnight"]] if account in PRIORITY else [])
            +([r["extension"]] if account==EXTENSION else [])
            for d,r in days.items() if not r["open"] and (settled_before is None or d<settled_before)]


def paired_exits(db):
    """Compare settled evening lots with identical asset and entry timestamp, per USDT spent."""
    closed={16:{},17:{}}
    pending={}
    for account,t,asset,side,qty,value,reason in db.execute(
            "SELECT account,t,asset,side,qty,value,reason FROM fills "
            "WHERE account IN (16,17) AND side IN ('BUY','SELL') ORDER BY rowid"):
        key=account,asset
        if side=="BUY" and reason.startswith(LABEL):
            pending[key]=[t,qty,value,0.,0,False]
        elif side=="SELL" and key in pending:
            row=pending[key]
            row[1]-=qty
            row[3]+=value
            row[4]+=1
            row[5]|=reason==QUICK_EXIT
            if row[1]<1e-12:
                closed[account][row[0],asset]=(row[2],row[3]/row[2]-1,row[4],row[5])
                del pending[key]
    for t,asset in sorted(closed[16].keys() & closed[17].keys(),reverse=True):
        a,gain,n,_=closed[16][t,asset]
        b,other,m,quick=closed[17][t,asset]
        yield [utc(t),asset,a,b,n,m,int(quick),gain,other,(other-gain)*10000,t]


def describe(closes,ratio,buy_share):
    if len(closes)!=97 or not all(0<x<math.inf for x in closes):
        raise ValueError("Missing daily prices")
    if not (0<=buy_share<=1 and 0<=ratio<math.inf):
        raise ValueError("Invalid daily volume")
    moves=tuple(math.log(closes[-1]/closes[-1-k])/s for k,s in
                ((1,.005),(4,.01),(16,.02),(96,.04)))
    return (*moves,math.log(max(.01,ratio)),(buy_share-.5)*8)


def features(values,symbol,slot):
    if symbol not in SYMBOLS or slot not in SLOTS:
        raise ValueError("Unknown decision")
    q,h,f,d,volume,flow=values[symbol]
    bq,bh,bf,bd=values["BTC"][:4]
    variables=(q,h,f,d,volume,flow,bq,bh,bf,bd,h-bh,f-bf,d-bd,
               abs(q),abs(h),abs(f),abs(d),flow*h,volume*h,h*d,bd*bf,h*bd)
    if not all(math.isfinite(x) for x in variables):
        raise ValueError("Invalid model input")
    return (*[max(-4.,min(4.,x)) for x in variables],
            *(float(slot==k) for k in SLOTS),*(float(symbol==a) for a in SYMBOLS))


@dataclass(frozen=True)
class Model:
    cutoff: int
    intercept: float
    weights: tuple

    def score(self,x):
        return self.intercept+math.fsum(w*v for w,v in zip(self.weights,x,strict=True))

    def choose(self,t,values):
        if t<self.cutoff or t%STEP:
            raise ValueError("Invalid time for this daily model")
        slot=t%DAY//STEP
        scores={a:self.score(features(values,a,slot)) for a in SYMBOLS}
        if not all(math.isfinite(x) for x in scores.values()):
            raise ValueError("Non-finite score")
        symbol=max(scores,key=scores.get)
        return symbol,scores[symbol]


def signal(t,score):
    """Always allow the final daily opportunity even when no forecast covers costs."""
    return score>HURDLE or t%DAY==SLOTS[-1]*STEP


def read_model(path=MODEL):
    row=json.loads(path.read_text(encoding="utf-8"))
    if row["version"]!=VERSION or row["cutoff"]%DAY:
        raise ValueError("Invalid daily model")
    return Model(row["cutoff"],row["intercept"],tuple(row["weights"]))
