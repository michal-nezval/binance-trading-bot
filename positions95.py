"""Position state is calculated from already received fills and closed five-minute marks."""
import numpy as np

from model95 import m,o,SPEC


STATE=("age_log","filled_fraction","mark_net","price_change","from_peak","from_low",
       "margin_to_stop","minutes_left")


def position(age,slot,paid,qty,entry,mark,high,low,scenario="normal"):
    """Return one vector per held position. No settlement columns or future deadlines."""
    m.check(((age>=1)&(age<=slot)&(slot<o.N)).all(),"Position timing")
    m.check(((paid>0)&(paid<=o.f.TICKET+1e-8)&(qty>0)&(entry>0)&(high>=mark)&
             (low<=mark)&(low>0)).all(),"Invalid position")
    rate=o.f.rates(scenario)[3]
    pnl=qty*mark*rate/paid-1
    change=mark/entry-1
    arr=np.column_stack((np.log1p(age*o.f.STEP),paid/o.f.TICKET,pnl,change,
                         mark/high-1,mark/low-1,change+o.f.PLAN["stop"],
                         (o.N-slot)*o.f.STEP)).astype(np.float32)
    m.check(np.isfinite(arr).all() and arr.shape==(len(age),len(STATE)),"Invalid position vector")
    return arr


def schedule(day,asset):
    """First and one later holding age per entry, selected before reading outcomes."""
    m.check(day in m.DAYS[1:] and asset in m.ASSETS,"Unknown pair or day")
    rng=np.random.default_rng([SPEC["settings"]["seed"],int(day.replace("-","")),m.ASSETS.index(asset)])
    first=np.arange(o.N-1,dtype=np.int64)
    # Age one at entry 280 is 23:25. Later ages must still precede 23:30.
    later=first[:-1]
    upper=o.N-later
    ages=np.floor(np.exp(np.log(2.)+rng.random(len(later))*np.log(upper/2))).astype(np.int64)
    return np.r_[first,later],np.r_[first+1,later+np.clip(ages,2,upper-1)]


def seller_samples(day,asset,marks,data):
    """Generate sell-vs-wait targets for independent, still-open reference purchases."""
    m.check(marks.shape==(o.N,) and np.isfinite(marks).all() and (marks>0).all(),"Bad marks")
    k=o.SCENARIOS.index("normal")
    start,t=schedule(day,asset)
    # A stop at or before t is already known when deciding at t. Later stop
    # times cannot affect eligibility, even if they precede the next decision.
    eligible=(data["qty"][k,start]>0)&(t*o.f.STEP<data["deadline"][k,start])
    start,t=start[eligible],t[eligible]
    paid,qty,price=(data[name][k,start] for name in ("paid","qty","price"))
    age=t-start
    # marks[0] is 00:05 UTC. The mark at the entry decision is not a held observation.
    offsets=np.arange(int(age.max(initial=0)))
    path=marks[np.minimum(start[:,None]+offsets,t[:,None]-1)]
    high=path.max(axis=1,initial=0.)
    low=path.min(axis=1,initial=np.inf)
    state=position(age,t,paid,qty,price,marks[t-1],high,low)
    at=o.position(start,t)
    now=data["net"][k,at]
    wait=data["net"][k,at+1]
    advantage=(now-wait)/paid
    m.check(np.isfinite(advantage).all(),"No outcome for an eligible position")
    return start,t,state,advantage


def market_data(path,days):
    """Read only the marks known at a decision. No use of post-decision minute rows."""
    with np.load(path,allow_pickle=False) as src:
        m.check(src["days"].tolist()==days and tuple(src["columns"])==m.COLUMNS,"Misaligned minute days")
        return src["values"][:,o.f.SALES-1,m.COLUMNS.index("close")].copy()


def exits(scenario,marks,data,predict,details=False):
    """Simulate all independent purchase paths for a single day and pair.

    The callback receives only the current clock and state. Runs one step at a time,
    also supporting miniature deterministic policies for external audit.
    """
    k=o.SCENARIOS.index(scenario)
    qty,paid,px,deadline=(data[key][k] for key in ("qty","paid","price","deadline"))
    chosen=np.zeros(o.N,dtype=np.int64)
    active=np.empty(0,dtype=np.int64)
    high=np.zeros(o.N)
    low=np.full(o.N,np.inf)
    observed=[]
    for t in range(1,o.N+1):
        if qty[t-1]>0:
            active=np.append(active,t-1)
        if not len(active):
            continue
        due=deadline[active]<=t*o.f.STEP
        chosen[active[due]]=t
        active=active[~due]
        if not len(active):
            continue
        mark=np.full(len(active),marks[t-1])
        high[active]=np.maximum(high[active],mark)
        low[active]=np.minimum(low[active],mark)
        state=position(t-active,np.full_like(active,t),paid[active],qty[active],px[active],
                       mark,high[active],low[active],scenario)
        score=predict(t,state)
        m.check(score.shape==(len(active),) and np.isfinite(score).all(),"Bad forecast")
        if details:
            observed.append((t,active.copy(),state,score))
        chosen[active[score>0]]=t
        active=active[score<=0]
    m.check(not len(active) and np.array_equal(chosen>0,qty>0),"Unresolved decision")
    ids=np.flatnonzero(chosen)
    net=np.zeros(o.N)
    net[ids]=data["net"][k,o.position(ids,chosen[ids])]
    m.check(np.isfinite(net).all(),"Invalid buy outcome")
    return chosen,net,observed


def batch_exits(scenario,marks,data,predict):
    """Same rule across a batch of independent day-pairs, grouped by elapsed age.

    The callback receives day-pair and time indices to look up closed market observations.
    No batch-dependent normalization or cross-time aggregation is permissible.
    """
    k=o.SCENARIOS.index(scenario)
    qty,paid,px,deadline=(data[key][:,k] for key in ("qty","paid","price","deadline"))
    m.check(qty.shape==marks.shape and qty.shape[1]==o.N,"Invalid day batch")
    chosen=np.zeros(qty.shape,dtype=np.int64)
    d,i=np.nonzero(qty>0)
    high=np.zeros(len(d))
    low=np.full(len(d),np.inf)
    for age in range(1,o.N+1):
        if not len(d):
            break
        t=i+age
        due=deadline[d,i]<=t*o.f.STEP
        chosen[d[due],i[due]]=t[due]
        d,i,t,high,low=(arr[~due] for arr in (d,i,t,high,low))
        if not len(d):
            break
        mark=marks[d,t-1]
        high,low=np.maximum(high,mark),np.minimum(low,mark)
        state=position(t-i,t,paid[d,i],qty[d,i],px[d,i],mark,high,low,scenario)
        scores=predict(d,t,state)
        m.check(scores.shape==d.shape and np.isfinite(scores).all(),"Bad batch forecast")
        sale=scores>0
        chosen[d[sale],i[sale]]=t[sale]
        d,i,high,low=(arr[~sale] for arr in (d,i,high,low))
    m.check(not len(d) and np.array_equal(chosen>0,qty>0),"Unresolved batch")
    d,i=np.nonzero(chosen)
    net=np.zeros_like(qty)
    net[d,i]=data["net"][d,k,o.position(i,chosen[d,i])]
    m.check(np.isfinite(net).all(),"Invalid purchase outcomes")
    return chosen,net
