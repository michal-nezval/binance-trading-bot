"""Causal top-five coverage for USDC. No training or changes to the archive."""
from collections import Counter
from contextlib import closing
from decimal import Decimal
import hashlib
import json
import sqlite3

from anchor32 import STEP, HOUR, OUT as ANCHORS, reference, stamp, top5, usable
from history24 import connection, lower_priority
from history24_source import USDC_ROOT, USDC_OUT, target
from report import save_csv, atomic

OUT = USDC_OUT/"recovery32"


def inventory():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("""select day,asset,h,ok,detail,first_id,last_id,digest from items i
            where kind='orderbook' and not exists(select 1 from failures f where
            (i.day,i.asset,i.h,i.kind)=(f.day,f.asset,f.h,f.kind))""")
        result={}
        for day,a,h,ok,raw,first,last,sha in rows:
            info=json.loads(raw)
            if not ok and (not usable(info) or info.get("excluded_due_to_trade_gap")):
                continue
            if last is None or info["first_update"] is None:
                continue
            result[day,a,h]=(first if ok else None,info["first_update"],last,sha)
        return result


class Book:
    def __init__(self):
        self.levels={"ask":{}, "bid":{}}
        self.max_ask=Decimal(0)
        self.min_bid=Decimal("Infinity")
        self.last=None
        self.source="updates"

    def start(self,snapshot,initial):
        self.__init__()
        if initial is None:
            if snapshot:
                raise ValueError("Unexpected snapshot")
            return
        for side,p,q,*_ in snapshot:
            if q<=0 or p in self.levels[side]:
                raise ValueError("Invalid snapshot level")
            self.levels[side][p]=q
        if min(map(len,self.levels.values()))<100:
            raise ValueError("Short snapshot")
        self.last=initial
        self.max_ask=max(self.levels["ask"])
        self.min_bid=min(self.levels["bid"])
        self.source="snapshot"

    def cut(self,rows,cutoff):
        if not rows:
            return "empty",None,None,None
        end=max(rows,key=lambda r:r[5])
        first=min(r[4] for r in rows)
        if self.last is not None and not first<=self.last+1<=end[5]:
            raise ValueError("Broken sequence inside an indexed clean hour")
        self.last,rx,event=end[5:]
        for side,p,q,positive,*_ in rows:
            # A previously resting, unchanged order cannot cross an observed
            # opposing level. A deletion alone never establishes this bound.
            if positive:
                if side=="bid":
                    self.max_ask=max(self.max_ask,p)
                else:
                    self.min_bid=min(self.min_bid,p)
            if q>0:
                self.levels[side][p]=q
            else:
                self.levels[side].pop(p,None)
        if not (0<cutoff*1_000_000-rx<=3_000_000_000 and 0<=cutoff-event<=3000):
            return "stale",None,None,None
        result=top5(self.levels,(self.max_ask,self.min_bid))
        return ("ok" if result else "shallow"),result,event,rx


def chunks(c,path,start):
    rows=c.execute("""select case when event_type='snapshot' then -1 else
           (received_time-?)//300000000000 end slot,side,price,
           arg_max(quantity,file_row_number),bool_or(quantity::double>0),
           min(first_update_id),max(final_update_id),max(received_time),
           arg_max(event_time,file_row_number)
        from read_parquet(?,file_row_number=true) group by 1,2,3""",
        [start*1_000_000,str(path)]).fetchall()
    parts={i:[] for i in range(-1,12)}
    for i,side,p,q,*other in rows:
        parts[i].append((side,Decimal(p),Decimal(q),*other))
    return parts


def replay(c,index,day,asset,hours=24,blind=False):
    """Reset every UTC day. Preserve missing cuts and never join across a break."""
    book=Book()
    for h in range(hours):
        start=stamp(day)+h*HOUR
        meta=index.get((day,asset,h))
        if meta is None:
            book=Book()
            for i in range(1,13):
                yield start+i*STEP,"excluded","gap",None,None,None
            continue
        initial,first,last,sha=meta
        path=target(day,h,asset,"orderbook",quote="USDC")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError(f"Changed archive {path.name}")
        parts=chunks(c,path,start)
        if not blind and initial is not None:
            book.start(parts[-1],initial)
        elif book.last is None or book.last+1!=first:
            book=Book()
        for i in range(12):
            cut=start+(i+1)*STEP
            yield cut,book.source,*book.cut(parts[i],cut)
        if book.last!=last:
            raise ValueError(f"Unmatched final ID {path.name}")


def validate():
    import csv
    from anchor32_fetch import FIELDS, MONTHS, SYMBOLS
    index=inventory()
    with (ANCHORS/"replay.csv").open(encoding="utf-8",newline="") as src:
        known={(r["symbol"],int(r["cutoff_ms"])):tuple(Decimal(r[f]) for f in FIELDS[4:])
               for r in csv.DictReader(src) if r["state"]=="ok"}
    checks=[]
    counts=Counter()
    with connection() as c:
        c.execute("set threads=1")
        for d in MONTHS:
            for s in SYMBOLS:
                cuts=list(replay(c,index,d,s[:-4],hours=2,blind=True))
                ref,aligned=reference(d,s,{r[4] for r in cuts if r[4] is not None})
                for cut,source,state,lv,ms,rx in cuts:
                    event=receipt=seeded="unavailable"
                    if lv:
                        if aligned.get(ms):
                            event="match" if aligned[ms][0]==lv else "mismatch"
                        if cut in ref:
                            receipt="match" if ref[cut]==lv else "mismatch"
                        if (s,cut) in known:
                            seeded="match" if known[s,cut]==lv else "mismatch"
                    counts["state",state]+=1
                    for kind,value in (("event",event),("receipt",receipt),("seeded",seeded)):
                        counts[kind,value]+=1
                    checks.append((d,s,(cut-stamp(d))//60000,state,event,receipt,seeded))
            print(d,len(checks),flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"blind.csv","day symbol minute status by_event by_receipt by_seed",checks)
    report={k:{v:n for (label,v),n in counts.items() if label==k} for k in ("state","event","receipt","seeded")}
    atomic(OUT/"blind.json",json.dumps(report,indent=2))
    print(report)
    if counts["event","mismatch"] or counts["seeded","mismatch"]:
        raise ValueError("Conflicting reconstruction")


if __name__=="__main__":
    lower_priority()
    validate()
