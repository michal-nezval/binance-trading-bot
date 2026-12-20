"""Reconcile monthly balances and compare continuous accounts with one BTC purchase."""
import csv
import json
import math
from datetime import date
from pathlib import Path

import numpy as np

from engine import CAPITAL,Costs
from exits import MARKETS
from market import STEP,stamp,utc
from regime_test import FIRST,LAST,ORIGIN,SPLIT
from report import atomic,save_csv
from rotation_data import panel,POOL
from spot_archive import DAY,months,following
from strength_plan import OUT


def read(name):
    with (OUT/name).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def losing_streak(rates):
    """Longest run of losing UTC dates. A missing day breaks the run."""
    best=None
    last=None
    for day,rate in sorted(rates.items()):
        stamp_day=date.fromisoformat(day).toordinal()
        if rate>=0:
            last=None
            continue
        if last!=stamp_day-1:
            start,length,factor=day,0,1.
        last=stamp_day
        length+=1
        factor*=1+rate
        if not best or length>best["length"]:
            best=dict(length=length,start=start,end=day,net=factor-1)
    return best


def paired_days(log,summary):
    """Reconstruct returns from each ledger, dropping identical dates in both comparisons."""
    pnl={"0":{},"1":{}}
    for r in log:
        days=pnl[r["switch"]]
        days[r["day"]]=days.get(r["day"],0.)+float(r["pnl"])
    rates={}
    for key,days in pnl.items():
        cash=CAPITAL
        rates[key]={}
        for day in sorted(days):
            rates[key][day]=days[day]/cash
            cash+=days[day]
        if not math.isclose(cash/CAPITAL-1,float(summary[key,"full"]["net"]),abs_tol=1e-10):
            raise ValueError("Daily switch ledger mismatch")
    dates=sorted(rates["0"].keys()|rates["1"].keys())
    ratio=sorted(((1+rates["1"].get(day,0))/(1+rates["0"].get(day,0)),day) for day in dates)
    if len(ratio)<4:
        raise ValueError("Daily sensitivity requires at least four days")
    return dict(streak=losing_streak(rates["1"]),day=ratio[-1][1],relative=[math.prod(v for v,_ in ratio[:len(ratio)-n])-1
                                          for n in (0,1,3)],
                rows=[[key,period,int(r["active"]),int(r["wins"]),float(r["cagr"]),
                       float(r["dd"]),float(r["extra_net"])]
                      for (key,period),r in summary.items()])


def switch_results(folder,mode):
    if not all((folder/f).exists() for f in ("switch.csv","switch_trades.csv")):
        return None
    with (folder/"switch.csv").open(encoding="utf-8") as file:
        summary={(r["switch"],r["period"]):r for r in csv.DictReader(file) if r["market"]==mode}
    with (folder/"switch_trades.csv").open(encoding="utf-8") as file:
        return paired_days((r for r in csv.DictReader(file) if r["market"]==mode),summary)


def adaptive_target_checks(folder,mode):
    root=folder/"adaptive-target"
    files=[root/(key+".csv") for key in ("summary","audit","sensitivity")]
    if not all(path.exists() for path in files):
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return {r["rule"]:r for r in csv.DictReader(file)
                    if r["market"]==mode and r.get("period","full")=="full"}
    account,fixed,stress=map(selected,files)
    items=[]
    for key in ("60","45","90","120","180","adaptive"):
        r,f,s=account[key],fixed[key],stress[key]
        gross,slip,fees,net=(float(f[k]) for k in ("gross","slip","fees","net"))
        if (not math.isclose(gross-slip-fees,net,abs_tol=1e-8)
                or not math.isclose(float(r["cagr"])-float(account["60"]["cagr"]),float(s["delta"]),abs_tol=1e-9)
                or int(r["active"])!=int(r["wins"])+int(r["losses"])
                or f["buys"]!=fixed["60"]["buys"]):
            raise ValueError("Inconsistent take-profit comparison")
        items.append([key,int(r["wins"]),int(r["active"]),float(r["cagr"]),float(r["dd"]),
                      int(f["wins"]),gross,slip,fees,net,float(s["p05"]),float(s["p95"])])
    return dict(rows=items,buys=int(fixed["60"]["buys"]),limit=float(fixed["hindsight"]["net"]),
                random=float(fixed["adaptive"]["random50"]))


def entry_model_checks(folder,mode):
    root=folder/"entry-clock/learn"
    files=[root/(key+".csv") for key in ("summary","random","diagnostic","risk","sensitivity")]
    if not all(path.exists() for path in files):
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    account,fixed,tests,risk,sensitivity=map(selected,files)
    stats={(r["period"],r["rule"]):r for r in account}
    fixed={r["rule"]:r for r in fixed}
    sensitivity={r["rule"]:r for r in sensitivity}
    paths={r["rule"]:r for r in risk if r["period"]=="test"}
    rows=[]
    for key in ("evening","random","average","adaptive","guard"):
        r=stats["test",key]
        f=fixed[key]
        if (not math.isclose(float(r["dd"]),float(paths[key]["dd"]),abs_tol=1e-10)
                or not math.isclose(float(r["cagr"])-float(stats["test","evening"]["cagr"]),
                                    float(sensitivity[key]["delta"]),abs_tol=1e-9)
                or sum(int(f["slot"+str(i)]) for i in range(6))!=int(f["dates"])):
            raise ValueError("Inconsistent learned clock replay")
        rows.append([key,int(r["wins"]),int(r["active"]),float(r["cagr"]),
                     float(stats["recent",key]["cagr"]),float(r["dd"]),float(paths[key]["daily_dd"]),
                     int(f["wins"]),int(f["buys"]),float(f["net"]),float(f["beats_random"])])
    stress=[[r["scenario"],float(r["xrp_25"]),float(r["dd"]),float(r["daily_dd"])]
            for r in tests if r["rule"]=="adaptive"]
    return dict(rows=rows,stress=stress,median=float(fixed["evening"]["uniform50"]))


def entry_clock_checks(folder,mode):
    root=folder/"entry-clock"
    files=[root/(key+".csv") for key in ("summary","common","potential","sensitivity")]
    if not all(path.exists() for path in files):
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    account,common,potential,stress=map(selected,files)
    stats={(r["scheduled_utc"],r["period"]):r for r in account}
    checks={(r["scheduled_utc"],r["period"]):r for r in common}
    limits={r["period"]:r for r in potential}
    base=float(stats["19:45","full"]["cagr"])
    rows=[]
    for r in sorted(stress,key=lambda r:r["scheduled_utc"]):
        hour=r["scheduled_utc"]
        full=stats[hour,"full"]
        pair=checks[hour,"full"]
        if int(pair["days"])!=int(limits["full"]["days"]) or not math.isclose(
                float(full["cagr"])-base,float(r["delta"]),abs_tol=1e-8):
            raise ValueError("Unreconciled entry timing")
        rows.append([hour,int(full["wins"]),int(full["active"]),float(full["cagr"]),
                     float(stats[hour,"recent"]["cagr"]),float(full["dd"]),float(full["extra_net"]),
                     float(pair["gross"]),float(pair["net"]),float(checks[hour,"equal"]["net"])])
    return dict(rows=rows,common=int(limits["full"]["days"]),equal=int(limits["equal"]["days"]),
                missed=int(limits["full"]["nonpositive"]))


def learned_exit_checks(folder,mode):
    root=folder/"exit-learning"
    files=[root/(key+".csv") for key in ("summary","bounds","hindsight","errors")]
    if not all(path.exists() for path in files):
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r.get("market",mode)==mode]
    account,bounds,grid,errors=map(selected,files)
    stats={(r["period"],r["rule"]):r for r in account}
    fixed={r["period"]:r for r in bounds}
    rows=[]
    for key in ("original","hour","mean","model","guard"):
        r=stats["full",key]
        rows.append([key,int(r["early"]),int(r["wins"]),int(r["active"]),float(r["cagr"]),
                     float(stats["recent",key]["cagr"]),float(r["dd"]),float(fixed["full"][key])])
    ceilings=[]
    for r in grid:
        period=r["period"]
        if period!="equal":
            for label,check in (("original","original"),("time_only","hindsight_only")):
                if not math.isclose(float(r[label]),float(fixed[period][check]),abs_tol=1e-7):
                    raise ValueError("Inconsistent historical ceiling")
        n,w=int(r["buys"]),int(r["joint_positive"])
        if not 0<=int(r["asset_positive"])<=w<=n<=int(r["dates"]):
            raise ValueError("Invalid hindsight counts")
        ceilings.append([period,n,n-w,*(float(r[k]) for k in ("original","time_only","asset_only","joint"))])
    metrics=next(r for r in errors if r["age"]=="0")
    return dict(rows=rows,ceilings=ceilings,count=int(metrics["predictions"]),
                error=float(metrics["model_rmse_bp"]),base=float(metrics["mean_rmse_bp"]))


