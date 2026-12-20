"""Forward-only UTC trading calendar. Unobserved signals are never reconstructed."""
from collections import defaultdict
from datetime import date,timedelta
from daily_policy import closed_days,PRIORITY
from market import STEP,utc,stamp
from weekly_policy import weekday,CADENCE,MIDNIGHT_ACCOUNTS,DYNAMIC
from report import save_csv
from spot_archive import DAY

ACCOUNTS=(11,13,*PRIORITY)
MINUTE=60000
GAP=3*MINUTE


def prepare(db):
    db.execute("CREATE TABLE IF NOT EXISTS paper_decision("
               "account INTEGER,boundary INTEGER,ready INTEGER,seen INTEGER,due INTEGER,"
               "kind TEXT,targets TEXT,status TEXT,resolved INTEGER,PRIMARY KEY(account,boundary))")
    db.execute("CREATE INDEX IF NOT EXISTS paper_pending ON paper_decision(account,due) WHERE status='pending'")


def observe(db,account,now,state,ready):
    """Keep the first actual observation of each signal, including its intended time."""
    prepare(db)
    boundary=now//STEP*STEP
    armed=state.get("seen")==now and state.get("due")==boundary+STEP
    kind="evening" if state.get("evening") else "growth" if state.get("trend") else "reversal"
    if account in MIDNIGHT_ACCOUNTS and kind=="evening":
        kind="extension" if state.get("extension") else "midnight"
    if armed:
        db.execute("INSERT OR REPLACE INTO paper_decision VALUES(?,?,?,?,?,?,?,?,NULL)",
                   (account,boundary,1,now,state["due"],kind," ".join(state["targets"]),"pending"))
    else:
        db.execute("INSERT INTO paper_decision(account,boundary,ready) VALUES(?,?,?) "
                   "ON CONFLICT(account,boundary) DO UPDATE SET ready=1 "
                   "WHERE excluded.ready=1 AND paper_decision.ready=0",(account,boundary,int(ready)))


def resolve(db,account,now,state,events,blocked):
    boundary=now//STEP*STEP
    db.execute("UPDATE paper_decision SET status='late',resolved=? "
               "WHERE account=? AND status='pending' AND due<?",(now,account,boundary))
    if state.get("due",0)>boundary and state.get("seen")==now:
        status="replaced"
    elif now-boundary>120000:
        status="late"
    elif blocked:
        status="blocked"
    elif any(r[1]=="BUY" for r in events):
        status="bought"
    else:
        status="skipped"
    db.execute("UPDATE paper_decision SET status=?,resolved=? WHERE account=? AND status='pending' AND due=?",
               (status,now,account,boundary))


def coverage(times,day,now,start):
    """Measure the part of each gap falling inside this UTC day."""
    end=min(day+DAY,now)
    begin=max(day,start)
    prev=begin
    largest=0
    for t in times:
        if not prev<=t<=end:
            raise ValueError("Unordered snapshot times")
        largest=max(largest,t-prev)
        prev=t
    return max(largest,end-prev)


