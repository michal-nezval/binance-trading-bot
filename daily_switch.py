"""Exit an evening position when a primary signal arrives, then recheck available cash."""
import csv
import math
from dataclasses import replace

from daily_fit import OUT
from daily_frequency import extra_orders,merge,window
from daily_policy import EVENING_WEIGHT,TAKE
from daily_target import metrics
from engine import CAPITAL
from exits import Exit,MARKETS,simulate
from market import STEP,utc
from minute_spot import MINUTE
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from risk_policy import record_stop,reduced_today
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate
from technicals import guarded_budget
from weekly_policy import weekday


def schedule(base,extras,switch,*,policies=None):
    orders,added=merge(base,extras)
    primary={t//DAY:t for t in base}
    for t,batch in orders.items():
        if t not in added:
            yield [(t,batch,None)]
            continue
        following=primary.get(t//DAY) if switch else None
        exit_rule=(policies or {}).get(t,Exit("extra",lead=30,target=TAKE))
        if following is None:
            yield [(t,batch,exit_rule)]
        elif following==t+STEP:
            # A primary signal is already observable when the extra buy comes due.
            yield [(following,base[following],None)]
        else:
            signal=(following-t-STEP)//MINUTE
            if signal<=0:
                raise ValueError("Invalid replacement time")
            yield [(t,batch,replace(exit_rule,switch_signal=signal)),
                   (following,base[following],None)]


def evaluate(plan,trend,bars,market,left,*,parts=None,separate=False,extra_executor=None,base_executor=None,
             right=LAST,independent_impulse=False,trim_days=None,size_rule=None,allow_extra=None,
             select_day=None,reset_on_impulse=True,skip_impulse_after_stop=False,week_filter=None):
    if right<=left:
        raise ValueError("Invalid daily replay interval")
    cash=peak=CAPITAL
    dd=0.
    stops,carry={},{}
    daily,ledger,extra={},[],{}
    primary_count=switches=missed=unfinished=active=0
    last_filled_slot=None
    monday=None
    for groups in plan:
        if not left<=groups[0][0]<right:
            continue
        if week_filter is not None:
            day=groups[0][0]//DAY
            start=day-weekday(day)
            if monday is None or monday<start:
                monday,week_open=start,cash
            elif start<monday:
                raise ValueError("Out-of-order weekly replay")
        if select_day is not None:
            day=groups[0][0]//DAY
            groups=select_day(day,last_filled_slot)
            if not groups:
                continue
            if any(t//DAY!=day for t,_,_ in groups):
                raise ValueError("Selected a different trading day")
        initial=cash
        d=utc(groups[0][0])[:10]
        bought=False
        for i,(t,batch,policy) in enumerate(groups):
            is_extra=policy is not None
            if is_extra and allow_extra and not allow_extra(t,policy.name,last_filled_slot):
                continue
            bucket=is_extra if separate else None
            if independent_impulse and is_extra and policy.name=="impulse":
                bucket="impulse"
            if skip_impulse_after_stop and is_extra and policy.name=="impulse":
                if len(batch)!=1:
                    raise ValueError("Cooldown gate requires one trend candidate")
                if reduced_today(stops,carry,(bucket,batch[0].pair),t//DAY):
                    continue
            if week_filter is not None and is_extra and not week_filter(t,policy.name,week_open,cash):
                continue
            if not is_extra:
                primary_count+=1
            orders=[]
            for o in batch:
                key=(bucket,o.pair)
                reduced=reduced_today(stops,carry,key,t//DAY) or (trim_days is not None and (t//DAY,o.pair) in trim_days)
                weight=o.weight*.5 if reduced else o.weight
                if size_rule and not reduced:
                    weight=size_rule(o,is_extra,len(batch))
                    if not 0<=weight<=.35:
                        raise ValueError("Invalid daily position size")
                orders.append((replace(o,weight=weight),bars[o.pair,t]))
            if size_rule and math.fsum(o.weight for o,_ in orders)>.6+1e-10:
                raise ValueError("Allocation exceeds portfolio limit")
            curves=[]
            executor=(extra_executor if is_extra else base_executor) or simulate
            stats,trades,_=executor([(t,orders)],policy or trend.get(t,Exit("time",lead=30)),market,
                                    budget=guarded_budget,capital=cash,record=lambda _,c:curves.append(c))
            for value in curves[0]:
                peak=max(peak,value)
                dd=max(dd,1-value/peak)
            for r in trades:
                if r[7]=="stop":
                    record_stop(stops,carry,(bucket,r[0]),t//DAY)
                bought|=r[3]>0
                switches+=int(r[7]=="switch")
                ledger.append([d,int(is_extra),r[0],r[1],r[2],r[5],r[7],r[8],r[9]])
            unfinished+=stats[8]
            if stats[2] and (reset_on_impulse or not is_extra or policy.name!="impulse"):
                # Skips never postpone a weekly entry. In the independent-clock
                # experiment only ordinary primary and fallback buys reset it.
                last_filled_slot=t
            if is_extra:
                extra[d]=stats[4]
            if parts is not None:
                parts.append((d,policy.name if is_extra else "base",stats[4],stats[2]))
            cash=float(curves[0][-1])
            # Only use proceeds of fully settled positions. Never fund two orders simultaneously.
            if i+1<len(groups) and (stats[8] or any(r[2]>=utc(groups[i+1][0]) for r in trades)):
                missed+=1
                break
        active+=int(bought)
        daily[d]=cash/initial-1
    wins,losses,net,*_=metrics(daily)
    if not math.isclose(CAPITAL+math.fsum(r[-1] for r in ledger),cash,abs_tol=1e-6):
        raise ValueError("Cash does not match settled trades")
    rate=(cash/CAPITAL)**(365.2425*DAY/(right-left))-1
    # Keep every losing day even if fewer than three days made money. The result
    # must not depend on whether an empty day was represented by an explicit zero.
    cut=sorted([*daily.values(),0.,0.,0.])[:-3]
    return [active,wins,losses,net,rate,dd,metrics(extra)[2],primary_count,switches,missed,unfinished,
            math.prod(1+x for x in cut)-1],ledger


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    extras=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in extras:
        bars[o.pair,o.time]=window(o,data)
    with (OUT/"targets.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file)
              if r["rule"]=="evening" and float(r["target"])==TAKE}
    rows,trades=[],[]
    for switch in (False,True):
        plan=list(schedule(base,extras,switch))
        for market in MARKETS:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                result,log=evaluate(plan,trend,bars,market,start)
                if not switch and (market.label,label) in refs:
                    ref=refs[market.label,label]
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-10):
                            raise ValueError("Reference mismatch: "+k)
                rows.append([int(switch),market.label,label,*result])
                if label=="full":
                    trades.extend([int(switch),market.label,*r] for r in log)
                print(switch,market.label,label,result[:2],*(f"{v:+.2%}" for v in result[4:7]),
                      result[7:11],flush=True)
    save_csv(OUT/"switch.csv","switch market period active wins losses net cagr dd extra_net "
             "original_signals forced_exits missed unfinished ex3",rows)
    save_csv(OUT/"switch_trades.csv","switch market day extra pair entry_utc last_sale_utc paid "
             "reason residual pnl",trades)


if __name__=="__main__":
    run()
