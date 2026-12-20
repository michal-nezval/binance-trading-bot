"""Reconcile the second-wave experiment with independently read minute closes and fills."""
import csv
import math
from collections import defaultdict
from datetime import date,timedelta
from itertools import groupby

from book_stress import OUT as BOOK
from midnight_wave import BASE,OUT
from minute_spot import read
from report import save_csv


def load(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def key(r):
    return r["market"],r["period"],r["rule"]


def minute(label):
    return int(label[11:13])*60+int(label[14:])


def verify(ok):
    if not ok:
        raise ValueError("Second wave reconciliation failed")


def risk(rows):
    """Best-case cost of an 8% stop at exactly the threshold, without gaps."""
    for k,events in groupby(sorted(rows,key=key),key):
        events=list(events)
        slip=.002 if k[0]=="thin" else .0005
        loss=10*((1+slip)*1.001-.92*(1-slip)*.999)
        initial=[float(r["first_net"]) for r in events]
        both=[a+float(r["net"]) for a,r in zip(initial,events)]
        yield [*k,len(events),sum(initial),sum(both),sum(v<0 for v in both),loss,sum(x>=loss for x in initial)]


def audit():
    raw=load(OUT/"orders.csv")
    spreads={r["asset"]:float(r["wide_bp"])/20000 for r in load(BOOK/"book.csv")}
    def batch(r):
        return r["pair"][:-4],r["entry"][:7]
    unique=set()
    for (asset,month),rows in groupby(sorted(raw,key=batch),batch):
        candles=read(asset,month).reshape(-1,1440,8)
        for r in rows:
            day=r["entry"][:10]
            unique.add((asset,day))
            verify(all(r[f][:10]==day for f in ("first_entry","first_sale","decision","sale")))
            first,sold,d,buy,sell=(minute(r[f]) for f in ("first_entry","first_sale","decision","entry","sale"))
            verify(first==16 and first<sold<=d-16 and d<=1350 and d%15==0 and d+1==buy<sell)
            b=candles[int(day[-2:])-1]
            spread=spreads[asset] if r["market"]=="thin" else 0
            price=float(r["reference"])
            for i,px in ((first,price),(buy,float(r["price"]))):
                verify(math.isclose(px,b[i,5]/b[i,4]*(1+spread),rel_tol=1e-10))
            closes=b[((sold+16+14)//15)*15-1:d:15,3]
            verify(len(closes)>0 and closes[-1]==float(r["last_close"]))
            if r["rule"]=="clock":
                verify(len(closes)==1)
            elif r["rule"]=="retest":
                verify(all(closes[:-1]>price) and closes[-1]<=price)
            else:
                verify(r["rule"]=="reclaim" and closes[-1]>price and any(closes[:-1]<=price))
                hit=next(i for i,c in enumerate(closes) if c<=price)
                verify(all(closes[hit:-1]<=price))

    orders={(*key(r),r["entry"]):r for r in raw}
    verify(len(orders)==len(raw))
    ledgers=defaultdict(list)
    for r in load(OUT/"ledger.csv"):
        ledgers[key(r)].append(r)
    reference=defaultdict(list)
    for r in load(BASE/"trades.csv"):
        if r["rule"]=="account20":
            reference[r["market"],r["period"]].append(r)
    saved=[]
    for s in load(OUT/"summary.csv"):
        k=key(s)
        cash=10000.
        original=[]
        pnl=[]
        weekly=defaultdict(float)
        for day,items in groupby(ledgers.pop(k),lambda r:r["day"]):
            items=list(items)
            week=date.fromisoformat(day)
            week-=timedelta(days=week.weekday())
            for i,r in enumerate(items):
                value=float(r["pnl"])
                verify(float(r["unsold"])==0)
                if r["extra"]=="1" and i:
                    verify(i==1 and items[0]["extra"]=="1" and items[0]["reason"]=="target")
                    second=orders.pop((*k,r["entry"]))
                    verify(float(items[0]["pnl"])==float(second["first_net"])>0)
                    verify(items[0]["sale"]==second["first_sale"] and items[0]["entry"]==second["first_entry"])
                    verify(items[0]["pair"]==second["pair"]==r["pair"] and second["sale"]==r["sale"])
                    verify(0<float(second["paid"])==float(r["paid"])<=.0125*cash+1e-7)
                    verify(value==float(second["net"]))
                    pnl.append(value)
                else:
                    original.append(r)
                cash+=value
                weekly[week.isoformat()]+=value
        ref=reference[k[:2]]
        for row,old in zip(original,ref,strict=True):
            verify(all(row[f]==old[f] for f in ("entry","pair","extra")))
            if k[-1]=="original":
                verify(row["sale"]==old["sale"] and abs(float(row["pnl"])-float(old["pnl"]))<1e-7)
        weeks=[r for r in load(OUT/"weeks.csv") if key(r)==k]
        verify(len(weeks)==int(s["weeks"]) and sum(weekly[r["monday"]]>0 for r in weeks)==int(s["wins"]))
        verify(all(abs(weekly[r["monday"]]-float(r["pnl"]))<1e-7 for r in weeks))
        verify(abs(cash-float(s["final_usdt"]))<1e-7 and abs(sum(pnl)-float(s["direct"]))<1e-7)
        verify(len(pnl)==int(s["second_trades"]) and sum(x>0 for x in pnl)==int(s["second_wins"]))
        gain=[x for x in pnl if x>0]
        loss=[x for x in pnl if x<0]
        saved.append([*k,len(original),len(pnl),len(gain),len(loss),sum(gain),sum(loss),
                      sum(gain)/len(gain) if gain else "",sum(loss)/len(loss) if loss else "",cash])
    verify(not orders and not ledgers)
    save_csv(OUT/"risk.csv","market period rule count first_net combined_net negative_pairs "
             "minimum_order_stop_loss can_cover_minimum",risk(raw))
    save_csv(OUT/"audit.csv","market period rule initial_orders second_trades wins losses gains losses_usdt "
             "mean_gain mean_loss final_usdt",saved)
    print(len(raw),"reentries verified on",len(unique),"unique pair-days")


if __name__=="__main__":
    audit()
