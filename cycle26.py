"""Calendar research only. Never infer the next halving from a future block."""
import csv
from hashlib import sha256
import math
from pathlib import Path

from models26 import (START, FIRST, END, CHECK, OUT, examples, training, target,
                      inputs, lower_priority, tree, ridge)
import numpy as np

from market import stamp, utc
from regime26 import DAY, HALVINGS
from report import save_csv
from review26 import replay
from spot_archive import months

SOURCE = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv"
FILE = Path("data/cycle26-btc.csv")
EXPECTED = "06495ff8e643432e6948b7b4686ce44fc106217287dabdc1b38351d9ddec46c3"
EVENTS = (stamp("2012-11-28"),stamp("2016-07-09"),*HALVINGS)
DEST = OUT/"cycle"


def age(day):
    """Only blocks known before the opening of this UTC day count."""
    known = [event for event in EVENTS if event<day]
    return (day-max(known))//DAY if known else None


def prices():
    if sha256(FILE.read_bytes()).hexdigest()!=EXPECTED:
        raise ValueError("Unexpected Coin Metrics snapshot")
    values = {}
    with FILE.open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if not r["PriceUSD"]:
                continue
            d, price = stamp(r["time"]),float(r["PriceUSD"])
            if not 0<price<math.inf or (values and d!=next(reversed(values))+DAY):
                raise ValueError("Gap, duplicate or invalid BTC reference")
            values[d] = price
    return values


def daily():
    p = prices()
    # Keep BTC/USD separate from the Binance BTC/USDT experiment.
    saves = [[utc(t)[:10],p[t],age(t)] for t in p]
    save_csv(DEST/"btc.csv","day_utc usd days_since_previous_halving_at_open",saves)
    stats = []
    for event in EVENTS:
        stats.append([utc(event)[:10],p[event],*[100*(p[event+n*DAY]/p[event]-1)
                     if event+n*DAY in p else None for n in (30,180,365)]])
    save_csv(DEST/"events.csv","day_utc usd return_30d_pct return_180d_pct return_365d_pct",stats)
    print(len(p),saves[0][0],saves[-1][0],flush=True)
    dates, rows = [],[]
    for d in p:
        days = age(d)
        if days is None:
            continue
        recent = np.array([p[d-i*DAY] for i in range(1,32)])
        # Percentage changes ending yesterday only. Predict today's daily return.
        rows.append([1e4*(p[d]/recent[0]-1),recent[0]/recent[7]-1,recent[0]/recent[30]-1,
                     np.std(np.diff(np.log(recent))),days/365.25])
        dates.append(d)
    dates, rows = np.array(dates),np.array(rows)
    result = []
    for i, event in enumerate(EVENTS[1:],1):
        end = EVENTS[i+1] if i+1<len(EVENTS) else dates[-1]
        train = rows[dates<=event]
        test = rows[(dates>event)&(dates<=end)]
        for label,n in (("base",4),("age",5)):
            pred = ridge(train[:,1:n],train[:,0],test[:,1:n])
            result.append([utc(event)[:10],label,len(train),len(test),
                           np.sqrt(np.mean((pred-test[:,0])**2)),np.mean(abs(pred-test[:,0]))])
    save_csv(DEST/"daily.csv","start_after model train_days test_days rmse_bps mae_bps",result)


def minute():
    states, excluded = inputs()
    history = []
    records = []
    for month in months(START,END):
        rows = examples(month,states,excluded)
        days = rows[:,0].astype(np.int64)//DAY*DAY
        rows = np.column_stack((rows,[age(d)/365.25 for d in days]))
        if month>=FIRST:
            train = training(np.vstack(history),stamp(month+"-01"),365)
            y = target(train)
            scores = [tree("catboost",np.ascontiguousarray(train[:,6:end]),y,
                           np.ascontiguousarray(rows[:,6:end])) for end in (-1,None)]
            records.append(np.column_stack((rows[:,:6],np.full(len(rows),y.mean()),*scores)))
            if month.endswith("-12"):
                print(month,flush=True)
        history = (history+[rows])[-13:]
    records = np.vstack(records)
    np.savez_compressed(DEST/"predictions.npz",rows=records)
    summary = []
    for period,mask in (("dev",records[:,0]<stamp(CHECK+"-01")),("check",records[:,0]>=stamp(CHECK+"-01"))):
        r = records[mask]
        filled = r[:,3]>0
        actual = target(r[filled])
        for j,k in enumerate(("mean","base","age"),6):
            pred = r[filled,j]
            ledger,dd = replay(r[:,:6],r[:,j])
            summary.append([period,k,len(actual),np.sqrt(np.mean((pred-actual)**2)),
                            np.mean(abs(pred-actual)),int(sum(pred>0)),len(ledger),
                            sum(t[-2]>0 for t in ledger),math.fsum(t[-2] for t in ledger),dd])
    save_csv(DEST/"minutes.csv","period model n rmse_bps mae_bps positive trades wins net_usdt closed_dd_pct",summary)


if __name__=="__main__":
    lower_priority()
    DEST.mkdir(parents=True,exist_ok=True)
    daily()
    minute()