def evening_time_checks(folder,mode):
    root=folder/"evening-time"
    files=[root/(key+".csv") for key in ("summary","isolated","sensitivity","matched")]
    if not all(path.exists() for path in files):
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    account,single,changes,ledger=map(selected,files)
    stats={(r["period"],r["rule"]):r for r in account}
    ref=stats["full","original"]
    stress={r["rule"]:r for r in changes}
    rows=[]
    for r in single:
        key=r["rule"]
        full=stats["full",key]
        net=math.fsum(float(t["net"]) for t in ledger if t["rule"]==key)
        if (not math.isclose(net,float(r["net"]),abs_tol=1e-8) or
                not math.isclose(float(full["cagr"])-float(ref["cagr"]),float(stress[key]["delta"]),abs_tol=1e-9)):
            raise ValueError("Evening exit comparison mismatch")
        rows.append([key,int(full["wins"]),int(full["active"]),float(full["cagr"]),
                     float(stats["recent",key]["cagr"]),float(full["dd"]),net,
                     float(r["delta"]),float(r["delta_ex3"])])
    target=[r for r in ledger if r["rule"]=="one" and r["original"]=="target"]
    turnover=math.fsum(float(r["paid"])+float(r["net"]) for r in target)
    gain=math.fsum(float(r["delta"]) for r in target)
    original=next(r for r in single if r["rule"]=="original")
    if not turnover or len(target)!=int(original["targets"]):
        raise ValueError("Missing target sales")
    return dict(rows=rows,targets=len(target),quick=sum(r["signal_minute"]==r["last_minute"] for r in target),
                signal=float(original["signal_net"]),sale=float(original["target_net"]),
                time=int(original["timeouts"]),timeNet=float(original["time_net"]),
                threshold=gain/turnover*10000,adverse=gain-.0002*turnover)


