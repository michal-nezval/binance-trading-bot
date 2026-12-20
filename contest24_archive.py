"""Rebuild account 24's opportunity stream from local order book archives."""
from concurrent.futures import ProcessPoolExecutor
from archive25 import REGIME_CHECK,EXTRA,DATE
from market import stamp
from learner24 import MIN
from regime25_archive import december
from paper24_replay import OUT,FRESH,DAYS,replay
from regime25_archive import lower_priority
from report import save_csv

DEST=OUT/"contest"
SESSIONS=REGIME_CHECK+EXTRA+FRESH+DAYS+(DATE,)


def december_rows(asset):
    start=stamp(DATE)
    lines=december(asset).splitlines()
    if len(lines)!=96:
        raise ValueError("Missing volume candle")
    for i,line in enumerate(lines):
        row=line.split(",")
        t=start+i*15*MIN
        vol,buy,trades=float(row[7]),float(row[10]),int(row[8])
        if (int(row[0])!=t*1000 or int(row[6])!=(t+15*MIN)*1000-1 or
                not 0<=buy<=vol<float("inf") or trades<0):
            raise ValueError("Invalid daily candle")
        if vol>0 and i<95:
            for minute in range(16,31):
                yield asset,t+minute*MIN,vol,buy/vol,trades


def extract(day):
    row,_=replay(day,export=DEST/(day+".csv"),volumes=december_rows if day==DATE else None)
    return row


if __name__=="__main__":
    lower_priority()
    DEST.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2,initializer=lower_priority) as pool:
        rows=[]
        for row in pool.map(extract,SESSIONS):
            print(row,flush=True)
            rows.append(row)
    save_csv(DEST/"calendar.csv","day updates gaps observations trained skips interrupted trades wins net_usdt",rows)
