"""Decisions at midnight UTC for an intraday momentum sleeve. No orders are routed."""
from dataclasses import dataclass, replace
from concurrent.futures import ThreadPoolExecutor
import json
import math

import market
from btc_strength import strength
from daily_policy import SYMBOLS
from confirmation import volume_ratio
from spot_archive import ASSETS, DAY
from trend_shape import scores, select


@dataclass(frozen=True)
class Regime:
    weekly: float
    monthly: float
    leaders: tuple[str,...]
    recent: tuple[str,...]=()
    week_score: float | None = None
    month_score: float | None = None
    fast_leader: str | None = None

    @property
    def strong(self):
        return (self.rising and self.week_score is not None and self.month_score is not None
                and self.week_score>1 and self.month_score>1)

    @property
    def rising(self):
        return self.weekly>.05 and self.monthly>.10


def classify(btc, pairs):
    """btc contains yesterday's close and the closes 7 and 30 days before it.
    pairs maps each symbol to yesterday's close and the one 7 days before it.
    """
    if len(btc)!=3 or len(pairs)<2 or any(len(closes)!=2 for closes in pairs.values()):
        raise ValueError("Missing daily inputs")
    values=[*btc,*(x for prices in pairs.values() for x in prices)]
    if not all(0<x<math.inf for x in values):
        raise ValueError("Invalid daily close")
    weekly=(btc[0]-btc[1])/btc[1]
    monthly=(btc[0]-btc[2])/btc[2]
    scores={name:latest/prior-1 for name,(latest,prior) in pairs.items()}
    ranked=sorted(scores,key=lambda a:(-scores[a],a))
    chosen=tuple(a for a in ranked[:2] if scores[a]>0) if weekly>.05 and monthly>.10 else ()
    return Regime(weekly,monthly,chosen)


def daily_closes(asset,day):
    start=day-31*DAY
    rows=market.get("klines",symbol=asset+"USDT",interval="1d",
                    startTime=start,endTime=day-1,limit=31)
    if not isinstance(rows,list) or len(rows)!=31:
        raise ValueError("Chybí denní historie.")
    closes=[]
    for i,r in enumerate(rows):
        if (not isinstance(r,list) or len(r)<7 or r[0]!=start+i*DAY
                or r[6]!=start+(i+1)*DAY-1):
            raise ValueError("Neplatný čas denní svíčky.")
        price=float(r[4])
        if not 0<price<math.inf:
            raise ValueError("Chybná závěrečná cena.")
        closes.append(price)
    return closes


def fast_leader(base,series):
    """Leader of five liquid markets before midnight, outside the primary growth regime."""
    if (base.strong or base.weekly<=.05 or base.monthly<=0 or base.week_score is None
            or base.week_score<=1 or base.month_score is None):
        return None
    moves={a:series[a][-1]/series[a][-8]-1 for a in ("BTC",*SYMBOLS)}
    return min(moves,key=lambda a:(-moves[a],a))


def today(db,now):
    """Freeze the classification once per UTC day. Store its raw inputs for review."""
    day=now//DAY*DAY
    db.execute("CREATE TABLE IF NOT EXISTS daily_regime(day INTEGER PRIMARY KEY,closes TEXT)")
    row=db.execute("SELECT closes FROM daily_regime WHERE day=?",(day,)).fetchone()
    if row:
        series=json.loads(row[0])
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            series=dict(zip(ASSETS,pool.map(lambda a:daily_closes(a,day),ASSETS)))
        with db:
            db.execute("INSERT OR IGNORE INTO daily_regime VALUES(?,?)",(day,json.dumps(series)))
    btc=series["BTC"]
    base=classify((btc[-1],btc[-8],btc[-31]),{a:(v[-1],v[-8]) for a,v in series.items()})
    result=strength(btc)
    base=replace(base,week_score=result.week,month_score=result.month)
    base=replace(base,fast_leader=fast_leader(base,series))
    if not base.leaders:
        return base
    return replace(base,recent=select({a:scores(v[-8:]) for a,v in series.items()},"recent"))


def daily_turnover(asset,day):
    if asset not in ASSETS or day%DAY:
        raise ValueError("Chybná měna nebo začátek dne.")
    start=day-8*DAY
    raw=market.get("klines",symbol=asset+"USDT",interval="1d",
                   startTime=start,endTime=day-1,limit=8)
    if not isinstance(raw,list) or len(raw)!=8:
        raise ValueError("Chybí denní obrat.")
    result=[]
    for i,r in enumerate(raw):
        if (not isinstance(r,list) or len(r)<8 or int(r[0])!=start+i*DAY
                or int(r[6])!=start+(i+1)*DAY-1 or not 0<float(r[7])<math.inf):
            raise ValueError("Neplatný denní obrat.")
        result.append(float(r[7]))
    return result


def confirmed(db,now,trend):
    """Keep the original ranking. Never promote a third asset or reallocate a failed slot."""
    if trend is None or not trend.leaders:
        return trend,{}
    day=now//DAY*DAY
    db.execute("CREATE TABLE IF NOT EXISTS daily_turnover(day INTEGER,asset TEXT,amounts TEXT,"
               "PRIMARY KEY(day,asset))")
    ratios={}
    for asset in trend.leaders:
        row=db.execute("SELECT amounts FROM daily_turnover WHERE day=? AND asset=?",(day,asset)).fetchone()
        if row:
            amounts=json.loads(row[0])
        else:
            amounts=daily_turnover(asset,day)
            with db:
                db.execute("INSERT OR IGNORE INTO daily_turnover VALUES(?,?,?)",(day,asset,json.dumps(amounts)))
        ratios[asset]=volume_ratio(amounts)
        if not 0<ratios[asset]<math.inf:
            raise ValueError("Chybný poměr obratů.")
    kept=tuple(a for a in trend.leaders if ratios[a]>1)
    return Regime(trend.weekly,trend.monthly,kept),ratios
