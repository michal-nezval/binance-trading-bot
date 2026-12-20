"""Exercise the actual paper engine on disposable copies. No price forecasts or P&L."""
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from daily_policy import laggard,SYMBOLS
from liquidity import Snapshot,account_step
from market import STEP,HOUR,utc
from report import save_csv
from spot_archive import ASSETS,DAY
from weekly_policy import eligible

MIN=60000
DB=Path("data/reversal-v2.sqlite3")
OUT=Path("reports/reversal/drill")
ACCOUNTS=(20,22)
CASES=("pass","weak","missing","wide","late","delayed_review","stop")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def clone(source):
    db=sqlite3.connect(":memory:")
    source.backup(db)
    return db


def state(db,k):
    return json.loads(db.execute("SELECT state FROM liquidity WHERE id=?",(k,)).fetchone()[0])


def coverage(db,k):
    s=state(db,k)
    times=[t for t, in db.execute("SELECT t FROM paper_equity WHERE account=? ORDER BY t",(k,))]
    check(times and times[-1]==s["last_observation"],"Account and equity clocks disagree")
    quarters=range(times[0]//STEP*STEP,times[-1]//STEP*STEP+1,STEP)
    ready=dict(db.execute("SELECT boundary,ready FROM paper_decision WHERE account=?",(k,)))
    gaps=[b-a for a,b in zip(times,times[1:])]
    mins={t//MIN:t for t in times}
    windows=[t for t in quarters if t>=times[0]+3*MIN]
    covered=0
    for boundary in windows:
        prior=[mins.get(boundary//MIN-i) for i in (3,2,1)]
        if all(prior) and all(30000<=b-a<=90000 for a,b in zip(prior,prior[1:])):
            covered+=1
    return [k,utc(times[0]),utc(times[-1]),len(times),max(gaps,default=0)/1000,
            sum(x>3*MIN for x in gaps),sum(bool(ready.get(t)) for t in quarters),len(quarters),
            covered,len(windows),int(eligible(db,k,times[-1]//DAY+1)),len(s["positions"])]


def schedule(db):
    # Freeze a recent complete sequence of actual observation times. Use a single clock
    # from account 20 because account 22 may not have existed for the full window.
    times=[r[0] for r in db.execute("SELECT t FROM paper_equity WHERE account=20 ORDER BY t")]
    end=times[-1]
    anchor=(end-98*MIN)//STEP*STEP
    start=(end//DAY+1)*DAY
    ticks=[t-anchor for t in times if anchor<=t<anchor+98*MIN]
    check(ticks and ticks[0]<MIN and ticks[-1]>=97*MIN,"Incomplete observation window")
    return anchor,start,ticks


def setup(db,anchor,start):
    for k in ACCOUNTS:
        s=state(db,k)
        check(not s["positions"] and eligible(db,k,start//DAY),"Account is already occupied or on cooldown")
    # Shift only the already closed quarters. No new quotes from the future of the drill.
    rows=db.execute("SELECT asset,t,o,h,l,c FROM quotes WHERE t>=? AND t<? ORDER BY t",
                    (anchor-17*STEP,anchor)).fetchall()
    check(len(rows)==17*len(ASSETS),"Incomplete 4h history")
    db.executemany("INSERT INTO quotes VALUES(?,?,?,?,?,?)",
                   ((a,t+start-anchor,*values) for a,t,*values in rows))
    expected=laggard(db,anchor,account=20) if anchor%DAY==0 else None
    close={(a,t):c for a,t,_,_,_,c in rows}
    ranked=min(SYMBOLS,key=lambda a:close[a,anchor-STEP]/close[a,anchor-17*STEP])
    check(not expected or expected==ranked,"Original ranking differs")
    check(all(laggard(db,start,account=k)==ranked for k in ACCOUNTS),"Shifted ranking differs")
    return ranked,{a:close[a,anchor-STEP] for a in ASSETS}


def fixture(asset,base,seq,t,elapsed,case):
    minute=elapsed//MIN
    depth=50000.
    bid=base
    if minute in (12,13,14):
        depth=50000.+(minute-12)*10000.
        if case=="weak" and minute==14:
            depth=45000.
    elif minute>=90:
        bid*=1.01
    elif minute>=16:
        bid*=.90 if case=="stop" else .998
    ask=bid*(1.002 if case=="wide" and minute==15 else 1.0001)
    return Snapshot(asset,t-1000,seq,[(bid,depth/bid)],[(ask,depth/ask)],
                    1e6,5e5,1000,bid,reserve=10000.)


def play(db,anchor,start,ticks,case):
    check(case in CASES,"Unknown scenario")
    selected,prices=setup(db,anchor,start)
    seq={a:max(state(db,k)["ids"][a] for k in ACCOUNTS) for a in ASSETS}
    ids={k:db.execute("SELECT COALESCE(max(rowid),0) FROM fills WHERE account=?",(k,)).fetchone()[0]
         for k in ACCOUNTS}
    initial={k:state(db,k)["cash"] for k in ACCOUNTS}
    neutral=SimpleNamespace(leaders=[],strong=False,recent=[])
    rsi={a:50. for a in ASSETS}
    for i,elapsed in enumerate(ticks,1):
        m=elapsed//MIN
        if ((case=="missing" and m==13) or (case=="late" and 15<=m<=17)
                or (case=="delayed_review" and 75<=m<=77)):
            continue
        t=start+elapsed
        books={a:fixture(a,prices[a],seq[a]+i,t,elapsed,case) for a in ASSETS}
        with db:
            for k in ACCOUNTS:
                account_step(db,books,t,k,{},neutral,rsi)
    results=[]
    checks=db.execute("SELECT t,phase,result FROM dynamic_checks WHERE t>=? ORDER BY t",(start,)).fetchall()
    for k in ACCOUNTS:
        events=db.execute("SELECT t,asset,side,qty,value,pnl,reason FROM fills "
                          "WHERE account=? AND rowid>? ORDER BY rowid",(k,ids[k])).fetchall()
        buys=[r for r in events if r[2]=="BUY"]
        sales=[r for r in events if r[2]=="SELL"]
        status=db.execute("SELECT status,targets FROM paper_decision WHERE account=? AND boundary=?",
                          (k,start)).fetchone()
        check(status and status[1]==selected,"Wrong symbol or midnight not armed")
        skipped=case in ("wide","late") or (k==22 and case in ("missing","weak"))
        check(status[0]==("late" if case=="late" else "skipped" if skipped else "bought"),"Wrong decision")
        check(len(buys)==int(not skipped) and not state(db,k)["positions"],"Purchase or settlement mismatch")
        check(all(r[1]==selected for r in events),"Unexpected asset")
        check(math.isclose(initial[k]+math.fsum(r[5] for r in sales),state(db,k)["cash"],abs_tol=1e-8,rel_tol=0),
              "Cash mismatch")
        if buys:
            check(start+STEP<=buys[0][0]<=start+STEP+2*MIN and 0<buys[0][4]<=initial[k]*.0125+1e-8,
                  "Entry time or allocation")
            check(math.isclose(sum(r[3] for r in sales),buys[0][3],abs_tol=1e-10,rel_tol=0),"Quantity mismatch")
            check(all(r[0]>buys[0][0] for r in sales),"Sale before purchase")
        gate=next((v for _,phase,v in checks if phase=="entry"),"") if k==22 else ""
        review=next(((t,v) for t,phase,v in checks if phase=="hour"),None) if k==22 else None
        if k==22:
            check(gate=={"weak":"weak","missing":"missing","late":""}.get(case,"pass"),"Wrong book filter")
            if case=="pass":
                check(review and review[1]=="exit" and review[0]>=buys[0][0]+HOUR and
                      len(sales)==5 and sales[0][0]>review[0],"Bad delayed exit")
            elif case=="delayed_review":
                check(review and review[1]=="late","Missed review was used")
            else:
                check(not review,"Unexpected review")
        results.append([case,k,selected,status[0],gate,review[1] if review else "",len(buys),len(sales),
                        sales[-1][-1] if sales else "",len(state(db,k)["positions"])])
    return results


def run():
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as src,closing(clone(src)) as frozen:
        coverage_rows=[coverage(frozen,k) for k in ACCOUNTS]
        anchor,start,ticks=schedule(frozen)
        rows=[]
        for case in CASES:
            with closing(clone(frozen)) as db:
                rows.extend(play(db,anchor,start,ticks,case))
        print(coverage_rows,utc(anchor),len(ticks))
        for r in rows:
            print(r)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"coverage.csv","account start_utc last_utc observations max_gap_seconds gaps_over_3m ready "
             "quarters complete_triplets windows eligible_next_day open",coverage_rows)
    save_csv(OUT/"synthetic.csv","scenario account asset decision gate hour buys sales reason remaining",rows)


if __name__=="__main__":
    run()
