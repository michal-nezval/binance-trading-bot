"""Reprice both attempts with adjacent observed spreads, depth and timing at each slot."""
import csv
import numpy as np

from book_pairs import paired_snapshots
from book_stress import OUT as SAMPLE
from daily_switch import evaluate
from exits import MARKETS
from market import STEP
from prior_size import sizing
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from weekly_execution import OUT
from weekly_policy import allowed
from weekly_quote_replay import execute_at,verified
from weekly_replay import activity
from weekly_retry import top_up
from weekly_windows import inputs


def schedule(pairs,shift):
    """Same observed pair for all assets in one slot. Cycle through all pairs across shifts."""
    def pick(t):
        return pairs[(t//STEP+shift)%len(pairs)]
    def first(t):
        slot,u,_,before,_=pick(t)
        return (u-slot)//1000,{a:(d,s,d,s) for a,(d,s) in before.items()}
    def second(t,a):
        slot,_,v,_,after=pick(t)
        return (v-slot)//1000,*after[a]
    return first,second


def run():
    with (SAMPLE/"sample.csv").open(encoding="utf-8") as file:
        pairs=list(paired_snapshots(csv.DictReader(file)))
    if not pairs or any(not 1000<=u-slot<60000<=v-slot<120000 or v-u<30000
                        for slot,u,v,_,_ in pairs):
        raise ValueError("Invalid pair timing")
    plan,trend,bars=inputs()
    ticks=verified(plan,bars)
    rows=[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for shift in range(len(pairs)):
            before,after=schedule(pairs,shift)
            for retry in (False,True):
                attempts,audit=[],[]
                executor=execute_at(ticks,before,"median",None,audit,
                                    second_fill=top_up("all",attempts,after) if retry else None)
                stats,log=evaluate(plan,trend,bars,MARKETS[0],left,right=LAST,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10] or len(log)!=len(audit):
                    raise ValueError("Incomplete paired replay")
                coverage,_=activity(log,left,LAST)
                result=[*stats[4:6],*coverage[1:3]]
                if not retry:
                    base=result
            rows.append([label,shift,*base,*result,len(attempts),sum(r[2]=="ADAUSDT" for r in attempts),
                         result[0]-base[0],result[1]-base[1],result[3]-base[3]])
            if shift%10==0:
                print(label,shift,len(attempts),rows[-1][-3:],flush=True)
        data=np.array([r[2:] for r in rows if r[0]==label])
        print(label,np.quantile(data,[0,.5,1],axis=0),flush=True)
    save_csv(OUT/"paired_retry.csv","period shift cagr dd active win retry_cagr retry_dd retry_active "
             "retry_win retries ada delta dd_delta win_delta",rows)


if __name__=="__main__":
    run()
