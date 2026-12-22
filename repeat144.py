"""One position at a time, consuming all clocks while inventory is held."""
import numpy as np
from markets144 import e,m

RULES=("fast_first","fast_fresh","fast_all","both_first","both_once","both_fresh","both_all")
ARMS=tuple(rule+"_"+policy for rule in RULES for policy in ("learned","ten"))
PRIMARY="fast_fresh_learned"


def candidates(rows,rule):
    m.check(rule in RULES,"Wrong entry rule")
    mode=rule.split("_")[1]
    result=[]
    for t,family,k,fresh,first in rows:
        if rule.startswith("fast_") and family!="fast":
            continue
        if mode=="fresh" and not fresh or mode=="once" and not first:
            continue
        if result and result[-1][0]==t:
            continue
        result.append((t,family,k))
        if mode=="first":
            break
    return result


def replay(days,events,fetch,arm,sc,omit=()):
    rule,policy=arm.rsplit("_",1)
    acc=e.q.Account(arm,sc,excluded=omit,diagnostics=False)
    for d in days:
        acc.daily[d]=0.
        if acc.halt or d in omit:
            continue
        start=acc.cash
        locked=-1
        for t,family,k in candidates(events.get(d,()),rule):
            if t<=locked:
                continue
            cap=min(500,acc.cash*.05)
            tx=fetch(d,t,family,k,cap,sc,policy)
            acc.orders.append((d,t,k,family,0.,0.,cap,tx is not None,0. if tx is None else tx.net))
            if not tx:
                locked=t+e.RULES[sc].sale
                continue
            m.check(tx.first==t+e.RULES[sc].sale and t<tx.first<=tx.last<1440 and
                    0<tx.paid<=cap<=acc.cash,"Invalid trade")
            locked=tx.last
            path=acc.cash+tx.marks
            peak=np.maximum.accumulate(np.r_[acc.peak,path])[1:]
            acc.peak=float(peak[-1])
            acc.drawdown=max(acc.drawdown,float((1-path/peak).max()))
            acc.cash+=tx.net
            acc.ledger.append((d,t,k,cap,tx))
            if tx.left or acc.drawdown>=e.q.HALT:
                acc.halt=("inventory" if tx.left else "drawdown")+" "+d
                break
        acc.daily[d]=acc.cash-start
    return acc


def verify(acc,days,events):
    # Rebuild crossings directly from the raw positive clocks, independently
    # of the annotated fresh / first flags and of the candidate list.
    cash=peak=e.q.INITIAL
    drawdown=0.
    halt=""
    orders=iter(acc.orders)
    ledger=iter(acc.ledger)
    rule,policy=acc.arm.rsplit("_",1)
    repeat=repeat_days=repeat_pnl=0
    for d in days:
        initial=cash
        free=0
        prior={}
        n=attempts=0
        for t,origin,asset,_,_ in events.get(d,()):
            if halt or d in acc.excluded:
                break
            before=prior.get(origin)
            prior[origin]=t
            if (t<free or (rule.startswith("fast") and origin=="slow") or
                    (rule.endswith("first") and attempts) or (rule.endswith("once") and before is not None)
                    or (rule.endswith("fresh") and before==t-5)):
                continue
            order=next(orders)
            m.check(order[:4]==(d,t,asset,origin),"Different clock or repeated fill")
            attempts+=1
            e.match(order[6],min(cash/20,500.))
            free=t+e.RULES[acc.scenario].sale+1
            if not order[7]:
                e.match(order[-1],0.)
                continue
            day,at,k,cap,tx=next(ledger)
            m.check((day,at,k)==order[:3] and cap==order[6] and tx.buy_first>=free*e.MIN-e.MIN
                    and tx.buy_last<free*e.MIN,"Bad order timing")
            free=1440 if tx.left else tx.sell_last//e.MIN+1
            m.check(free==tx.last+1,"Bad last sale")
            net=tx.gross-tx.fees-tx.slip
            e.match(order[-1],net)
            e.match(tx.marks[-1],net)
            if n:
                repeat+=1
                repeat_days+=int(n==1)
                repeat_pnl+=net
            n+=1
            for mark in tx.marks:
                equity=cash+float(mark)
                peak=max(peak,equity)
                drawdown=max(drawdown,(peak-equity)/peak)
            cash+=net
            if tx.left or drawdown>=e.q.HALT:
                halt=("inventory" if tx.left else "drawdown")+" "+d
        e.match(acc.daily[d],cash-initial)
    m.check(halt==acc.halt and next(ledger,None) is None and next(orders,None) is None,"Unmatched trade")
    for v,w in ((acc.cash,cash),(acc.drawdown,drawdown),(acc.peak,peak)):
        e.match(v,w)
    return dict(repeats=repeat,repeat_days=repeat_days,repeat_pnl=repeat_pnl)
