"""Replay a single primary top-up with the same paper budget and stop as the live simulator."""
import csv
import math
from dataclasses import replace

from book_stress import profile
from daily_switch import evaluate
from exit_sensitivity import resample
from exits import MARKETS
from liquidity import FEE,RULES,retry_partial
from datetime import datetime,timezone
from prior_size import sizing
from regime_test import FIRST,LAST,SPLIT,START,END
from report import save_csv
from response_account import compare
from spot_archive import months
from weekly_execution import OUT
from weekly_policy import allowed
from weekly_quote_replay import execute_at,synthetic,verified
from weekly_replay import activity
from weekly_windows import inputs


def timestamp(t):
    return datetime.fromtimestamp(t/1000,timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def top_up(case,records,quotes=None):
    if case not in ("all","ada","others"):
        raise ValueError("Invalid retry group")

    def buy(o,grid,second,spread,depth,first,allocation,receipt,previous_bid):
        a=o.pair[:-4]
        if case!="all" and (case=="ada")!=(a=="ADA"):
            return None
        qty,paid=receipt
        stop=paid/(1+FEE)/qty*(1-RULES.stop)
        if previous_bid<=stop:
            return None
        at,depth,spread=quotes(o.time,a) if quotes else (second+60,depth,spread)
        later=replace(synthetic(o,grid,at,spread,depth),update_id=first.update_id+1)
        if later.bids[0][0]<=stop:
            return None
        pos=dict(qty=qty,cost=paid,stop=stop,entry=first.time,
                 retry=dict(left=allocation-paid,id=first.update_id))
        state=dict(cash=allocation-paid,positions={a:pos})
        event=retry_partial(state,a,later,later.time)
        if not event or event[1]!="BUY":
            return None
        _,_,amount,spent,_,_=event
        if ("retry" in pos or pos["stop"]<stop or state["cash"]< -1e-7
                or not math.isclose(pos["cost"],paid+spent)):
            raise ValueError("Invalid paper retry")
        records.append([timestamp(first.time),timestamp(later.time),o.pair,allocation,paid,spent,
                        first.asks[0][0],later.asks[0][0],int(grid[at-1][6]>0),stop,pos["stop"]])
        return amount,spent,later.asks[0][0]
    return buy


def run():
    with (OUT/"quotes.csv").open(encoding="utf-8") as file:
        refs={(r["period"],int(r["delay_s"]),r["book"]):r for r in csv.DictReader(file)}
    plan,trend,bars=inputs()
    ticks=verified(plan,bars)
    params=profile()
    idx=resample(len(list(months(START,END))))
    rows,trades=[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for second in (13,17,55):
            for book in ("median","stress"):
                ref=refs[label,second,book]
                for case in ("none","all","ada","others"):
                    records,audit,parts=[],[],[]
                    executor=execute_at(ticks,params,book,second,audit,
                                        second_fill=top_up(case,records) if case!="none" else None)
                    stats,log=evaluate(plan,trend,bars,MARKETS[0],left,right=LAST,parts=parts,
                                       size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                       base_executor=executor,extra_executor=executor)
                    if stats[9] or stats[10] or len(log)!=len(audit):
                        raise ValueError("Incomplete retry replay")
                    coverage,_=activity(log,left,LAST)
                    if case=="none":
                        baseline=parts
                        if any(not math.isclose(stats[i],float(ref[key]),abs_tol=1e-10)
                               for i,key in ((4,"cagr"),(5,"dd"))):
                            raise ValueError("Reference changed")
                    diff=stats[4]-float(ref["cagr"])
                    checks=[""]*3
                    if label=="full":
                        delta,*checks=compare(baseline,parts,idx)[:4]
                        if not math.isclose(delta,diff,abs_tol=1e-9):
                            raise ValueError("Calendar mismatch")
                    key=[label,second,book,case]
                    rows.append([*key,len(records),sum(r[2]=="ADAUSDT" for r in records),
                                 sum(not r[8] for r in records),*stats[4:6],*coverage[:3],diff,*checks])
                    trades.extend([*key,*r] for r in records)
                    print(*key,len(records),f"{stats[4]:+.3%}",f"{diff:+.3%}",flush=True)
    save_csv(OUT/"retry.csv","period delay_s book case retries ada stale cagr dd weeks active_weeks "
             "win_weeks delta p05 p95 ex3",rows)
    save_csv(OUT/"retry_trades.csv","period delay_s book case first_utc second_utc pair allocation paid "
             "added ask1 ask2 traded_prev_second stop1 stop2",trades)


if __name__=="__main__":
    run()
