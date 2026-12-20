"""Cross-check trade prints against official Binance Spot aggregates by ID."""
import csv
from decimal import Decimal
from io import TextIOWrapper
import sys
import time
from zipfile import ZipFile

from archive25 import checked
from quality24_fetch import ASSETS, ROOT, file, fetch
from quality24_check import OUT, HOUR, stamp, lower_priority, save_csv

DAY = "2026-12-01"


def match(c, asset, *, day=DAY, p=None, path=None, quote="USDT"):
    if quote not in ("USDT","USDC") or (quote=="USDC" and (p is None or path is None)):
        raise ValueError("Missing or invalid trade market")
    # Avoid boundary effects because files are split by different clocks.
    start = stamp(day)
    lo, hi = start + 1000, start + HOUR - 1000
    p = p or file(day,0,asset,"trades")
    data = c.execute("""select trade_id,price::decimal(26,10),quantity::decimal(26,10),
        trade_time,is_buyer_maker from read_parquet(?) where symbol=? and
        trade_time>=? and trade_time<? order by trade_id""",
        [str(p),asset+quote,lo,hi]).fetchall()
    trades = {row[0]:row[1:] for row in data}
    groups = count = matched = bad = missing = 0
    path = path or checked(asset,day)
    with ZipFile(path) as arc, arc.open(path.stem+".csv") as stream:
        for _,price,qty,first,last,t,maker,_ in csv.reader(TextIOWrapper(stream,encoding="ascii")):
            t = int(t)//1000
            if t<lo:
                continue
            if t>=hi:
                break
            groups += 1
            q = Decimal(0)
            valid = True
            for i in range(int(first),int(last)+1):
                count += 1
                item = trades.pop(i,None)
                if item is None:
                    missing += 1
                    valid = False
                    continue
                price_i,qty_i,ts,side = item
                q += qty_i
                if price_i!=Decimal(price) or ts!=t or side!=(maker.lower()=="true"):
                    bad += 1
                    valid = False
            if valid and q==Decimal(qty):
                matched += 1
    return [asset,groups,matched,count,len(data),missing,len(trades),len(data)-len({r[0] for r in data}),bad]


if __name__=="__main__":
    lower_priority()
    sys.path.insert(0,str(ROOT/"packages"))
    import duckdb
    OUT.mkdir(exist_ok=True,parents=True)
    results = []
    with duckdb.connect(config={"threads":2,"autoinstall_known_extensions":False}) as c:
        for asset in ASSETS:
            if sys.argv[1:]==["--fetch"] and not file(DAY,0,asset,"trades").exists():
                fetch((DAY,0,asset),"trades")
                time.sleep(1.2)
            result = match(c,asset)
            print(result,flush=True)
            results.append(result)
    save_csv(OUT/"trades.csv","asset groups matched expected actual missing extra duplicates wrong_fields",results)
