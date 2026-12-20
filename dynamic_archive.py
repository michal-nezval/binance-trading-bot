"""Download public first-of-month Binance Spot L2 samples, never account data."""
import csv
import gzip
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from datetime import date
from market import stamp

ROOT=Path("data/dynamic-l2")
REPORT=Path("reports/daily/weekly/session")
PAIRS=("SOLUSDT","XRPUSDT","DOGEUSDT","ETHUSDT","BTCUSDT","BNBUSDT","ADAUSDT","LINKUSDT")
MINUTE=60_000


def slots():
    with (REPORT/"trades.csv").open(encoding="utf-8") as file:
        return sorted({(r["day"],r["pair"]) for r in csv.DictReader(file)
                       if r["day"].endswith("-01") and r["slot"]=="0" and r["hold"]=="close"
                       and r["extra"]=="1" and r["period"]=="full" and float(r["paid"])>0})


def horizons():
    # Only for acquisition. Replays always start before entry and reject incomplete sales.
    with (REPORT/"trades.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if (r["market"],r["period"],r["hold"],r["slot"],r["extra"])==("normal","full","close","0","1") and r["day"].endswith("-01"):
                hour,minute=map(int,r["sale"].split()[1].split(":"))
                span=1439 if r["day"] in ("2025-04-01","2026-04-01") else min(1439,max(100,60*hour+minute+60))
                yield (r["day"],r["pair"]),span


def resets():
    """Matched supplemental opportunities if starting each month with no prior purchases."""
    from daily_frequency import extra_orders
    from daily_shock import quarantined
    from market import utc
    from rotation_data import panel
    from spot_archive import DAY
    with (REPORT/"trades.csv").open(encoding="utf-8") as file:
        primary={r["day"]:r["entry"][11:] for r in csv.DictReader(file)
                 if (r["market"],r["period"],r["slot"],r["hold"],r["extra"])==("normal","full","0","close","0")}
    blocked=quarantined()
    for order in extra_orders(panel(),"laggard",slot=0):
        day=utc(order.time)[:10]
        if day.endswith("-01") and order.time//DAY*DAY not in blocked and primary.get(day,"23:59")>"00:31":
            yield day,order.pair,primary.get(day)


def path(day,pair,minutes):
    if pair not in PAIRS or date.fromisoformat(day).day!=1 or not 16<=minutes<=1440:
        raise ValueError("Invalid L2 sample")
    return ROOT/f"{day}-{pair}-{minutes}.csv.gz"


def download(key,minutes=16):
    day,pair=key
    target=path(day,pair,minutes)
    if target.exists():
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    url="https://datasets.tardis.dev/v1/binance/incremental_book_L2/"+day.replace("-","/")+"/"+pair+".csv.gz"
    tmp=target.with_suffix(".part")
    cutoff=(stamp(day)+minutes*MINUTE)*1000
    try:
        with urlopen(url,timeout=60) as source,gzip.GzipFile(fileobj=source) as raw,gzip.open(tmp,"wb",compresslevel=2) as out:
            header=raw.readline()
            if header.strip()!=b"exchange,symbol,timestamp,local_timestamp,is_snapshot,side,price,amount":
                raise ValueError(header[:180])
            out.write(header)
            for line in raw:
                out.write(line)
                if int(line.split(b",",4)[3])>=cutoff:
                    break
            else:
                raise ValueError("Archive ended before sample cutoff")
        tmp.replace(target)
        print(target,target.stat().st_size,flush=True)
    except (OSError,ValueError,EOFError) as err:
        print("Unavailable",key,err,flush=True)
    finally:
        tmp.unlink(missing_ok=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--monthly",action="store_true")
    parser.add_argument("--exits",action="store_true")
    args=parser.parse_args()
    with ThreadPoolExecutor(3) as pool:
        if args.exits:
            jobs=[*horizons(),(("2023-01-01","XRPUSDT"),1439)]
            list(pool.map(lambda job:download(*job),jobs))
        else:
            list(pool.map(download,[v[:2] for v in resets()] if args.monthly else slots()))
