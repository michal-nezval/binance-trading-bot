"""Offline 2 x 2 comparison on fixed Binance L2 days. Never open a live ledger."""
import argparse
import csv
import math
import sqlite3
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
from contextlib import ExitStack,closing

from report import save_csv
from ws_basket_replay import merged,packets
from ws_holdout import DAYS,MARKETS,MINUTES,fetch,signals
from ws_paper import Trial,MIN,qualifies,evaluate,CAPITAL
from ws_replay import ledger,OUT

FRESH=("2026-06-01","2026-07-01","2026-08-01")
RULES={"account23":(False,False),"strong":(True,False),
       "break":(False,True),"both":(True,True)}
FOLDER=OUT/"bounce"
BREAK="Pod minimem před odrazem"


class Variant(Trial):
    def __init__(self,db,rule):
        super().__init__(db,paired=True)
        self.strong,self.early=RULES[rule]
        self.lows={}
        self.interruptions=[]

    def decide(self,r):
        s=self.state
        a,t=r["asset"],r["t"]
        pos=s["pos"]
        if not pos and not s["pending"] and self.strong:
            m=self.metrics.get(a)
            if not qualifies(m) or m["bounce"]<.003:
                return
            current=evaluate(self.history[a])
            if not current or current["bounce"]<.003:
                return
        super().decide(r)
        # Standard exits take precedence. Only signal here, sell on a later update.
        if (self.early and pos and pos["asset"]==a and not pos.get("exit")
                and t>pos["entry"] and r["id"]>pos["last_id"] and r["bid"]<self.floor):
            pos.update(exit=t,reason=BREAK,last_id=r["id"])
            self.log(t,a,"EXIT",BREAK,r)

    def log(self,t,a,action,reason,detail,*args):
        if action=="SIGNAL":
            self.floor=min(price for ts,price,_ in self.history[a] if ts>t-3*MIN)
            self.lows[t]=self.floor
        super().log(t,a,action,reason,detail,*args)


class Feed(Trial):
    """Compute price and book metrics once, keep the four portfolios separate."""
    def __init__(self,db,trials):
        self.trials=trials
        super().__init__(db)

    def gap(self,a,t,reason):
        super().gap(a,t,reason)
        for trial in self.trials:
            pos=trial.state["pos"]
            if pos and a in (None,pos["asset"]):
                trial.interruptions.append(pos["entry"])
            trial.gap(a,t,reason)

    def decide(self,r):
        for trial in self.trials:
            s=trial.state
            if self.state["day"]!=s["day"]:
                s.update(day=self.state["day"],buys=0)
            trial.history=self.history
            trial.metrics=self.metrics
            trial.decide(r)


def simulate(day):
    results=[]
    orders=[]
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        trials={k:Variant(db(),k) for k in RULES}
        feed=Feed(db(),list(trials.values()))
        seen=set()
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            if r["type"]=="gap":
                feed.gap(r["asset"],r["t"],r.get("reason","Snapshot reset"))
            else:
                seen.add(r["asset"])
                feed.tick(r,r["received"])
        if seen!=set(MARKETS):
            raise ValueError("Incomplete basket")
        for name,trial in trials.items():
            trades=ledger(trial)
            entries=list(signals(trial))
            if trial.strong and any(e[3]<.003 for e in entries):
                raise ValueError("Weak rebound entered")
            gross=math.fsum(r[-2] for r in trades)
            net=math.fsum(r[-1] for r in trades)
            results.append([day,name,feed.updates,feed.gaps,len(entries),len(trades),
                            trial.state["wins"],sum(r[5]==BREAK for r in trades),gross,gross-net,net])
            for r in trades:
                # Count resets during exposure on this pair. A reset on another pair
                # can still change which signal would have been first.
                gaps=trial.interruptions.count(r[2])
                orders.append([day,name,*r,trial.lows[r[1]],gaps])
    if day in DAYS:
        with (OUT/"holdout/trades.csv").open(encoding="utf-8-sig") as src:
            original=[list(r.values()) for r in csv.DictReader(src) if r["day"]==day and r["rule"]=="account23"]
        if original!=[list(map(str,r[:-2])) for r in orders if r[1]=="account23"]:
            raise ValueError("Baseline failed to reproduce")
    print(day,[(r[1],r[5],r[7],round(r[-1],4)) for r in results],flush=True)
    return results,orders


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(simulate,(*DAYS,*FRESH)))
    FOLDER.mkdir(parents=True,exist_ok=True)
    save_csv(FOLDER/"days.csv","day rule updates gaps signals trades wins breaks gross_usdt costs_usdt net_usdt",
             [r for summary,_ in results for r in summary])
    save_csv(FOLDER/"trades.csv","day rule asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt low exposure_gaps",
             [r for _,trades in results for r in trades])


