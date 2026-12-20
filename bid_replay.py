"""Reconcile the minute screen with second candles. No extrapolation of sales at the limit."""
import csv
import math

from bid_ticks import load,requests,WINDOW
from btc_lead_delay import calendar
from daily_switch import evaluate
from engine import Costs
from evening_bid import executor,choose,execute,OUT,RULES
from exit_sensitivity import resample,sensitivity
from exits import MARKETS
from market import utc
from premium_combined import paired
from prior_drop import cases
from prior_size import sizing
from regime_test import START,END
from report import save_csv
from seconds import COUNT,reconcile
from spot_archive import months

MODES=("original","delayed","far","touch","below")


def caps(ticks,bars):
    """Keep either seconds with a trade below the threshold or seconds fully below."""
    if len(ticks)!=WINDOW:
        raise ValueError("Missing second observations")
    for i in range(0,WINDOW,COUNT):
        j=2+i//60
        reconcile(ticks[i:i+COUNT],bars[j:j+COUNT//60])
    limit=RULES["far"]
    threshold=bars[0][3]*(1-limit.discount)*(1-limit.penetration)
    touch,below=[],[]
    for i in range(0,WINDOW,60):
        block=ticks[i:i+60]
        for series,col in ((touch,2),(below,1)):
            series.append(math.fsum(s[4]-s[7] for s in block if s[col]<threshold))
        if not 0<=below[-1]<=touch[-1]<math.inf:
            raise ValueError("Invalid sell turnover")
    return touch,below


def prepare(bars,plan):
    needed={(o.pair,t) for group in plan for t,batch,policy in group if policy
            for o in batch if choose(bars[o.pair,t],MARKETS[0],"far")[2]=="passive"}
    jobs=requests()
    if needed!={(o.pair,o.time) for o in jobs}:
        raise ValueError("Potential dates and second requests differ")
    volumes={"touch":{},"below":{}}
    rows=[]
    for o in jobs:
        key=o.pair,o.time
        b=bars[key]
        high,low=caps(load(o),b)
        volumes["touch"][key],volumes["below"][key]=high,low
        for j,(a,z) in enumerate(zip(high,low,strict=True),2):
            rows.append([utc(o.time)[:10],o.pair,j,b[0][3]*(1-RULES["far"].discount),b[j][4]-b[j][7],a,z])
    save_csv(OUT/"seconds.csv","day pair minute limit sell_usdt touch_usdt below_usdt",rows)
    return volumes


def isolated(plan,bars,volumes,market):
    """Matched 125 USDT trials keep compounding and later primary decisions out of the comparison."""
    for group in plan:
        for t,batch,policy in group:
            if not policy:
                continue
            o,=batch
            key=o.pair,t
            for mode in MODES:
                rule="far" if mode in volumes else mode
                v=volumes[mode].get(key,()) if mode in volumes else None
                _,(qty,paid,price,sold,i,reason,left),k,route=execute(
                     bars[key],125.,o.capacity,policy,market,rule,v)
                if left or paid>125.+1e-8:
                    raise ValueError("Invalid or unsettled matched purchase")
                yield [market.label,mode,utc(t)[:10],o.pair,route,k,qty,price,paid,sold,sold-paid,reason,i]


def costs(pairs,market,mode):
    """Keep the original fills and remove fees and slippage for attribution only."""
    c=Costs(slip=market.slip)
    sample=[r for r in pairs if r[:2]==[market.label,mode]]
    days={r[2] for r in sample}
    if not sample or len(days)!=len(sample):
        raise ValueError("Missing or repeated isolated bids")
    for r in sample:
        factor=(1+c.fee) if r[4]=="passive" else c.buy
        if not math.isclose(r[6]*r[7]*factor,r[8],abs_tol=1e-8):
            raise ValueError("Price and debit differ")
    actual=math.fsum(r[8] for r in sample)
    raw=math.fsum(r[6]*r[7] for r in sample)
    proceeds=math.fsum(r[9] for r in sample)
    fees=actual-actual/(1+c.fee)+proceeds/(1-c.fee)-proceeds
    slip=actual/(1+c.fee)-raw+proceeds/c.sell-proceeds/(1-c.fee)
    gross=proceeds/c.sell-raw
    net=math.fsum(r[10] for r in sample)
    if not math.isclose(gross-fees-slip,net,abs_tol=1e-7):
        raise ValueError("Cost breakdown mismatch")
    return [market.label,mode,len(days),sum(r[8]>0 for r in sample),actual,gross,fees,slip,net,
            gross/(raw+proceeds/c.sell)*10000]


def run():
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"],r["rule"]):r for r in csv.DictReader(file)}
    idx=resample(len(list(months(START,END))))
    rows,changes,trades,pairs=[],[],[],[]
    source=cases()
    for expected in ("full","recent"):
        label,left,right,plan,trend,bars,_=next(source)
        if label!=expected:
            raise ValueError("Unexpected evaluation period")
        if label=="full":
            volumes=prepare(bars,plan)
            print("Validated second windows",len(volumes["below"]),flush=True)
        for market in MARKETS[:2]:
            history={}
            for mode in MODES:
                rule="far" if mode in volumes else mode
                parts=history[mode]=[]
                log=[]
                result,_=evaluate(plan,trend,bars,market,left,right=right,parts=parts,
                                  extra_executor=executor(rule,log,volumes.get(mode)),
                                  size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Unsettled order or missed primary")
                keys=label,market.label,mode
                if mode not in volumes:
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(refs[keys][k]),abs_tol=1e-9):
                            raise ValueError("Changed baseline "+k)
                delta,robust=paired(history["original"],parts)
                buys=sum(r[6]>0 for r in log)
                passive=sum(r[6]>0 and r[2]=="passive" for r in log)
                net=math.fsum(r[8] for r in log)
                rows.append([*keys,*result[:7],buys,passive,sum(r[8]>0 for r in log),net,delta,robust])
                trades.extend([*keys,*r] for r in log)
                print(*keys,*result[:2],buys,passive,round(net,2),
                      *(f"{v:+.3%}" for v in (result[4],result[6],delta,robust)),flush=True)
                if label=="full" and mode in volumes:
                    for other in ("original","delayed"):
                        a,b=calendar(history[other]),calendar(parts)
                        changes.append([market.label,mode,other,*sensitivity(a,b,idx)])
            if label=="full":
                pairs.extend(isolated(plan,bars,volumes,market))
    save_csv(OUT/"checked.csv","period market rule active wins losses net cagr dd evening_net buys passive "
             "evening_wins pnl relative ex3",rows)
    save_csv(OUT/"sensitivity.csv","market rule reference delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)
    save_csv(OUT/"checked-ledger.csv","period market rule day pair route minute qty price paid sold pnl reason end",trades)
    save_csv(OUT/"checked-matched.csv","market rule day pair route minute qty price paid sold pnl reason last",pairs)
    save_csv(OUT/"costs.csv","market rule dates buys paid gross fees slippage net max_cost_bp",
             [costs(pairs,market,mode) for market in MARKETS[:2] for mode in MODES])


if __name__=="__main__":
    run()