def bid_checks(folder,mode):
    root=folder/"evening-bid"
    files=[root/(key+".csv") for key in ("checked","costs","sensitivity","seconds")]
    if not all(path.exists() for path in files) or not (root/"checked-matched.csv").exists():
        return None
    def selected(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    account,fees,stress=map(selected,files[:3])
    periods={(r["period"],r["rule"]):r for r in account}
    fixed={r["rule"]:r for r in fees}
    refs={(r["rule"],r["reference"]):r for r in stress}
    with files[3].open(encoding="utf-8") as file:
        groups={}
        for r in csv.DictReader(file):
            minutes=groups.setdefault(r["day"],set())
            m=int(r["minute"])
            if m in minutes or not 0<=float(r["below_usdt"])<=float(r["touch_usdt"])<=float(r["sell_usdt"])+1e-5:
                raise ValueError("Invalid bid turnover")
            minutes.add(m)
    if not groups or any(s!=set(range(2,11)) for s in groups.values()):
        raise ValueError("Missing second-level turnover blocks")
    rows=[]
    for key in ("original","delayed","far","touch","below"):
        r=periods["full",key]
        f=fixed[key]
        amounts=[float(f[k]) for k in ("gross","fees","slippage","net")]
        if not math.isclose(amounts[0]-amounts[1]-amounts[2],amounts[3],abs_tol=1e-6):
            raise ValueError("Evening charges do not reconcile")
        for ref in ("original","delayed"):
            if key in ("touch","below") and not math.isclose(float(refs[key,ref]["delta"]),
                    float(r["cagr"])-float(periods["full",ref]["cagr"]),abs_tol=1e-10):
                raise ValueError("Unreconciled second-level comparison")
        rows.append(dict(rule=key,active=int(r["active"]),wins=int(r["wins"]),buys=int(r["buys"]),
                         passive=int(r["passive"]),rate=float(r["cagr"]),dd=float(r["dd"]),
                         recent=float(periods["recent",key]["cagr"]),evening=float(r["evening_net"]),
                         fixed=int(f["buys"]),amounts=amounts))
    from bid_attribution import analyse
    effects=[]
    for market,key,ref,total,both,common,entry,sale,size,delta in analyse(root):
        if market!=mode:
            continue
        if not math.isclose(delta,float(fixed[key]["net"])-float(fixed[ref]["net"]),abs_tol=1e-6):
            raise ValueError("Unreconciled change in isolated purchases")
        effects.append([key,ref,both,entry,sale,size,delta])
    return dict(n=len(groups),rows=rows,effects=effects)


def interest_pnl(ledger,full):
    """Reconcile realised cash flows to each account before comparing strategies."""
    groups={key:{"base":[],"extra":[],"impulse":[]} for key in full}
    for r in ledger:
        groups[r["rule"]][r["kind"]].append(float(r["pnl"]))
    changes={}
    for key,parts in groups.items():
        totals={k:math.fsum(values) for k,values in parts.items()}
        if not math.isclose(math.fsum(totals.values()),CAPITAL*float(full[key]["net"]),abs_tol=1e-6,rel_tol=0.):
            raise ValueError("Account and open interest ledger differ")
        changes[key]=totals
    return [changes["filter"][k]-changes["original"][k] for k in ("impulse","extra","base")]


def interest_checks(folder,mode):
    root=folder/"open-interest"
    rows=[]
    for level in (.01,.005):
        files=[root/f"{key}-{level:g}.csv" for key in ("screen","combined","sensitivity","ledger")]
        if not all(path.exists() for path in files):
            return None
        def selected(path):
            with path.open(encoding="utf-8") as file:
                return [r for r in csv.DictReader(file) if r["market"]==mode]
        screen,combined,stress,ledger=map(selected,files)
        single=next(r for r in screen if r["timing"]=="after5" and r["rule"]=="down")
        full={r["rule"]:r for r in combined if r["period"]=="full"}
        f=full["filter"]
        refs={r["reference"]:r for r in stress}
        for key in ("original","immediate","wait","skip"):
            diff=float(f["cagr"])-float(full[key]["cagr"])
            if not math.isclose(diff,float(refs[key]["delta"]),abs_tol=1e-10):
                raise ValueError("Inconsistent open interest sensitivity")
        if not int(f["impulse_wins"])<=int(f["impulses"])<=int(single["signals"]):
            raise ValueError("Invalid open interest trade counts")
        rows.append(dict(level=level,signals=int(single["signals"]),net=float(single["net_usdt"]),
                         changes=interest_pnl(ledger,full),
                         ex3=float(single["ex3_usdt"]),count=int(f["impulses"]),wins=int(f["impulse_wins"]),
                         active=int(f["active"]),positive=int(f["wins"]),dd=float(f["dd"]),
                         rates=[float(full[k]["cagr"]) for k in ("original","immediate","wait","skip","filter","late")],
                         delta=float(refs["skip"]["delta"]),robust=float(refs["skip"]["delta_ex3"])))
    return rows


def consistency_checks(folder,mode):
    root=folder/"consistency"
    if not all((root/(file+".csv")).exists() for file in ("summary","concentration","periods")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    stats=selected("summary")
    stress=selected("concentration")
    periods=selected("periods")
    rolling={}
    if (root/"rolling.csv").exists() and (root/"windows.csv").exists():
        from daily_windows import summary
        windows=selected("windows")
        for r in selected("rolling"):
            rule=r["rule"]
            values=[[w["market"],rule,w["start"],w["stop_exclusive"],
                     *[int(w[k]) for k in ("active","wins","losses")],
                     *[float(w[k]) for k in ("net","dd","ex3","evening_net","account11")]]
                    for w in windows if w["rule"]==rule]
            yearly=summary(values)
            if len(values)!=48 or any(not math.isclose(x,float(r[k]),abs_tol=1e-10) for k,x in zip(
                    "windows positive worst median best deepest target positive_ex3 evening_positive".split(),
                    yearly,strict=True)):
                raise ValueError("Invalid yearly report")
            rolling[rule]=yearly
    output={}
    for rule in ("original","both","stress","strength"):
        months=[float(r["net"]) for r in periods if r["rule"]==rule and r["unit"]=="month"]
        rows=[[r["period"],r["unit"],*[int(r[k]) for k in ("wins","losses","flat","periods")],
               float(r["median"]),float(r["worst"]),int(r["longest_losing_streak"])]
              for r in stats if r["rule"]==rule]
        rates=[[r["period"],*[float(r[k]) for k in ("cagr","ex1","ex3","ex5","ex10")],
                int(r["break_even_days"])] for r in stress if r["rule"]==rule]
        if (len(months)!=59 or len(rows)!=4 or len(rates)!=2 or any(sum(r[2:5])!=r[5] for r in rows)
                or not math.isclose(math.prod(1+x for x in months)**(365.2425*DAY/(LAST-FIRST))-1,
                                    rates[0][1],abs_tol=1e-10)):
            raise ValueError("Inconsistent period returns")
        output[rule]=dict(months=months,rows=rows,rates=rates,rolling=rolling.get(rule))
    return output


def book_checks(folder,mode):
    root=folder/"book-stress"
    files=("summary","book","retry","retry_trades","paired","paired_trades","trades")
    if not all((root/(name+".csv")).exists() for name in files):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r.get("market",mode)==mode]
    summary={(r["period"],r["rule"]):r for r in selected("summary")}
    cases=[]
    for k in ("original","depth","spread","both","stress"):
        r=summary["full",k]
        if not 0<=float(r["paid"])<=float(r["book"])<=float(r["turnover"])<=float(r["planned"]):
            raise ValueError("Invalid book budget")
        cases.append([k,int(r["capped"]),int(r["primary"]),float(r["paid"])/float(r["planned"]),
                      float(r["cagr"]),float(r["dd"]),float(summary["recent",k]["cagr"])])
    trades=selected("trades")
    bound=[r for r in trades if r["rule"]=="both" and r["kind"]!="evening" and
           float(r["book"])<float(r["turnover"])-1e-7]
    if len(bound)!=cases[3][1]:
        raise ValueError("Book cap count mismatch")
    books=selected("book")
    pairs=selected("paired")
    residual={r["slot_utc"]:0. for r in pairs}
    for r in selected("paired_trades"):
        if r["pair"]!="ADAUSDT":
            residual[r["slot_utc"]]+=float(r["delta_usdt"])
    retry={(r["period"],r["book"],r["retry"]):r for r in selected("retry")}
    retry_rows=[]
    for k in ("both","stress"):
        before,after=(retry["full",k,j] for j in ("0","1"))
        count=sum(r["pair"]=="ADAUSDT" for r in selected("retry_trades")
                  if r["period"]=="full" and r["book"]==k)
        retry_rows.append([k,int(after["retries"]),count,float(before["cagr"]),float(after["cagr"]),
                           float(retry["recent",k,"0"]["cagr"]),float(retry["recent",k,"1"]["cagr"])])
    return dict(cases=cases,retries=retry_rows,ada=sum(r["pair"]=="ADAUSDT" for r in bound),
                start=books[0]["start_utc"],last=books[0]["last_utc"],n=int(books[0]["observations"]),
                total=len(pairs),better=sum(float(r["delta_usdt"])>0 for r in pairs),
                without=sum(v>0 for v in residual.values()),
                median=float(np.median([float(r["delta_usdt"]) for r in pairs])),
                other=float(np.median(list(residual.values()))))


def exit_checks(folder,mode):
    def selected(root,name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return {(r.get("period","full"),r["rule"]):r for r in csv.DictReader(file) if r["market"]==mode}
    out={}
    for key in ("evening-exit","wider-reversal"):
        root=folder/key
        if not (root/"summary.csv").exists() or not (root/"sensitivity.csv").exists():
            return None
        main=selected(root,"summary")
        audit=selected(root,"sensitivity")
        fixed=selected(root,"isolated") if key=="evening-exit" else None
        out[key]=[]
        for (period,rule),r in main.items():
            if period!="full":
                continue
            effect=audit["full",rule]
            if not math.isclose(float(r["cagr"])-float(main["full","original"]["cagr"]),
                                float(effect["delta"]),abs_tol=1e-10):
                raise ValueError("Inconsistent daily sensitivity")
            row=[rule,int(r["wins"]),int(r["active"]),float(r["cagr"]),
                 float(main["recent",rule]["cagr"]),float(effect["delta_ex3"])]
            if fixed:
                match=fixed["full",rule]
                row.extend([float(r["evening_net"]),float(match["delta_usdt"]),float(match["ex3_usdt"])])
            else:
                row.extend([int(r["new_wins"]),int(r["new_days"]),int(r["unfinished"]),float(r["dd"])])
            out[key].append(row)
    root=folder/"wider-reversal"
    if (root/"december.csv").exists() and (root/"omissions.csv").exists():
        dec=selected(root,"december")
        with (root/"omissions.csv").open(encoding="utf-8") as file:
            row=next(r for r in csv.DictReader(file) if r["market"]==mode and r["period"]=="full"
                     and r["group"]=="month_pair")
        out["skip"]=[int(row["omitted"]),float(row["fraction_random_at_least_as_good"]),
                     float(dec["full","original"]["net"]),float(dec["full","skip"]["net"])]
    return out


def evening_checks(folder,mode):
    root=folder/"evening-rank"
    if not all((root/(name+".csv")).exists() for name in ("summary","audit","december")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return {r["rule"]:r for r in csv.DictReader(file)
                    if r["market"]==mode and r.get("period","full")=="full"}
    full,audit,dec=map(selected,("summary","audit","december"))
    rows=[]
    for rule in ("laggard","net","win","stable"):
        r,a,d=full[rule],audit[rule],dec[rule]
        if not math.isclose(float(r["cagr"])-float(full["laggard"]["cagr"]),float(a["delta"]),abs_tol=1e-10):
            raise ValueError("Inconsistent daily ranking audit")
        rows.append([rule,int(r["wins"]),int(r["active"]),float(r["cagr"]),float(r["evening_net"]),
                     -float(a["mean_loss"])/float(a["mean_win"]),float(a["delta_ex3"]),float(d["net"])])
    return rows


def turn_checks(folder,mode):
    root=folder/"btc-lead"/"fall"/"turn"
    if not all((root/(name+".csv")).exists() for name in
               ("summary","extensions","minutes","sensitivity","cooldown","size")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    main={(r["period"],r["rule"]):r for r in selected("summary")+selected("extensions")}
    minutes={(r["period"],r["rule"]):r for r in selected("minutes")}
    effects={r["rule"]:float(r["delta_ex3"]) for r in selected("sensitivity") if r["reference"]=="skip"}
    cooldown={r["isolated"]:float(r["cagr"]) for r in selected("cooldown")
              if r["period"]=="full" and r["rule"]=="direct"}
    turns=[]
    for rule in ("skip","direct","wait","green","buyers"):
        full=main["full",rule]
        if int(full["entries"])<int(full["positive"]):
            raise ValueError("Invalid count of profitable purchases")
        turns.append([rule,int(full["entries"]),int(full["positive"]),float(full["cagr"]),
                      float(main["recent",rule]["cagr"]),float(main["2021",rule]["net"]),
                      float(main["december",rule]["net"]),effects.get(rule),
                      float(minutes["full",rule]["cagr"]),float(minutes["2021",rule]["net"])])
    if not math.isclose(cooldown["0"],turns[1][3],abs_tol=1e-10):
        raise ValueError("Inconsistent stop impact")
    size={(r["period"],r["rule"]):r for r in selected("size")}
    changes=[]
    for rule in ("original","trim_evening","half_evening","trim_primary","raise_all","raise_flag","selective"):
        full=size["full",rule]
        changes.append([rule,int(full["wins"]),int(full["active"]),float(full["cagr"]),float(full["dd"]),
                        float(size["recent",rule]["cagr"]),float(size["2021",rule]["net"]),
                        float(size["december",rule]["net"]),float(full["evening_net"])])
    return dict(turns=turns,sizing=changes,isolated=cooldown["1"])


def weekly_execution_checks(folder,mode):
    root=folder/"weekly/execution"
    if not all((root/(name+".csv")).exists() for name in
               ("summary","risk","quotes","quote_trades","latency")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return list(csv.DictReader(file))
    stats={(r["period"],r["rule"]):r for r in load("summary") if r["market"]==mode}
    risk={r["rule"]:r for r in load("risk") if r["market"]==mode}
    rows=[]
    for k in ("reference","buffer","observed","both","first","last"):
        r=stats["full",k]
        if not math.isclose(float(r["cagr"])-float(stats["full","reference"]["cagr"]),
                            float(risk[k]["delta"]),abs_tol=1e-8):
            raise ValueError("Inconsistent execution comparison")
        rows.append([k,float(r["cagr"]),float(stats["recent",k]["cagr"]),float(r["dd"]),
                     int(r["stops"]),int(r["changes"]),int(r["win_weeks"])])
    samples=[float(r["delay_s"]) for r in load("latency")]
    quotes={(r["period"],int(r["delay_s"]),r["book"]):r for r in load("quotes")}
    trades=load("quote_trades")
    priced=[]
    for (period,delay,book),r in quotes.items():
        if period!="full":
            continue
        log=[x for x in trades if x["period"]==period and int(x["delay_s"])==delay and x["book"]==book]
        if (not math.isclose(math.fsum(float(x["pnl"]) for x in log)/CAPITAL,float(r["net"]),abs_tol=1e-9)
                or sum(float(x["paid"])>0 for x in log)!=int(r["buys"])):
            raise ValueError("Book replay ledger mismatch")
        priced.append([delay,book,float(r["cagr"]),float(quotes["recent",delay,book]["cagr"]),
                       float(r["dd"]),int(r["win_weeks"]),int(r["capped"]),int(r["no_trade_prev_second"])])
    return dict(rows=rows,priced=priced,count=len(samples),median=float(np.median(samples)),
                verified=int(quotes["full",priced[0][0],"price"]["verified"]))


def weekly_flow_checks(folder,mode):
    root=folder/"weekly/session/flow"
    if not all((root/(file+".csv")).exists() for file in ("summary","effects")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return {r["rule"]:r for r in csv.DictReader(file) if r["market"]==mode and r["period"]=="full"}
    summary,effects=load("summary"),load("effects")
    rows=[]
    for k,r in summary.items():
        e=effects[k]
        diff=(float(r["net"])-float(summary["original"]["net"]))*10000
        if (abs(diff-float(e["total_delta"]))>1e-7 or
                abs(float(e["early_gains"])+float(e["early_losses"])-float(r["early_pnl"]))>1e-7):
            raise ValueError("Invalid early purchase attribution")
        rows.append([k,*[int(r[c]) for c in ("wins","weeks","early_wins","early")],
                     float(r["cagr"]),float(r["dd"]),
                     *[float(e[c]) for c in ("early_gains","early_losses","early_delta","scheduled_delta","main_delta","total_delta")]])
    return rows


def weekly_lock_checks(folder,mode):
    root=folder/"weekly/session/trend/risk/weekly"
    if not all((root/(file+".csv")).exists() for file in ("summary","effects","audit")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    data={(r["period"],r["rule"]):r for r in load("summary")}
    effects=load("effects")
    audit={r["rule"]:r for r in load("audit") if r["reference"]=="own_cooldown"}
    rows=[]
    changes=[]
    for (period,k),r in data.items():
        if period!="full":
            continue
        parts=[x for x in effects if x["period"]==period and x["rule"]==k and x["reference"]=="own_cooldown"]
        if (len(parts)!=3 or not math.isclose(math.fsum(float(x["net_delta"]) for x in parts),float(r["vs21"]),abs_tol=1e-7)
                or int(r["wins"])-int(data[period,"original"]["wins"])!=int(r["added"])-int(r["lost"])):
            raise ValueError("Invalid weekly protection attribution")
        if k=="lock_all":
            changes=[[x["kind"],*[int(x[c]) for c in ("removed","added","shared")],
                      *[float(x[c]) for c in ("effect_removed","effect_added","effect_shared","net_delta")]]
                     for x in parts]
        rows.append([k,*[int(r[c]) for c in ("wins","ten_bp","gaps","trend_days","skipped")],
                     *[float(r[c]) for c in ("cagr","dd","vs20","vs21")],
                     float(audit[k]["low"]),float(audit[k]["high"])])
    return dict(rows=rows,changes=changes)


def trend_start_checks(folder,mode):
    root=folder/"weekly/session/trend/risk"
    if not all((root/(name+".csv")).exists() for name in ("starts","weekly","weekly-pairs","december")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode and r.get("period","full")=="full"]
    years=load("starts")
    if not years:
        return None
    if len({r["start"] for r in years})!=283 or len(years)!=283:
        raise ValueError("Unexpected account 21 calendar")
    for r in years:
        if (not math.isclose(float(r["net"])-float(r["base_net"]),float(r["net_delta"]),abs_tol=1e-10)
                or int(r["wins"])-int(r["base_wins"])!=int(r["win_delta"])):
            raise ValueError("Incorrect comparison between accounts")
    annual=[len(years),sum(float(r["net_delta"])>0 for r in years),
            float(np.median([float(r["net_delta"]) for r in years])),
            sum(int(r["win_delta"])>0 for r in years),sum(int(r["win_delta"])<0 for r in years),
            sum(float(r["net_delta"])>0 and int(r["win_delta"])>=0 for r in years),
            sum(float(r["net"])>=.30 and float(r["dd"])<=.20 for r in years)]
    weeks=[]
    pairs=load("weekly-pairs")
    for r in load("weekly"):
        kind=r["calendar"]
        rows=[x for x in pairs if x["calendar"]==kind]
        net=[float(x["return_"+r["account"]]) for x in rows]
        if (len(net)!=int(r["intervals"]) or sum(x>0 for x in net)!=int(r["wins"])
                or not math.isclose(float(np.median(net)),float(r["median"]),abs_tol=1e-10)):
            raise ValueError("Weekly score mismatch")
        weeks.append([int(r["account"]),kind,len(net),int(r["wins"]),int(r["active"]),
                      float(r["median"]),int(r["at_least_10bp"]),int(r["at_least_1pct"]),
                      min(net),max(net),int(r["longest_loss_streak"])])
    calendar=[r for r in pairs if r["calendar"]=="week"]
    outcomes=[sum(int(r[k]) for r in calendar) for k in ("added_win","lost_win")]
    dec=load("december")
    if len(dec)!=6 or any(int(r["trend_trades"]) for r in dec):
        raise ValueError("Unexpected December trades")
    return dict(annual=annual,weeks=weeks,outcomes=outcomes,dec=[float(r["pnl"]) for r in dec])


def trend_risk_checks(folder,mode):
    root=folder/"weekly/session/trend/risk"
    if not (root/"summary.csv").exists():
        return None
    with (root/"summary.csv").open(encoding="utf-8") as file:
        rows={(r["period"],r["rule"]):r for r in csv.DictReader(file) if r["market"]==mode}
    output=[]
    for (period,key),r in rows.items():
        diff=CAPITAL*(float(r["net"])-float(rows[period,"original"]["net"]))
        if not math.isclose(diff,float(r["account_delta"]),abs_tol=1e-7):
            raise ValueError("Inconsistent trend portfolio effect")
        if period=="full":
            output.append([key,int(r["trend_days"]),int(r["trend_wins"]),float(r["trend_pnl"]),
                           float(r["trend_ex3"]) if r["trend_ex3"] else None,int(r["wins"]),
                           float(r["cagr"]),float(r["dd"]),diff,
                           float(rows["recent",key]["account_delta"]),float(rows["2021",key]["account_delta"])])
    return output


def weekly_trend_checks(folder,mode):
    root=folder/"weekly/session/trend"
    if not all((path/(name+".csv")).exists() for path in (root,root/"exits") for name in ("summary","audit")):
        return None
    result=[]
    for path in (root,root/"exits"):
        def table(name):
            with (path/(name+".csv")).open(encoding="utf-8") as file:
                return {(r["period"],r["group"],r["pick"],r["policy"]):r
                        for r in csv.DictReader(file) if r["market"]==mode}
        data,audit=table("summary"),table("audit")
        for (period,g,p,k),r in data.items():
            a=audit[period,g,p,k]
            diff=CAPITAL*(float(r["net"])-float(data[period,"original","none","none"]["net"]))
            if (not math.isclose(diff,float(a["total_change"]),abs_tol=1e-7)
                    or not math.isclose(float(a["trend"]),float(r["trend_pnl"]),abs_tol=1e-8)):
                raise ValueError("Inconsistent trend attribution")
            if period!="full" or (path==root and k not in ("between","none")) or (path!=root and k=="none"):
                continue
            result.append([g,p,k,int(r["trend_days"]),int(r["trend_wins"]),float(r["trend_pnl"]),
                           float(r["trend_ex3"]) if r["trend_ex3"] else None,
                           float(data["recent",g,p,k]["trend_pnl"]),float(data["2021",g,p,k]["trend_pnl"]),
                           int(r["wins"]),float(r["cagr"]),float(r["dd"]),float(a["total_change"])])
    return result


def weekly_reversal_checks(folder,mode):
    root=folder/"weekly/session/reversals"
    if not all((path/(name+".csv")).exists() for path in (root,root/"independent")
               for name in ("summary","audit")):
        return None
    result=[]
    for independent,path in enumerate((root,root/"independent")):
        def table(name):
            with (path/(name+".csv")).open(encoding="utf-8") as file:
                return {(r["period"],r["rule"]):r for r in csv.DictReader(file) if r["market"]==mode}
        data,audit=table("summary"),table("audit")
        for (period,k),r in data.items():
            a=audit[period,k]
            diff=CAPITAL*(float(r["net"])-float(data[period,"original"]["net"]))
            if (not math.isclose(diff,float(a["total_delta"]),abs_tol=1e-7)
                    or not math.isclose(diff,math.fsum(float(a[x]) for x in
                         ("primary_delta","midnight_delta","impulse_pnl")),abs_tol=1e-7)
                    or independent and (int(a["removed"]) or int(a["added"]))):
                raise ValueError("Reversal attribution mismatch")
            if period=="full" and (k!="original" or not independent):
                result.append([independent,k,int(r["impulses"]),int(r["impulse_wins"]),int(r["wins"]),
                               float(r["cagr"]),float(r["dd"]),int(a["removed"]),int(a["added"]),
                               *[float(a[x]) for x in ("impulse_pnl","midnight_delta","primary_delta","total_delta")],
                               float(audit["recent",k]["impulse_pnl"]),float(audit["2021",k]["impulse_pnl"])])
    return result


def midnight_execution(folder,mode):
    root=folder/"weekly/session/execution"
    if not all((root/(name+".csv")).exists() for name in ("summary","orders","trades","clock","clock_trades")):
        return None
    def read_rows(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if r["market"]==mode:
                    yield r
    def grouped(name):
        groups={}
        for r in read_rows(name):
            groups.setdefault((r["period"],r["rule"]),[]).append(r)
        return groups
    orders,trades=grouped("orders"),grouped("trades")
    summary={(r["period"],r["rule"]):r for r in read_rows("summary")}
    def same(a,b):
        if not math.isclose(a,b,abs_tol=1e-8):
            raise ValueError("Inconsistent midnight costs")
    for key,r in summary.items():
        ledger=trades[key]
        same(math.fsum(float(t["pnl"]) for t in ledger)/CAPITAL,float(r["net"]))
        for t,x in zip((t for t in ledger if t["extra"]=="1"),orders[key],strict=True):
            if any(t[k]!=x[k] for k in ("pair","entry","sale","paid","reason")) or float(t["unsold"]):
                raise ValueError("Midnight order mismatch")
            same(float(t["pnl"]),float(x["sold"])-float(x["paid"]))
            same(float(t["pnl"]),float(x["gross"])-float(x["fee"])-float(x["slip"]))
        for field in ("gross","fee","slip","pnl","paid"):
            same(float(r[field]),math.fsum(float(x[field]) for x in orders[key]))
        same(float(r["per100"]),100*float(r["pnl"])/float(r["paid"]))
    scenarios=[]
    for k in ("original","delayed","near","far","strict","offer","offer_strict","both","both_strict"):
        r=summary["full",k]
        scenarios.append([k,*[int(r[x]) for x in ("entries","passive_buys","passive_sales","wins")],
                          *[float(r[x]) for x in ("cagr","gross","fee","slip","pnl","per100")],
                          float(summary["recent",k]["pnl"]),float(summary["2021",k]["pnl"])])
    observations={}
    for r in read_rows("clock_trades"):
        observations.setdefault((r["period"],r["scheduled"],r["minute"]),[]).append(r)
    clock=[]
    for r in read_rows("clock"):
        data=observations[r["period"],r["scheduled"],r["minute"]]
        if int(r["days"])!=len(data):
            raise ValueError("Clock trial count mismatch")
        changes=[float(t["pnl"])-float(t["old_pnl"]) for t in data]
        same(float(r["delta"]),math.fsum(changes))
        same(float(r["ex3"]),math.fsum(sorted(changes)[:-3]))
        if r["period"]=="full" and r["scheduled"]=="1" or r["minute"]=="27":
            clock.append([r["period"],int(r["scheduled"]),int(r["minute"]),int(r["days"]),
                          int(r["both"]),int(r["wins"]),*[float(r[x]) for x in ("original","pnl","delta","ex3")]])
    return dict(scenarios=scenarios,clock=clock)


def midnight_confirmation_checks(folder,mode):
    root=folder/"weekly/session/confirmation"
    if not all((root/(k+".csv")).exists() for k in ("starts","summary","trades")):
        return None
    def read_market(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode and r.get("period","full")=="full"]
    starts=read_market("starts")
    if not starts:
        return None
    expected={stamp(m+"-01")+offset*DAY for m in months("2022-01","2025-12") for offset in range(6)}
    expected.add(stamp("2025-12-01"))
    if {stamp(r["start"]) for r in starts}!=expected or len(starts)!=len(expected):
        raise ValueError("Missing or repeated annual starts")
    for r in starts:
        a,b=date.fromisoformat(r["start"]),date.fromisoformat(r["end_exclusive"])
        if (b!=a.replace(year=a.year+1) or a.day!=int(r["offset"])+1
                or int(r["wins"])+int(r["losses"])>int(r["active"]) or int(r["active"])>int(r["weeks"])):
            raise ValueError("Invalid annual period")
    def count(test):
        return sum(test(r) for r in starts)
    net=[float(r["net"]) for r in starts]
    annual=[len(net),sum(x>0 for x in net),min(net),float(np.median(net)),max(net),
            max(float(r["dd"]) for r in starts),count(lambda r:float(r["net_ex3"])>0),
            count(lambda r:float(r["extra_net"])>0),count(lambda r:r["active"]==r["weeks"]),
            count(lambda r:int(r["gap_count"])==0),count(lambda r:float(r["net"])>=.3 and float(r["dd"])<=.2)]
    log=read_market("trades")
    rules=[]
    for r in read_market("summary"):
        key=r["rule"]
        rows=[x for x in log if x["rule"]==key]
        extra=[float(x["pnl"]) for x in rows if x["extra"]=="1" and float(x["paid"])>0]
        gains=math.fsum(x for x in extra if x>0)
        losses=math.fsum(x for x in extra if x<0)
        if (len(extra)!=int(r["entries"]) or sum(x>0 for x in extra)!=int(r["winning_days"])
                or not math.isclose(math.fsum(extra),float(r["pnl"]),abs_tol=1e-8)
                or not math.isclose(math.fsum(float(x["pnl"]) for x in rows),CAPITAL*float(r["net"]),abs_tol=1e-7)
                or any(float(x["unsold"]) for x in rows)):
            raise ValueError("Invalid confirmation ledger")
        rules.append([key,len(extra),int(r["winning_days"]),gains,losses,gains+losses,int(r["wins"]),
                      float(r["cagr"]),float(r["dd"])])
    return dict(annual=annual,rules=rules)


def midnight_choices(folder,mode):
    root=folder/"weekly/session/choice"
    if not all((root/(name+".csv")).exists() for name in ("summary","audit","switch_summary","switches")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    def by_rule(name):
        return {(r["period"],r["rule"]):r for r in load(name)}
    data,audit=by_rule("summary"),by_rule("audit")
    choices=[]
    reference=float(data["full","original"]["per100"])
    for k in ("original","half","inverse","leader","adjusted","quiet","buyers","pullback","two","four"):
        r=data["full",k]
        a=audit["full",k]
        rate=float(r["per100"])
        if (not math.isclose(rate,float(r["pnl"])*100/float(r["paid"]),abs_tol=1e-8)
                or not math.isclose(rate-reference,float(a["delta"]),abs_tol=1e-8)):
            raise ValueError("Mismatched normalized result")
        choices.append([k,int(r["wins"]),float(r["cagr"]),float(r["dd"]),int(r["days"]),
                        float(r["paid"]),float(r["pnl"]),rate,float(data["recent",k]["per100"]),
                        float(data["2021",k]["per100"]),float(a["low"]),float(a["high"])])
    switches=load("switches")
    rows=[]
    for r in load("switch_summary"):
        sample=[x for x in switches if (x["period"],x["scheduled"])==(r["period"],r["scheduled"])]
        if (len(sample)!=int(r["changed"]) or not math.isclose(float(r["delta"]),
                math.fsum(float(x["pnl"])-float(x["old_pnl"]) for x in sample),abs_tol=1e-8)):
            raise ValueError("Mismatched alternative selections")
        rows.append([r["period"],int(r["scheduled"]),int(r["changed"]),int(r["both"]),int(r["better"]),
                     int(r["worse"]),float(r["old_pnl"]),float(r["pnl"]),float(r["delta"]),float(r["ex3"])])
    return dict(choices=choices,rows=rows)


def midnight_checks(folder,mode):
    root=folder/"weekly/session/risk"
    names=("summary","matched","extensions","targets","target_trades","trades","extension_trades")
    if not all((root/(name+".csv")).exists() for name in names):
        return None
    def groups(name):
        result={}
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if r["market"]==mode:
                    result.setdefault((r["period"],r["rule"]),[]).append(r)
        return result
    def metrics(name,ledger):
        result={}
        history=groups(ledger)
        for key,(r,) in groups(name).items():
            rows=history[key]
            cash=CAPITAL
            gain=1.
            filled=[]
            for x in rows:
                pnl=float(x["pnl"])
                if float(x["unsold"]) or x["sale"][:10]!=x["day"]:
                    raise ValueError("Unsettled position in midnight replay")
                if x["extra"]=="1" and float(x["paid"]):
                    gain*=1+pnl/cash
                    filled.append(pnl)
                cash+=pnl
            annual=r.get("cagr")
            value=(cash/CAPITAL)**(365.2425*DAY/(LAST-(FIRST if key[0]=="full" else SPLIT)))-1 if annual else cash/CAPITAL-1
            if (not math.isclose(value,float(annual or r["net"]),abs_tol=1e-8)
                    or not math.isclose(gain-1,float(r["extra_net"]),abs_tol=1e-8)
                    or len(filled)!=int(r["entries"]) or sum(p>0 for p in filled)!=int(r["profitable"])
                    or "pnl" in r and not math.isclose(math.fsum(filled),float(r["pnl"]),abs_tol=1e-7)):
                raise ValueError("Incorrect midnight trade ledger")
            result[key]=r
        return result
    base=metrics("summary","trades")
    extensions=metrics("extensions","extension_trades")
    targets=metrics("targets","target_trades")
    pairs=groups("matched")
    risk=[]
    for (period,k),r in base.items():
        ledger=pairs[period,k]
        original=pairs[period,"original"]
        sacrificed=0
        for a,b in zip(original,ledger,strict=True):
            if any(a[f]!=b[f] for f in ("entry","pair","paid","old_sale","old_pnl")):
                raise ValueError("Different entry in risk study")
            sacrificed+=int(b["sale"]<b["old_sale"] and float(b["old_pnl"])>0>=float(b["pnl"]))
        difference=math.fsum(float(b["pnl"])-float(b["old_pnl"]) for b in ledger)
        if sacrificed!=int(r["sacrificed"]) or not math.isclose(difference,float(r["difference"]),abs_tol=1e-7):
            raise ValueError("Invalid change in results")
        if period=="full":
            risk.append([k,int(r["wins"]),float(r["cagr"]),float(r["extra_net"]),float(r["tail"]),
                         int(r["earlier"]),sacrificed,difference,float(base["recent",k]["extra_net"]),
                         float(extensions["2021",k]["extra_net"])])
    levels=[]
    for k in ("original","double","triple","quad","vol"):
        r=targets["full",k]
        levels.append([k,int(r["wins"]),float(r["cagr"]),float(r["gains"]),float(r["losses"]),
                       *[float(targets[p,k]["extra_net"]) for p in ("full","recent","2021","december")]])
    return dict(risk=risk,levels=levels)


def weekly_session_checks(folder,mode):
    root=folder/"weekly/session"
    if not all((root/(name+".csv")).exists() for name in ("source","summary","audit")):
        return None
    def read(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return list(csv.DictReader(file))
    def index(name):
        return {(r["period"],int(r["slot"]),r["hold"]):r for r in read(name) if r["market"]==mode}
    sources=read("source")
    breakdown=[]
    for label in ("full","recent"):
        for kind in ("main","mixed","extra"):
            group=[r for r in sources if r["period"]==label and r["kind"]==kind]
            breakdown.append([label,kind,len(group),sum(float(r["pnl"])>0 for r in group),
                              math.fsum(float(r["main_pnl"]) for r in group),
                              math.fsum(float(r["extra_pnl"]) for r in group)])
    stats,audit=index("summary"),index("audit")
    rows=[]
    for slot in (78,0,16,32,48,64):
        for hold in (("four",) if slot==78 else ("four","close")):
            r=stats["full",slot,hold]
            a=audit["full",slot,hold]
            recent=stats["recent",slot,hold]
            if (int(r["wins"])-int(stats["full",78,"four"]["wins"])!=int(a["gained"])-int(a["lost"])
                    or int(r["profitable"])!=int(a["win"])):
                raise ValueError("Weekly entry audit mismatch")
            rows.append([f"{slot//4:02d}:{slot%4*15+15:02d}",hold,int(r["wins"]),int(recent["wins"]),
                         float(r["cagr"]),float(recent["cagr"]),float(r["dd"]),float(r["extra_net"]),
                         int(r["profitable"]),int(r["entries"]),float(a["mean_win"]),float(a["mean_loss"]),
                         int(r["gaps"])])
    return dict(breakdown=breakdown,rows=rows)


def weekly_retry_checks(folder):
    root=folder/"weekly/execution"
    if not all((root/(name+".csv")).exists() for name in ("retry","retry_trades","paired_retry")):
        return None
    def load(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return list(csv.DictReader(file))
    def key(r):
        return r["period"],int(r["delay_s"]),r["book"],r["case"]
    stats={key(r):r for r in load("retry")}
    counts={k:0 for k in stats}
    for r in load("retry_trades"):
        counts[key(r)]+=1
        if (float(r["added"])<=0 or float(r["paid"])+float(r["added"])>float(r["allocation"])+1e-7
                or float(r["stop2"])<float(r["stop1"])):
            raise ValueError("Invalid secondary fill")
    rows=[]
    for k,r in stats.items():
        period,delay,book,case=k
        base=stats[period,delay,book,"none"]
        if (counts[k]!=int(r["retries"]) or not math.isclose(float(r["cagr"])-float(base["cagr"]),
                                                            float(r["delta"]),abs_tol=1e-9)):
            raise ValueError("Retry comparison mismatch")
        if period=="full" and delay==13:
            rows.append([book,case,counts[k],float(r["cagr"]),float(stats["recent",delay,book,case]["cagr"]),
                         float(r["dd"]),int(r["win_weeks"]),float(r["delta"]),float(r["ex3"])])
    paired=load("paired_retry")
    samples=[]
    for period in ("full","recent"):
        records=[r for r in paired if r["period"]==period]
        if sorted(int(r["shift"]) for r in records)!=list(range(len(records))) or not records:
            raise ValueError("Missing or repeated scenario")
        for r in records:
            if not math.isclose(float(r["retry_cagr"])-float(r["cagr"]),float(r["delta"]),abs_tol=1e-9):
                raise ValueError("Inconsistent paired return")
        delta=[float(r["delta"]) for r in records]
        samples.append([period,len(delta),sum(x>0 for x in delta),min(delta),float(np.median(delta)),max(delta),
                        *[sum(1 for r in records if np.sign(int(r["win_delta"]))==sign) for sign in (-1,0,1)]])
    return dict(rows=rows,samples=samples)


def weekly_opportunity_checks(folder,mode):
    root=folder/"weekly/opportunity"
    if not all((root/(name+".csv")).exists() for name in ("summary","audit","confirmation","risk")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return {(r["market"],r["rule"]):r for r in csv.DictReader(file) if r.get("period","full")=="full"}
    stats,audit,confirmed,risk=map(selected,("summary","audit","confirmation","risk"))
    rows=[]
    base=stats[mode,"reserve"]
    for key in ("reserve","up_asset","up_weakest","up_BTC","first_asset","first_weakest","first_BTC"):
        r,a=stats[mode,key],audit[mode,key]
        change=int(a["gained_weeks"])-int(a["lost_weeks"])
        pnl=math.fsum(float(a[k+"_usdt"]) for k in ("impulse","fallback","primary"))
        if (int(base["win_weeks"])+change!=int(r["win_weeks"])
                or not math.isclose(pnl/CAPITAL,float(r["net"]),abs_tol=1e-8)
                or not math.isclose(float(r["cagr"])-float(base["cagr"]),
                                    float(risk[mode,key]["delta"]),abs_tol=1e-9)):
            raise ValueError("Unreconciled early weekly signal")
        rows.append([key,int(r["win_weeks"]),int(r["impulse_wins"]),int(r["impulses"]),
                     float(a["impulse_usdt"]),float(r["cagr"]),float(r["dd"]),
                     int(a["gained_weeks"]),int(a["lost_weeks"])])
    checks=[]
    for key in ("original","price","remaining","separate"):
        r=confirmed[mode,key]
        delayed=confirmed["late",key]
        if key=="original" and any(not math.isclose(float(confirmed[m,key]["net"]),float(stats[m,"up_asset"]["net"]),
                                               abs_tol=1e-9) for m in (mode,"late")):
            raise ValueError("Unreconciled latency scenario")
        checks.append([key,int(r["impulses"]),int(r["win_weeks"]),float(r["cagr"]),float(r["impulse_net"]),
                       int(delayed["impulses"]),float(delayed["cagr"]),float(delayed["impulse_net"])])
    return dict(rows=rows,checks=checks)


def weekly_window_checks(folder,mode):
    root=folder/"weekly"
    if not all((root/(name+".csv")).exists() for name in
               ("annual","windows","continuous","spacing","extensions")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    def key(r):
        return r["book"],r["rule"]
    annual=selected("annual")
    runs=selected("windows")
    continuous={key(r):r for r in selected("continuous")}
    times=selected("spacing")
    if len(annual)!=6 or len(continuous)!=6:
        raise ValueError("Missing weekly scenario")
    rows=[]
    for r in annual:
        book,rule=key(r)
        full=continuous[book,rule]
        sub=[x for x in runs if key(x)==key(r)]
        gaps=[float(g["hours"]) for g in times if key(g)==key(r)]
        if (len(sub)!=int(r["starts"]) or len(set(x["start"] for x in sub))!=48
                or int(r["within_168"])!=sum(float(x["max_hours"])<=168 for x in sub)
                or int(r["positive"])!=sum(float(x["net"])>0 for x in sub)
                or int(full["gaps_168"])!=sum(h>168 for h in gaps)
                or float(full["max_hours"])!=max(gaps)):
            raise ValueError("Inconsistent weekly spacing or returns")
        rate=(1+float(full["net"]))**(365.2425*DAY/(LAST-FIRST))-1
        rows.append([book,rule,rate,float(full["dd"]),int(full["win_weeks"]),int(full["weeks"]),
                     int(full["gaps_168"]),max(gaps),int(r["positive"]),float(r["median"]),
                     float(r["worst"]),int(r["target"]),int(r["within_168"]),int(r["positive_ex3"]),
                     int(r["positive_extra"])])
    other=[[r["start"][:4],r["rule"],float(r["net"]),int(r["gaps_168"]),float(r["max_hours"])]
           for r in selected("extensions") if r["rule"]!="clock"]
    return dict(rows=rows,other=other)


def weekly_checks(folder,mode):
    root=folder/"weekly"
    if not all((root/(name+".csv")).exists() for name in ("summary","weeks","stress")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    stats={(r["period"],r["rule"]):r for r in selected("summary")}
    weeks=selected("weeks")
    stress=next(r for r in selected("stress") if r["rule"]=="rolling" and r["control"]=="daily")
    rows=[]
    for key in ("selective","daily","rolling","sunday","up","first","up_only","first_only"):
        r=stats["full",key]
        sub=[w for w in weeks if w["rule"]==key]
        if (len(sub)!=int(r["weeks"]) or len(set(w["monday"] for w in sub))!=len(sub)
                or sum(int(w["active_days"])>0 for w in sub)!=int(r["active_weeks"])
                or sum(float(w["net"])>0 for w in sub)!=int(r["win_weeks"])
                or sum(float(w["net"])<0 for w in sub)!=int(r["loss_weeks"])):
            raise ValueError("Weekly account mismatch")
        rows.append([key,*[int(r[k]) for k in ("weeks","active_weeks","win_weeks","loss_weeks","max_idle",
                                               "empty_windows","windows")],float(r["cagr"]),float(r["dd"]),
                     float(stats["recent",key]["cagr"]),float(r["extra_net"])])
    return dict(rows=rows,delta=float(stress["delta"]),low=float(stress["p05"]),high=float(stress["p95"]))


def response_checks(folder,mode):
    root=folder/"btc-lead/response"
    if not all((root/(k+".csv")).exists() for k in ("checks","stress","summary","ledger")):
        return None
    def selected(name):
        with (root/(name+".csv")).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    stats={(r["period"],r["rule"]):r for r in selected("summary")}
    stress={(r["rule"],r["control"]):r for r in selected("stress")}
    fixed=[[r["rule"],int(r["hold"]),int(r["common"]),int(r["changed"]),
            float(r["common_net"]),float(r["btc_net"]),float(r["weakest_net"])]
           for r in selected("checks") if r["period"]=="full"]
    ledger=selected("ledger")
    rows=[]
    for key in ("original","up","up_take","down","first","weakest","first_cash"):
        r=stats["full",key]
        entries=[x for x in ledger if x["rule"]==key]
        impulses=[x for x in entries if x["kind"]=="impulse" and float(x["paid"])>0]
        if (len(impulses)!=int(r["impulses"]) or sum(float(x["pnl"])>0 for x in impulses)!=int(r["impulse_wins"])
                or not math.isclose(math.fsum(float(x["pnl"]) for x in entries)/CAPITAL,float(r["net"]),abs_tol=1e-8)):
            raise ValueError("BTC response ledger mismatch")
        change=None
        if key not in ("original","first_cash"):
            control={"up_take":"up","weakest":"first"}.get(key,key)+"_cash"
            change=float(r["cagr"])-float(stats["full",control]["cagr"])
            if not math.isclose(change,float(stress[key,control]["delta"]),abs_tol=1e-9):
                raise ValueError("BTC response control mismatch")
        rows.append([key,int(r["wins"]),int(r["active"]),float(r["cagr"]),
                     float(stats["recent",key]["cagr"]),float(r["dd"]),int(r["impulse_wins"]),
                     int(r["impulses"]),change])
    return dict(rows=rows,fixed=fixed)


def impulse_checks(folder,mode):
    root=folder/"btc-lead"
    fall=root/"fall"
    if not all(path.exists() for path in (root/"summary.csv",fall/"summary.csv",fall/"control.csv",
                                           fall/"december"/"summary.csv",fall/"delay.csv")):
        return None
    def filtered(path):
        with path.open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    tests=[]
    for path in (root,fall):
        results=[r for r in filtered(path/"summary.csv") if r["period"]=="full"]
        if len(results)!=36:
            raise ValueError("Incomplete impulse grid")
        tests.append(sum(float(r["pnl"])>0 for r in results))
    summary={(r["rule"],r["period"]):r for r in filtered(fall/"combined.csv")}
    control={(r["rule"],r["period"]):r for r in filtered(fall/"control.csv")}
    dec={r["rule"]:r for r in filtered(fall/"december"/"summary.csv")}
    rows=[]
    for rule in ("original","weakest","oversold"):
        full=summary[rule,"full"]
        recent=summary[rule,"recent"]
        rows.append([rule,int(full["impulses"]),int(full["wins"]),int(full["active"]),
                     float(full["cagr"]),float(recent["cagr"]),float(full["dd"]),float(dec[rule]["net"])])
    test=control["oversold","full"]
    effects=[float(test[k]) for k in ("skip_effect","purchase_effect")]
    if not math.isclose(sum(effects),rows[-1][4]-rows[0][4],abs_tol=1e-10):
        raise ValueError("Inconsistent control")
    delay=[[int(r["delay"]),float(r["cagr"])] for r in filtered(fall/"delay.csv")
           if r["period"]=="full" and r["rule"]=="oversold"]
    return dict(rows=rows,tests=tests,effects=effects,delay=delay)


def retry_checks(folder,mode):
    root=folder/"retry"
    if not (root/"sensitivity.csv").exists():
        return None
    with (root/"sensitivity.csv").open(encoding="utf-8") as file:
        audit={r["size"]:r for r in csv.DictReader(file) if r["market"]==mode}
    with (root/"summary.csv").open(encoding="utf-8") as file:
        rows={(r["size"],r["entry"],r["period"]):r for r in csv.DictReader(file) if r["market"]==mode}
    checks=[]
    for size in ("current","larger"):
        for case in ("original","first","retry"):
            r=rows[size,case,"full"]
            recent=rows[size,case,"recent"]
            checks.append([size,case,int(r["retries"]),int(r["wins"]),int(r["active"]),
                           float(r["cagr"]),float(recent["cagr"]),float(r["dd"])])
        diff=checks[-1][5]-checks[-2][5]
        if not math.isclose(diff,float(audit[size]["difference"]),abs_tol=1e-10):
            raise ValueError("Retry summary mismatch")
    depth=None
    if (root/"depth.csv").exists():
        with (root/"depth.csv").open(encoding="utf-8") as file:
            sample=list(csv.DictReader(file))
        if sample:
            first=sum(r["status"]!="missing_first" for r in sample)
            comparable=sum(r["status"] not in ("missing_first","missing_history") for r in sample)
            possible=sum(r["status"]=="possible" for r in sample)
            depth=[sample[0]["slot_utc"],sample[-1]["slot_utc"],len(sample)-first,comparable,possible]
    return dict(rows=checks,impact=[float(audit["current"][k]) for k in ("difference","difference_ex3")],depth=depth)


def morning_checks(folder,mode):
    root=folder/"morning"
    if not (root/"costs.csv").exists():
        return None
    with (root/"costs.csv").open(encoding="utf-8") as file:
        costs={(r["exit"],r["rule"]):r for r in csv.DictReader(file) if r["market"]==mode}
    checks=[]
    for label,path in (("target",root),("close",root/"close")):
        with (path/"combined.csv").open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if r["market"]!=mode or r["period"]!="full":
                    continue
                rule=r["rule"]
                if rule=="original" and label=="close":
                    continue
                c=costs[label,rule]
                if (int(c["filled"])!=int(r["morning_days"]) or
                        not math.isclose(float(c["gross"])-float(c["costs"]),float(c["net"]),abs_tol=1e-8)):
                    raise ValueError("Inconsistent opening range results")
                checks.append([rule,label,int(r["wins"]),int(r["active"]),float(r["cagr"]),
                               int(c["filled"]),float(c["gross"]),float(c["costs"]),float(c["net"])])
    return checks


def premium_checks(folder,mode):
    source=folder/"premium"/"combined.csv"
    if not source.exists():
        return None
    with source.open(encoding="utf-8") as file:
        rows={(r["rule"],r["period"]):r for r in csv.DictReader(file) if r["market"]==mode}
    checks=[]
    for rule in ("original","fixed20","scaled2","scaled3","scaled5"):
        full=rows[rule,"full"]
        recent=rows[rule,"recent"]
        checks.append([rule,int(full["premium_days"]),int(full["wins"]),int(full["active"]),
                       float(full["cagr"]),float(recent["cagr"]),float(full["relative_ex3"])])
    return checks


def passive_checks(folder,mode):
    source=folder/"limits"/"audit.csv"
    if not source.exists():
        return None
    with source.open(encoding="utf-8") as file:
        rows=[r for r in csv.DictReader(file) if r["market"]==mode]
    samples=[]
    for r in rows:
        if r["discount"]!="0.01" or r["mode"]!="cross":
            continue
        if r["scan"]=="short" and r["hold"] not in ("5","60"):
            continue
        key="quarter" if r["scan"]=="scan" else "plain" if r["relative"]=="False" else "relative"
        count=int(r["active"])
        wins=int(r["wins"])
        if wins+int(r["losses"])>count:
            raise ValueError("Invalid daily outcomes")
        samples.append([key,r["hold"],float(r["target"]),count,wins,float(r["mean_win"]),
                        float(r["mean_loss"]),float(r["net"])])
    return dict(rows=samples,n=len(rows),positive=sum(float(r["net"])>0 for r in rows))


def daily_checks(folder,mode):
    def records(name):
        with (folder/name).open(encoding="utf-8") as file:
            return [r for r in csv.DictReader(file) if r["market"]==mode]
    required=("cross/combined.csv","stops.csv","separate/stops.csv","december/summary.csv","december/stops.csv")
    if not all((folder/name).exists() for name in required):
        return None
    cross={(r["width"],r["period"]):r for r in records("cross/combined.csv")}
    widths=[]
    for w in ("0","4","8","32"):
        all_days=cross[w,"full"]
        widths.append([int(w),int(all_days["active"]),int(all_days["wins"]),float(all_days["cagr"]),
                       float(cross[w,"recent"]["cagr"]),float(all_days["breadth_net"])])
    dec,=records("december/summary.csv")
    if not math.isclose(float(dec["balance"]),CAPITAL+float(dec["pnl"]),abs_tol=1e-8):
        raise ValueError("December cash discrepancy")
    separate={r["stop"]:r for r in records("separate/stops.csv") if r["period"]=="full"}
    short={r["stop"]:r for r in records("december/stops.csv")}
    stops=[]
    for row in records("stops.csv"):
        if row["period"]!="full":
            continue
        s=row["stop"]
        stops.append([float(s),int(row["stop_hits"]),float(row["worst_extra"]),float(row["cagr"]),
                      float(separate[s]["cagr"]),float(short[s]["net"])])
    if not math.isclose(float(short["0.08"]["net"]),float(dec["net"]),abs_tol=1e-10):
        raise ValueError("December reference changed")
    return dict(widths=widths,stops=stops,dec=[float(dec[k]) for k in
                ("wins","filled","net","btc","balance","gross","fees","slip")])


def frequency(mode):
    source=OUT.parent/"frequency"/"summary.csv"
    if not source.exists() or not (OUT/"wait.csv").exists():
        return None
    with source.open(encoding="utf-8") as file:
        rows={r["rule"]:r for r in csv.DictReader(file)
              if r["period"]=="full" and r["market"]==mode}
    extra=OUT.parent/"rebound_flow"/"summary.csv"
    if extra.exists():
        with extra.open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if (r["market"]==mode and r["period"]=="full" and r["model"]=="combined"
                        and r["drop"]=="2" and r["rule"] in ("absorb","recovery")):
                    rows[r["rule"]]=dict(r,active_days=r["days"])
    checks=read("wait.csv")
    return dict(models={k:[int(r["active_days"]),float(r["cagr"]),float(r["minute_dd"]),
                           float(r["extra_compounded"])] for k,r in rows.items()},
                waits={r["group"]:[int(r["starts"]),float(r["median_days"]),float(r["within7"]),
                                    float(r["within30"])] for r in checks})


def later(btc,cost):
    """Show the prior comparison's different endpoint only if both accounts stayed flat."""
    from benchmark import CACHE,current,BOUNDARY
    from btc_strength import strength
    if not CACHE.exists() or BOUNDARY!=LAST:
        return None
    cutoff,recent,events=current()
    if cutoff<=LAST or events.peer.any():
        return None
    if not np.allclose(btc[3,-96:],recent[3,0,:96],rtol=1e-10):
        raise ValueError("BTC archive overlap differs")
    closes=np.r_[btc[3],recent[3,0,96:]]
    for day in range(LAST,cutoff,DAY):
        k=(day-FIRST)//STEP
        if strength(closes[k-1-30*96:k:96]).fixed:
            return None
    return dict(time=utc(cutoff),btc=CAPITAL*closes[-1]/btc[0,0]*cost.sell/cost.buy,
                move=closes[-1]/btc[3,-1]-1)


def build():
    dates=list(months("2022-01","2026-12"))
    trades=read("trades.csv")
    results=read("summary.csv")
    rolling=read("rolling.csv")
    years=read("years.csv")
    checks=read("checks.csv")
    btc=panel()[:,POOL.index("BTC"),(FIRST-ORIGIN)//STEP:]
    ends=[(stamp(following(m)+"-01")-FIRST)//STEP-1 for m in dates]
    closes=btc[3]
    if not np.isfinite(closes[ends]).all() or len(closes)!=ends[-1]+1:
        raise ValueError("Missing month-end close")
    data={}
    export=[]
    for market in MARKETS[:2]:
        mode=market.label
        fee=Costs(slip=market.slip)
        path=CAPITAL*closes[~np.isnan(closes)]/btc[0,0]*fee.sell/fee.buy
        curve=np.r_[CAPITAL,path]
        balance=[CAPITAL,*(CAPITAL*closes[ends]/btc[0,0]*fee.sell/fee.buy)]
        series=dict(btc=dict(bal=balance,dd=float(np.max(1-curve/np.maximum.accumulate(curve))),
                             cagr=(balance[-1]/CAPITAL)**(365.2425*DAY/(LAST-FIRST))-1))
        for rule in ("both","fixed"):
            def matches(r):
                return r["market"]==mode and r["rule"]==rule and r.get("basket","main")=="main"
            summary={r["period"]:r for r in results if matches(r)}
            full=summary["full"]
            windows=next(r for r in rolling if matches(r))
            log=[r for r in trades if matches(r)]
            balance=[CAPITAL]
            for m in dates:
                gain=math.fsum(float(r["pnl"]) for r in log if r["planned_utc"].startswith(m))
                balance.append(balance[-1]+gain)
            for r in years:
                if matches(r):
                    i=(int(r["year"])-2022)*12
                    if not math.isclose(balance[min(i+12,len(dates))]/balance[i]-1,float(r["net"]),abs_tol=1e-10):
                        raise ValueError("Yearly ledger mismatch")
            if not math.isclose(balance[-1]/CAPITAL-1,float(full["net"]),abs_tol=1e-10):
                raise ValueError("Account balance mismatch")
            series[rule]=dict(bal=balance,dd=float(full["minute_dd"]),cagr=float(full["cagr"]),
                              trades=int(full["trades"]),positive=int(windows["positive"]),
                              worst=float(windows["worst"]),median=float(windows["median"]),
                              target=int(windows["target"]),skip=float(summary["skip_nov24"]["cagr"]))
        data[mode]=series
        data[mode]["frequency"]=frequency(mode)
        daily=OUT.parent/"daily"/"targets.csv"
        data[mode]["switchTest"]=switch_results(daily.parent,mode)
        data[mode]["dailyChecks"]=daily_checks(daily.parent,mode)
        data[mode]["passive"]=passive_checks(daily.parent,mode)
        data[mode]["premium"]=premium_checks(daily.parent,mode)
        data[mode]["morning"]=morning_checks(daily.parent,mode)
        data[mode]["retry"]=retry_checks(daily.parent,mode)
        data[mode]["impulses"]=impulse_checks(daily.parent,mode)
        data[mode]["turns"]=turn_checks(daily.parent,mode)
        data[mode]["ranking"]=evening_checks(daily.parent,mode)
        data[mode]["extraChecks"]=exit_checks(daily.parent,mode)
        data[mode]["bookChecks"]=book_checks(daily.parent,mode)
        data[mode]["consistency"]=consistency_checks(daily.parent,mode)
        data[mode]["interest"]=interest_checks(daily.parent,mode)
        data[mode]["bid"]=bid_checks(daily.parent,mode)
        data[mode]["exitTime"]=evening_time_checks(daily.parent,mode)
        data[mode]["learnedExit"]=learned_exit_checks(daily.parent,mode)
        data[mode]["entryClock"]=entry_clock_checks(daily.parent,mode)
        data[mode]["entryModel"]=entry_model_checks(daily.parent,mode)
        data[mode]["adaptiveTarget"]=adaptive_target_checks(daily.parent,mode)
        data[mode]["response"]=response_checks(daily.parent,mode)
        data[mode]["weekly"]=weekly_checks(daily.parent,mode)
        data[mode]["weeklyWindows"]=weekly_window_checks(daily.parent,mode)
        data[mode]["weeklyOpportunity"]=weekly_opportunity_checks(daily.parent,mode)
        data[mode]["weeklyExecution"]=weekly_execution_checks(daily.parent,mode)
        data[mode]["weeklyRetry"]=weekly_retry_checks(daily.parent)
        data[mode]["weeklySession"]=weekly_session_checks(daily.parent,mode)
        data[mode]["midnightRisk"]=midnight_checks(daily.parent,mode)
        data[mode]["midnightChoices"]=midnight_choices(daily.parent,mode)
        data[mode]["midnightExecution"]=midnight_execution(daily.parent,mode)
        data[mode]["confirmation"]=midnight_confirmation_checks(daily.parent,mode)
        data[mode]["weeklyReversals"]=weekly_reversal_checks(daily.parent,mode)
        data[mode]["weeklyTrend"]=weekly_trend_checks(daily.parent,mode)
        data[mode]["trendRisk"]=trend_risk_checks(daily.parent,mode)
        data[mode]["trendStarts"]=trend_start_checks(daily.parent,mode)
        data[mode]["weeklyLock"]=weekly_lock_checks(daily.parent,mode)
        data[mode]["weeklyFlow"]=weekly_flow_checks(daily.parent,mode)
        if daily.exists():
            with daily.open(encoding="utf-8") as file:
                data[mode]["daily"]=[
                    [r["rule"],float(r["target"]),int(r["active"]),int(r["wins"]),
                     float(r["cagr"]),float(r["dd"]),float(r["extra_net"])]
                    for r in csv.DictReader(file) if r["market"]==mode and r["period"]=="full"
                    and float(r["target"]) in (0.,.006)]
            costs=daily.with_name("extra_costs.csv")
            if costs.exists():
                with costs.open(encoding="utf-8") as file:
                    row=next(r for r in csv.DictReader(file) if r["market"]==mode
                             and r["period"]=="full" and r["rule"]=="evening" and float(r["target"])==.006)
                    data[mode]["eveningCosts"]=[float(row[k]) for k in
                        ("filled","gross_usdt","fees_usdt","slippage_usdt","net_usdt")]
        if (OUT/"entry_split.csv").exists():
            entries=read("entry_split.csv")
            data[mode]["entries"]={r["size"]+"_"+r["policy"]:[float(r["cagr"]),float(r["dd"]),
                                     int(r["after60"]),float(r["filled"])]
                                   for r in entries if r["market"]==mode and r["volume"]=="total"
                                   and r["period"]=="full"}
        data[mode]["later"]=later(btc,fee)
        data[mode]["check"]={r["basket"]+r["rule"]:float(r["net" if r["basket"]=="2021" else "cagr"])
                             for r in checks if r["market"]==mode and r["rule"] in ("both","fixed")}
        for i,m in enumerate(dates,1):
            export.append([mode,m,*(series[r]["bal"][i] for r in ("both","fixed","btc"))])
        print(mode,[(name,round(s["bal"][-1],2),round(s["cagr"],5),round(s["dd"],5))
                    for name,s in series.items() if name in ("btc","fixed","both")])
    save_csv(OUT/"balances.csv","market month strength early btc",export)
    template=Path(__file__).with_name("strength.html").read_text(encoding="utf-8")
    atomic(OUT/"index.html",template.replace("__DATA__",json.dumps(data,allow_nan=False)))


if __name__=="__main__":
    build()