def audit_day(day):
    from ws_replay_audit import read,original,verify,check
    trades=[r for r in read("bounce/trades.csv") if r["day"]==day]
    days=read("bounce/days.csv")
    books={}
    for asset in MARKETS:
        times={int(v) for row in trades if row["asset"]==asset for k,v in row.items() if k.endswith("_ms")}
        if times:
            books[asset]=original(day,asset+"USDT",MINUTES,times)
    totals=[]
    for name,(strong,early) in RULES.items():
        expected,=[r for r in days if (r["day"],r["rule"])==(day,name)]
        net=gross=wins=count=breaks=0
        for r in trades:
            if r["rule"]!=name:
                continue
            snaps=books[r["asset"]]
            floor=float(r["low"])
            bounce=snaps[int(r["signal_ms"])].bids[0][0]/floor-1
            if not (.003 if strong else .0015)<=bounce<=.006:
                raise ValueError("Invalid bounce")
            g,n=verify(r,snaps,CAPITAL+net,early=(floor,BREAK) if early else None)
            gross+=g
            net+=n
            count+=1
            wins+=n>0
            breaks+=r["reason"]==BREAK
        fields="trades wins breaks gross_usdt costs_usdt net_usdt".split()
        vals=[count,wins,breaks,gross,gross-net,net]
        for k,v in zip(fields,vals):
            check(float(expected[k]),v)
        totals.append([day,name,*vals])
    if sum(r[2] for r in totals)!=len(trades):
        raise ValueError("Unexpected rule")
    print(day,len(trades),"verified",flush=True)
    return totals


def audit():
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(audit_day,(*DAYS,*FRESH)))
    rows=[row for items in results for row in items]
    header="trades wins breaks gross_usdt costs_usdt net_usdt"
    save_csv(FOLDER/"audit.csv","day rule "+header,rows)
    sums=[]
    for period,dates in (("development",DAYS),("fresh",FRESH)):
        for name in RULES:
            group=[r for r in rows if r[0] in dates and r[1]==name]
            sums.append([period,name,*[sum(r[i] for r in group) for i in range(2,8)]])
            print(sums[-1])
    save_csv(FOLDER/"comparison.csv","period rule "+header,sums)
    attribution()


def attribution():
    """Separate the effect of a sale at the same entry from changed later purchases."""
    from ws_replay_audit import read,check
    trades=read("bounce/trades.csv")
    rows=[]
    for day in (*DAYS,*FRESH):
        for normal,early in (("account23","break"),("strong","both")):
            def index(rule):
                group=[r for r in trades if r["day"]==day and r["rule"]==rule]
                lookup={(r["asset"],int(r["entry_ms"])):r for r in group}
                if len(group)!=len(lookup):
                    raise ValueError("Duplicate buy")
                return lookup
            before,after=index(normal),index(early)
            for asset,t in sorted(before.keys()|after.keys(),key=lambda key:key[1]):
                b=before.get((asset,t))
                a=after.get((asset,t))
                label="matched" if a and b else "added" if a else "omitted"
                change=float(a["net_usdt"] if a else 0)-float(b["net_usdt"] if b else 0)
                equal_cost=None
                if a and b:
                    equal_cost=float(a["net_usdt"])*float(b["cost"])/float(a["cost"])-float(b["net_usdt"])
                rows.append([day,normal,early,asset,t,label,b and b["exit_ms"],a and a["exit_ms"],
                             b and b["net_usdt"],a and a["net_usdt"],change,equal_cost])
            expected=sum(float(r["net_usdt"]) for r in after.values())-sum(float(r["net_usdt"]) for r in before.values())
            check(sum(r[-2] for r in rows if r[:2]==[day,normal]),expected)
    save_csv(FOLDER/"paired.csv","day baseline early asset entry_ms status baseline_exit_ms early_exit_ms "
             "baseline_net early_net delta_usdt same_cost_delta_usdt",rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--download",action="store_true")
    mode.add_argument("--audit",action="store_true")
    args=parser.parse_args()
    if args.download:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(fetch,FRESH))
    elif args.audit:
        audit()
    else:
        run()
