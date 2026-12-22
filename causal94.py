"""Causal recovery inside interrupted USDC L2 hours. Never used as a live signal by itself."""
from contextlib import closing
from decimal import Decimal
import hashlib
import json
import sqlite3

import recovery32 as r


def inventory():
    """Split by L2 integrity alone. A later trade discrepancy never vetoes the book."""
    clean=r.inventory()
    interrupted={}
    extra=set()
    with closing(sqlite3.connect((r.USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("""select day,asset,h,detail,last_id,digest from items i
            where kind='orderbook' and not exists(select 1 from failures f where
            (i.day,i.asset,i.h,i.kind)=(f.day,f.asset,f.h,f.kind))""")
        for day,a,h,detail,last,digest in rows:
            key=day,a,h
            if key in clean:
                continue
            info=json.loads(detail)
            if r.usable(info) and last is not None:
                clean[key]=None,info["first_update"],last,digest
                extra.add(key)
            else:
                interrupted[key]=digest
    return clean,interrupted,extra


def inspect(c,path,start,asset):
    """First clock reversal invalidates the remainder, including rows stamped earlier."""
    ns=start*1_000_000
    step=r.STEP*1_000_000
    c.execute("""create or replace temp table src94 as select file_row_number pos,
        received_time rx,event_time t,event_type kind,first_update_id u,
        final_update_id v,last_update_id snap,symbol,side,price,quantity
        from read_parquet(?,file_row_number=true)""",[str(path)])
    fault=c.execute("""select pos,prev,rx from (
          select pos,rx,lag(rx) over(order by pos) prev from src94)
          where rx is null or rx<prev or rx<? or rx>=? order by pos limit 1""",
          [ns,ns+12*step]).fetchone()
    if fault:
        # A backwards stamp must not rewrite earlier decisions. Use the high water
        # mark in file order as the earliest observable time of the fault.
        stop=min(12,max(0,(max(fault[1] or ns,fault[2] or ns)-ns)//step))
    else:
        stop=12
    c.execute("""create or replace temp table events94 as
        with messages as (
          select min(pos) p, (rx-?)//? slot, rx,t,kind,u,v,snap,
          count(*) filter(where side='bid') bids,count(*) filter(where side='ask') asks,
          bool_or(symbol is distinct from ? or side is null or side not in ('ask','bid')
            or not coalesce(price::double>0 and quantity::double>=0 and
                            isfinite(price::double) and isfinite(quantity::double),false)) bad
          from src94 where pos<? and rx<? group by all),
        seq as (select *,lag(coalesce(snap,v)) over(order by p) prev from messages)
        select *,bad or kind is null or kind not in ('snapshot','update') or
              (kind='snapshot' and (bids<100 or asks<100 or snap is null)) or
              (kind='update' and (t is null or t<? or t>=? or u is null or v is null
                  or v<u or coalesce(u>prev+1 or v<prev+1,false))) broken
        from seq""",[ns,step,asset+"USDC",fault[0] if fault else 2**62,ns+stop*step,
                     start-60000,start+r.HOUR+60000])
    summary=c.execute("""select slot,bool_or(broken),max(p) filter(where kind='snapshot'),
                arg_max(snap,p) filter(where kind='snapshot'),
                arg_min(u,p) filter(where kind='update') from events94 group by slot""").fetchall()
    slots={i:(bad,position,snap,u) for i,bad,position,snap,u in summary}
    # Only the last snapshot in a clean interval and messages following it are relevant.
    rows=c.execute("""with bounds as (
         select slot,max(p) filter(where kind='snapshot') reset_pos from events94
         group by slot having not bool_or(broken))
         select b.slot,s.kind,s.side,s.price,arg_max(s.quantity,s.pos),
             bool_or(s.quantity::double>0),min(s.u),max(s.v),max(s.rx),arg_max(s.t,s.pos)
         from src94 s join bounds b on (s.rx-?)//?=b.slot
         where s.pos<? and (b.reset_pos is null or s.pos>=b.reset_pos)
         group by 1,2,3,4""",[ns,step,fault[0] if fault else 2**62]).fetchall()
    parts={i:{"snapshot":[],"update":[]} for i in range(12)}
    for i,kind,side,p,q,*values in rows:
        parts[i][kind].append((side,Decimal(p),Decimal(q),*values))
    return stop,slots,parts


def isolated(start,parsed,prior):
    """Apply one slot at a time. Bad slots lose support. Resume from a fresh book."""
    stop,slots,parts=parsed
    book=None
    first=True
    for i in range(12):
        cut=start+(i+1)*r.STEP
        bad,pos,snap,u=slots.get(i,(False,None,None,None))
        if i>=stop or bad:
            book=r.Book()
            first=False
            yield cut,"excluded","gap",None,None,None
            continue
        block=parts[i]
        if pos is not None:
            book=r.Book()
            book.start(block["snapshot"],snap)
            first=False
        if not block["update"]:
            yield cut,(book.source if book else "updates"),"empty",None,None,None
            continue
        if first:
            book=prior(u)
            first=False
        yield cut,book.source,*book.cut(block["update"],cut)


def archive(key,digest):
    day,asset,h=key
    path=r.target(day,h,asset,"orderbook",quote="USDC")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError(f"Changed archive {path.name}")
    return path


def history(clean,key,first):
    """Walk backwards only until midnight, a reset or the last consistent snapshot."""
    d,a,h=key
    chain=[]
    for j in range(h-1,-1,-1):
        prev=d,a,j
        meta=clean.get(prev)
        if meta is None or meta[2]+1!=first:
            break
        chain.append(prev)
        if meta[0] is not None:
            break
        first=meta[1]
    return chain[::-1]


def reference(c,clean,key,first):
    book=r.Book()
    for prev in history(clean,key,first):
        day,asset,h=prev
        initial,_,last,sha=clean[prev]
        start=r.stamp(day)+h*r.HOUR
        parts=r.chunks(c,archive(prev,sha),start)
        if initial is not None:
            book.start(parts[-1],initial)
        for i in range(12):
            book.cut(parts[i],start+(i+1)*r.STEP)
        if book.last!=last:
            raise ValueError("Broken prior chain")
    return book


def restore(c,clean,key,first):
    """Only earlier, unbroken hours. One final amount per level plus historical bounds."""
    chain=history(clean,key,first)
    book=r.Book()
    if not chain:
        return book
    files=[str(archive(k,clean[k][3])) for k in chain]
    rows=c.execute("""select event_type,side,price,
        arg_max(quantity,(received_time,file_row_number)),
        bool_or(quantity::double>0),min(first_update_id),max(final_update_id),
        max(received_time),arg_max(event_time,(received_time,file_row_number))
        from read_parquet(?,file_row_number=true) group by 1,2,3""",[files]).fetchall()
    groups={"snapshot":[],"update":[]}
    for kind,side,p,q,*info in rows:
        groups[kind].append((side,Decimal(p),Decimal(q),*info))
    book.start(groups["snapshot"],clean[chain[0]][0])
    book.cut(groups["update"],r.stamp(key[0])+key[2]*r.HOUR)
    if book.last!=first-1:
        raise ValueError("Broken prior chain")
    return book


def recover(c,clean,key,sha):
    day,asset,h=key
    start=r.stamp(day)+h*r.HOUR
    parsed=inspect(c,archive(key,sha),start,asset)
    return list(isolated(start,parsed,lambda first:restore(c,clean,key,first)))
