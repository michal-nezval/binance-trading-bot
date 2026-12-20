"""Time-separated comparisons of already recorded forward probes. No account mutations."""
from collections import defaultdict
from statistics import fmean

from daily_policy import SYMBOLS
from depth_study import HORIZONS,LAG,MINUTE,TOLERANCE
from market import STEP,utc
from report import save_csv
from spot_archive import ASSETS,DAY

TRADABLE=tuple(a for a in ASSETS if a in ("BTC",*SYMBOLS))
HEADER=("slot_utc horizon group chosen status separate net peers_net difference "
        "hour four_hours relative_hour volume_ratio prior_pressure pressure observed entry finished")


def signals(db,since,until):
    # The book at t witnesses the decision. Close times are exclusive, quotes use candle OPEN times.
    groups=defaultdict(dict)
    for t,a,h,v,last,old,prior,observed in db.execute("""
        SELECT d.slot,d.asset,p.hourly,f.ratio,c.c,b.c,d.bucket,d.observed
        FROM depth_study d JOIN peer_signals p ON p.t=d.slot AND p.asset=d.asset
        JOIN flow_signals f ON f.t=d.slot AND f.asset=d.asset
        JOIN quotes c ON c.t=d.slot-? AND c.asset=d.asset
        JOIN quotes b ON b.t=d.slot-? AND b.asset=d.asset
        WHERE d.horizon=15 AND d.slot BETWEEN ? AND ?""",(STEP,17*STEP,since,until)):
        if t<=observed<=min(until,t+TOLERANCE) and old>0 and last>0 and h is not None:
            groups[t][a]=(h,last/old-1,v,prior,observed)
    for t,g in groups.items():
        if set(g)!=set(ASSETS) or len({r[-1] for r in g.values()})!=1:
            continue
        mean=fmean(r[0] for r in g.values())
        weak=min(SYMBOLS,key=lambda a:g[a][1])
        choices=[]
        if g[weak][1]<0:
            choices.append(("weak",weak,SYMBOLS))
        scores={}
        for a in TRADABLE:
            h,four,v,*_=g[a]
            score=max(-h/.08,-four/.10,(mean-h)/.04)
            if score>=1 and (v or 0)>=2 and STEP<=t%DAY<=90*STEP:
                scores[a]=score
        if scores:
            choices.append(("shock",max(scores,key=scores.get),TRADABLE))
        for kind,a,peers in choices:
            h,four,v,prior,_=g[a]
            yield t+STEP,kind,a,peers,(h,four,h-mean,v,prior)


def outcome(slot,h,g):
    if set(g)!=set(ASSETS) or len({r[0] for r in g.values()})!=1:
        return "missing"
    if any(r[1] not in ("open","watch","done") for r in g.values()):
        return "missing"
    if any(r[1]!="done" for r in g.values()):
        return "pending"
    if len({(r[2],r[3]) for r in g.values()})!=1:
        return "missing"
    for obs,_,entry,end,net,_,seq,buy,sell in g.values():
        if (net is None or not slot<=obs<=slot+TOLERANCE or not LAG<=entry-obs<=TOLERANCE
                or not 0<=end-entry-h*MINUTE<=TOLERANCE or end//DAY!=slot//DAY
                or not seq<buy<sell):
            return "missing"
    return "done"


def comparisons(db,now):
    since=now//DAY*DAY-29*DAY
    windows=defaultdict(dict)
    for t,h,a,*r in db.execute("""SELECT slot,horizon,asset,observed,state,entry,finished,gain,bucket,
                               seq,entry_id,exit_id FROM depth_study WHERE slot BETWEEN ? AND ?
                               ORDER BY slot,horizon""",(since,now)):
        if r[0]>now:
            continue
        if r[2] is not None and r[2]>now:
            r[1:5]=["watch",None,None,None]
        elif r[3] is not None and r[3]>now:
            r[1]="open"
            r[3:5]=[None,None]
        windows[t,h][a]=r
    choices=defaultdict(list)
    if any(set(g)==set(ASSETS) for g in windows.values()):
        for t,*choice in signals(db,since,now):
            choices[t].append(choice)
    next_slot={}
    for (t,h),g in windows.items():
        status=outcome(t,h,g)
        obs,_,entry,end=next(iter(g.values()))[:4]
        for kind,a,peers,features in [("market",None,ASSETS,(None,)*5),*choices[t]]:
            pressure=g[a][5] if a in g else None
            net=control=diff=None
            if status=="done":
                if a is None:
                    net=fmean(r[4] for r in g.values())
                else:
                    net=g[a][4]
                    control=fmean(g[b][4] for b in peers if b!=a)
                    diff=net-control
            labels=[kind]
            if kind=="weak" and pressure in ("buyers","sellers","mixed"):
                labels.append(pressure)
            for label in labels:
                # Reserve the longest possible lifetime even for a missing or pending outcome.
                separate=t>=next_slot.get((label,h),0)
                if separate:
                    next_slot[label,h]=t+h*MINUTE+3*TOLERANCE
                yield [utc(t),h,label,a,status,int(separate),net,control,diff,*features,pressure,obs,entry,end]


def summarize(rows):
    groups=defaultdict(list)
    for row in rows:
        if row[5]:
            groups[row[1],row[2]].append(row)
    for h in HORIZONS:
        for label in ("market","weak","buyers","sellers","mixed","shock"):
            group=groups[h,label]
            if not group and label not in ("market","weak","shock"):
                continue
            done=[r for r in group if r[4]=="done"]
            yield [h,label,len(done),sum(r[4]=="pending" for r in group),
                   sum(r[4]=="missing" for r in group),sum(r[6]>0 for r in done),
                   fmean(r[6] for r in done) if done else None,
                   fmean(r[8] for r in done) if done and label!="market" else None]


def report(db,folder,now,changed):
    rows=list(comparisons(db,now))
    path=folder/"depth-context.csv"
    if changed or not path.exists():
        save_csv(path,HEADER,rows)
    return list(summarize(rows))
