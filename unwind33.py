"""Supplementary inventory check after the pre-registered 180 second stress window."""
import csv
import math
from fills33 import minutes, costs, lower_priority, OUT, PLAN, save_csv, utc, stamp, ledger, load

MIN = 60000


def remaining(a,now,end):
    while now<end:
        month = utc(now)[:7]
        bars = minutes(a,month)
        i = (now-stamp(month+"-01"))//MIN
        yield bars[i]
        now += MIN


def unwind(qty,limit,bars):
    value = 0.
    for i,bar in enumerate(bars,1):
        if bar[5]<=0:
            continue
        px = bar[5]/bar[4]
        amount = min(qty,limit*(bar[5]-bar[7])/px)
        qty -= amount
        value += amount*px
        if qty<=1e-14:
            return value,0.,i
    return value,qty,None


def main():
    lower_priority()
    original = ledger("USDC")
    with (OUT/"seconds.csv").open() as f:
        data = list(csv.DictReader(f))
    summary,detail = [],[]
    for scenario,(cap,slip) in PLAN["scenarios"].items():
        sell = costs(slip)[1]
        group = [r for r in data if r["scenario"]==scenario]
        totals = []
        for i,(r,trade) in enumerate(zip(group,original,strict=True)):
            a,e = trade["asset"],int(trade["end_ms"])
            if (r["asset"],r["exit"])!=(a,utc(e)):
                raise ValueError("Mixed orders")
            qty,net = float(r["residual"]),float(r["net"])
            if not qty:
                totals.append((net,0.,0.,0,0))
                continue
            start = e+(PLAN["delay_seconds"]+PLAN["sale_seconds"])*1000
            end = min(start+60*MIN,int(original[i+1]["start_ms"]) if i+1<len(original)
                      else stamp(PLAN["period"][1]))
            mark = qty*load((a,e))[-1][3]*sell
            value,left,elapsed = unwind(qty,cap,remaining(a,start,end))
            detail.append([scenario,a,utc(e),qty,mark,value*sell,left,elapsed])
            totals.append((net,mark,value*sell,int(left>0),elapsed or 0))
        cash,marks,extra,incomplete,waits = zip(*totals)
        row = [scenario,math.fsum(cash),math.fsum(marks),math.fsum(cash)+math.fsum(marks),
               math.fsum(extra),math.fsum(cash)+math.fsum(extra),sum(incomplete),max(waits)]
        summary.append(row)
        print(row)
    save_csv(OUT/"inventory.csv","scenario cash_only marked_inventory marked_net extra_received extended_net incomplete max_extra_minutes",summary)
    save_csv(OUT/"unwind.csv","scenario asset exit residual marked_value extended_sale left extra_minutes",detail)


if __name__=="__main__":
    main()