def calendar(db,account,now,start,days=30):
    today=now//DAY*DAY
    first=max(start//DAY*DAY,today-(days-1)*DAY)
    ticks=defaultdict(list)
    gap_days=set()
    prev=db.execute("SELECT max(t) FROM paper_equity WHERE account=? AND t<?",(account,first)).fetchone()[0]
    for t, in db.execute("SELECT t FROM paper_equity WHERE account=? AND t BETWEEN ? AND ? ORDER BY t",
                         (account,first,now)):
        if prev is not None and t-prev>GAP:
            gap_days.update(range(max(first,prev//DAY*DAY),t,DAY))
        ticks[t//DAY*DAY].append(t)
        prev=t
    ready=defaultdict(int)
    decisions=defaultdict(list)
    for t,valid,status in db.execute("SELECT boundary,ready,status FROM paper_decision "
                                     "WHERE account=? AND boundary BETWEEN ? AND ? ORDER BY boundary",
                                     (account,first,now)):
        day=t//DAY*DAY
        ready[day]+=valid
        if status:
            decisions[day].append(status)
    bought={t//DAY*DAY for t, in db.execute(
        "SELECT t FROM fills WHERE account=? AND side='BUY' AND t BETWEEN ? AND ?",(account,first,now))}
    settled={r[0]:r[2] for r in closed_days(db,account)}
    unverified=set()
    if account==DYNAMIC and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dynamic_checks'").fetchone():
        unverified={t//DAY*DAY for t, in db.execute(
            "SELECT t FROM dynamic_checks WHERE result IN ('missing','late') AND t BETWEEN ? AND ?",(first,now))}
    for day in range(first,today+1,DAY):
        date=utc(day)[:10]
        gap=coverage(ticks[day],day,now,start)
        outage=gap>GAP or day in gap_days
        partial=start>day-STEP
        expected=(min(now,day+DAY-1)-day)//STEP+1
        incomplete=ready[day]<expected or day in unverified
        flags=decisions[day]
        pnl=None
        if day in bought:
            if date not in settled:
                status="open"
            elif day==today:
                status="settling"
            else:
                pnl=settled[date]
                status="win" if pnl>0 else "loss" if pnl<0 else "flat"
        elif "pending" in flags:
            status="pending"
        elif "late" in flags:
            status="late"
        elif "blocked" in flags:
            status="blocked"
        elif "skipped" in flags:
            status="skipped"
        elif day==today:
            status="watching"
        elif outage or incomplete or partial:
            status="unknown"
        else:
            status="no_signal"
        yield [date,account,status,pnl,len(ticks[day]),ready[day],expected,round(gap/MINUTE,2),
               int(partial),int(outage),int(incomplete)," ".join(flags)]


def report(db,folder,now,states):
    rows=[row for account in ACCOUNTS for row in calendar(db,account,now,states[account]["start"])]
    rows.sort(key=lambda r:(r[0],r[1]),reverse=True)
    save_csv(folder/"daily-calendar.csv","day_utc account status net_usdt observations ready_quarters "
             "elapsed_quarters longest_gap_min partial_day gap missing_data signals",rows)
    signals=[[account,utc(t),utc(seen),utc(due),kind,targets,status,utc(end) if end else ""]
             for account,t,seen,due,kind,targets,status,end in db.execute(
             "SELECT account,boundary,seen,due,kind,targets,status,resolved FROM paper_decision "
             "WHERE status IS NOT NULL ORDER BY boundary DESC,account DESC")]
    save_csv(folder/"daily-signals.csv","account boundary_utc observed_utc due_utc kind assets status resolved_utc",signals)
    return rows


def weekly_report(folder,rows,now):
    """Only fully observed, settled Monday to Sunday periods enter the score."""
    groups=defaultdict(list)
    for r in rows:
        if r[1] in (11,16,*CADENCE):
            day=stamp(r[0])//DAY
            groups[day-weekday(day),r[1]].append(r)
    results=[]
    for (monday,account),days in sorted(groups.items(),reverse=True):
        complete=(len({r[0] for r in days})==7 and (monday+7)*DAY<=now
                  and all(not any(r[8:11]) and r[2] not in ("unknown","open","settling","pending","late","blocked")
                          for r in days))
        counted=[r for r in days if r[2] in ("win","loss","flat")]
        net=sum(r[3] for r in counted) if complete else None
        outcome=("partial" if not complete else "idle" if not counted else
                 "win" if net>0 else "loss" if net<0 else "flat")
        first=date(1970,1,1)+timedelta(days=monday)
        results.append([first.isoformat(),(first+timedelta(days=6)).isoformat(),account,len(counted),net,outcome])
    save_csv(folder/"weekly-calendar.csv","monday_utc sunday_utc account settled_days net_usdt status",results)
    return results
