"""Rebuild books at receipt timestamps and compare timing and outcomes per signal."""
from concurrent.futures import ProcessPoolExecutor
import math
import statistics

from report import save_csv
from ws_latency import DELAYS,DEST,DAYS,FRESH,MARKETS,MINUTES
from ws_replay_audit import verify,original,read,check,CAPITAL


def audit_day(day):
    trades=[r for r in read("latency/trades.csv") if r["day"]==day]
    days=[r for r in read("latency/days.csv") if r["day"]==day]
    books={}
    for asset in MARKETS:
        times={int(r[k]) for r in trades if r["asset"]==asset
               for k in ("signal_ms","entry_ms","exit_signal_ms","exit_ms")}
        if times:
            books[asset]=original(day,asset+"USDT",MINUTES,times)
    count=0
    for d in days:
        variant,account=d["variant"],d["account"]
        buy_delay,sell_delay=DELAYS[variant]
        gross=net=wins=n=0
        last=None
        for r in trades:
            if (r["variant"],r["account"])!=(variant,account):
                continue
            snapshots=books[r["asset"]]
            s,b,e,x=[int(r[k]) for k in ("signal_ms","entry_ms","exit_signal_ms","exit_ms")]
            if last is not None and s<last+1800000:
                raise ValueError("Invalid next purchase time")
            last=x
            for first,second,delay,k in ((s,b,buy_delay,"elapsed_buy"),(e,x,sell_delay,"elapsed_sell")):
                elapsed=int(snapshots[second].time)-int(snapshots[first].time)
                if elapsed!=int(r[k]) or elapsed<delay or second-first<max(delay,1000):
                    raise ValueError(f"{day} {variant} timing mismatch")
            g,pnl=verify(r,snapshots,CAPITAL+net)
            n+=1
            count+=1
            gross+=g
            net+=pnl
            wins+=pnl>0
        for k,v in (("trades",n),("wins",wins),("gross_usdt",gross),("net_usdt",net)):
            check(float(d[k]),v)
    if count!=len(trades) or len(days)!=2*len(DELAYS):
        raise ValueError("Incomplete audit")
    print(day,count,"verified",flush=True)
    return count


def summarize(days,trades):
    rows=[]
    pairs=[]
    for account in ("account23","control"):
        for variant in DELAYS:
            group=[d for d in days if (d["account"],d["variant"])==(account,variant)]
            if sorted(r["day"] for r in group)!=sorted((*DAYS,*FRESH)):
                raise ValueError("Incomplete days")
            orders={(r["day"],r["asset"],r["signal_ms"]):r for r in trades
                    if (r["account"],r["variant"])==(account,variant)}
            if len(orders)!=sum(int(d["trades"]) for d in group):
                raise ValueError("Duplicate signal")
            net=[float(r["net_usdt"]) for r in group]
            pnl=math.fsum(net)
            if variant=="base":
                baseline,original=pnl,orders
            shared=orders.keys()&original.keys()
            delta=0.
            for key in sorted(shared):
                a,b=original[key],orders[key]
                difference=float(b["net_usdt"])-float(a["net_usdt"])
                delta+=difference
                pairs.append([account,variant,*key,a["entry_ms"],b["entry_ms"],a["exit_ms"],b["exit_ms"],
                              a["reason"],b["reason"],a["net_usdt"],b["net_usdt"],difference])
            buys=[int(r["elapsed_buy"]) for r in orders.values()]
            sales=[int(r["elapsed_sell"]) for r in orders.values()]
            rows.append([account,variant,sum(int(r["signals"]) for r in group),sum(int(r["skips"]) for r in group),
                         len(orders),sum(int(d["wins"]) for d in group),sum(x>0 for x in net),pnl,pnl-max(net),
                         pnl-baseline,len(shared),delta,pnl-baseline-delta,
                         sum(v<1000 for v in buys),sum(v<1000 for v in sales),
                         statistics.median(buys) if buys else "",statistics.median(sales) if sales else "",
                         sum(int(r["exposure_gaps"])>0 for r in orders.values())])
    return rows,pairs


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        n=sum(pool.map(audit_day,(*FRESH,*DAYS)))
    rows,pairs=summarize(read("latency/days.csv"),read("latency/trades.csv"))
    if n!=sum(r[4] for r in rows):
        raise ValueError("Missing orders")
    save_csv(DEST/"summary.csv","account variant signals skipped trades wins positive_days net_usdt excluding_best_day "
             "delta common_signals common_delta other_delta early_buys early_sales median_buy_ms median_sale_ms gaps",rows)
    save_csv(DEST/"paired.csv","account variant day asset signal_ms original_buy buy original_sell sell "
             "original_reason reason original_net net delta",pairs)


if __name__=="__main__":
    run()
