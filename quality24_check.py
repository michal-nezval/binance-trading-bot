"""Audit samples without writing to any training sets or live databases."""
from hashlib import sha256
import sys
import csv
import gzip

from market import stamp
from quality24_fetch import JOBS, ROOT, file
from regime25_archive import lower_priority
from report import save_csv
from ws_replay import stream
from dynamic_archive import path

OUT = ROOT.parent.parent/"reports/learning24/sources"
HOUR = 3600000


def audit(c,job,p=None,*,quote="USDT"):
    if quote not in ("USDT","USDC") or (quote=="USDC" and p is None):
        raise ValueError("Missing or invalid book market")
    p = p or file(*job)
    day,h,a = job
    start = stamp(day)+h*HOUR
    c.execute("""create or replace temp table msgs as
        select min(file_row_number) as pos, received_time as rx,event_time as t,
          event_type as kind, first_update_id as first_id,final_update_id as last_id,
          last_update_id as snapshot_id,
          count(*) as n, count(*) filter(where side='bid') as bids,
          count(*) filter(where side='ask') as asks,
          count(*) filter(where symbol is distinct from ? or side is null or side not in ('ask','bid')
            or not coalesce(price::double>0 and quantity::double>=0 and isfinite(price::double)
                and isfinite(quantity::double),false)) as bad
        from read_parquet(?,file_row_number=true) group by all""",[a+quote,str(p)])
    row = c.execute("""with seq as (
        select *,lag(coalesce(snapshot_id,last_id)) over(order by pos) as prev_id,
        lag(rx) over(order by pos) as prev_rx from msgs)
        select sum(n),sum(bad),count(*) filter(where kind='snapshot'),
          count(*) filter(where kind='update'),
          count(*) filter(where kind='update' and (first_id is null
            or last_id is null or first_id>prev_id+1 or last_id<prev_id+1 or last_id<first_id)),
          count(*) filter(where rx<prev_rx),
          count(*) filter(where kind='snapshot' and (bids<100 or asks<100 or snapshot_id is null)),
          count(*) filter(where kind is null or kind not in ('snapshot','update') or rx is null or
            (kind='update' and t is null)),
          first(snapshot_id order by pos), last(coalesce(snapshot_id,last_id) order by pos),
          count(distinct t//1000) filter(where kind='update' and t>=? and t<?),
          round(quantile_cont(rx/1e6-t,.5) filter(where kind='update'),2),
          round(quantile_cont(rx/1e6-t,.99) filter(where kind='update'),2),
          round(max((rx-prev_rx)/1e9),3)
        from seq""",[start,start+HOUR]).fetchone()
    return [*job,p.stat().st_size,sha256(p.read_bytes()).hexdigest(),*row]


def compare(c,job):
    day,h,a = job
    pair = a+"USDT"
    cutoff = stamp(day)+HOUR
    if h!=0:
        raise ValueError("Compare first hour only")
    def csv_rows():
        result = c.execute("""select 'binance',symbol,event_time*1000,received_time//1000,
                 if(event_type='snapshot','true','false'),side,price,quantity
                 from read_parquet(?,file_row_number=true) order by file_row_number""",[str(file(*job))])
        while rows := result.fetchmany(8192):
            yield from rows
        yield ["",pair,0,cutoff*1000,"false","","",""]
    def collect(seq):
        return {r["t"]:r for r in stream(seq,pair,cutoff)
                if r["type"]=="book" and cutoff-HOUR<=r["t"]<cutoff}
    test = collect(csv_rows())
    with gzip.open(path(day,pair,1439),"rt",encoding="ascii",newline="") as src:
        reader = csv.reader(src)
        next(reader)
        ref = collect(reader)
    common = set(test)&set(ref)
    def matches(keys):
        return sum(all(test[t][key]==ref[t][key] for key in keys) for t in common)
    return [*job,len(test),len(ref),len(common),matches(["bid","ask"]),
            matches(["bids","asks"]),matches(["buyers","sellers"])]


def main():
    lower_priority()
    sys.path.insert(0,str(ROOT/"packages"))
    import duckdb
    OUT.mkdir(exist_ok=True,parents=True)
    with duckdb.connect(config={"threads":2,"memory_limit":"768MB","autoinstall_known_extensions":False}) as c:
        results, checks, missing = [], [], []
        for job in JOBS:
            if not file(*job).is_file():
                missing.append(job)
                continue
            row = audit(c,job)
            results.append(row)
            print(row[:4],row[5:],flush=True)
            if job[:2]==("2026-11-01",0) and job[2] in ("ADA","LINK","DOGE") and row[13] is not None and not any(row[i] for i in [6,9,10,11,12]):
                checks.append(compare(c,job))
                print("Tardis",checks[-1],flush=True)
        save_csv(OUT/"quality.csv","day hour asset bytes sha256 levels bad snapshots updates breaks reversed shallow malformed first_id final_id seconds median_ms p99_ms max_idle_s",results)
        save_csv(OUT/"crosscheck.csv","day hour asset hft tardis matched prices top5 liquidity",checks)
        save_csv(OUT/"missing.csv","day hour asset",missing)


if __name__=="__main__":
    main()
