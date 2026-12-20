"""Compare retained five-second book samples over one common observed window."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime,timezone
import sqlite3
import time

from report import save_csv
from ws_paper import ASSETS,BASE,DAY

DATABASES={23:'ws-paper',24:'learning24',25:'flow25'}
DEST=BASE/'reports/flow25/coverage'


@dataclass(frozen=True)
class Interval:
    start:int
    end:int
    account:int
    asset:str


def stretches(samples,start,end):
    """Only use gaps bracketed by actual samples, clipped to common coverage."""
    for (account,asset),series in samples.items():
        for before,after in zip(series,series[1:]):
            if after<=before:
                raise ValueError('Non-monotonic samples')
            if after-before>15000 and before<end and after>start:
                yield Interval(max(before,start),min(after,end),account,asset)


def episodes(intervals):
    """Merge overlapping intervals, including chained overlaps across markets."""
    current=[]
    end=0
    for row in sorted(intervals,key=lambda r:r.start):
        if current and row.start>=end:
            yield current
            current=[]
        current.append(row)
        end=max(end,row.end)
    if current:
        yield current


def seconds(group):
    return (max(r.end for r in group)-min(r.start for r in group))/1000.


def stamp(t):
    return datetime.fromtimestamp(t/1000.,timezone.utc).isoformat(timespec='milliseconds')


def run():
    now=int(time.time()*1000)
    samples={}
    journal={}
    for k,name in DATABASES.items():
        path=BASE/'data'/(name+'.sqlite3')
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            db.execute("BEGIN")
            for a in ASSETS:
                samples[k,a]=[]
            for t,a in db.execute("SELECT t,asset FROM samples WHERE t>=? ORDER BY t",(now-7*DAY,)):
                samples[k,a].append(t)
            journal[k]=db.execute("SELECT t,reason FROM journal WHERE action='GAP' AND t>=?",(now-7*DAY,)).fetchall()
    if not all(samples.values()):
        raise ValueError('No common data')
    start=max(s[0] for s in samples.values())
    end=min(s[-1] for s in samples.values())
    if start>=end:
        raise ValueError('Disjoint coverage')
    intervals=list(stretches(samples,start,end))
    summary=[]
    details=[]
    for account in [*DATABASES,'all']:
        keys=[k for k in DATABASES if account in (k,'all')]
        part=[i for i in intervals if i.account in keys]
        groups=list(episodes(part))
        logs=[reason for k in keys for t,reason in journal[k] if start<=t<=end]
        latest=min(s[-1] for (k,a),s in samples.items() if k in keys)
        summary.append([account,stamp(start),stamp(end),round((now-latest)/1000,2),
                        len(logs),sum('100 úrovní' in reason for reason in logs),len(part),
                        len(groups),round(sum(map(seconds,groups)),3),
                        max(((r.end-r.start)/1000 for r in part),default=0)])
        for g in groups:
            details.append([account,stamp(g[0].start),stamp(max(r.end for r in g)),seconds(g),
                            len(g),len({r.asset for r in g}),len({r.account for r in g})])
    DEST.mkdir(exist_ok=True,parents=True)
    save_csv(DEST/'summary.csv','account start_utc end_utc oldest_tail_age_s notices depth_notices intervals episodes span_s longest_interval_s',summary)
    save_csv(DEST/'episodes.csv','account start_utc end_utc span_s intervals markets accounts',details)
    save_csv(DEST/'intervals.csv','account asset before_utc after_utc seconds',
             [[r.account,r.asset,stamp(r.start),stamp(r.end),(r.end-r.start)/1000] for r in intervals])
    for r in summary:
        print(*r)


if __name__=='__main__':
    run()
