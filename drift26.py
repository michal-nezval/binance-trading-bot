"""Passive monitoring of resolved forecasts against their original reference forecast."""
import math

HOUR = 3600000
RECENT, PRIOR = 24, 72
MAX_DELAY = 10000


def metrics(n, hours, squared, baseline, signed):
    rmse = math.sqrt(squared/n) if n else None
    reference = math.sqrt(baseline/n) if n else None
    return dict(n=n,hours=hours,rmse=rmse,reference=reference,
                ratio=rmse/reference if reference else None,bias=signed/n if n else None)


def classify(old,new):
    if (new["hours"]<12 or old["hours"]<36 or new["n"]<48 or old["n"]<144
            or new["ratio"] is None or old["ratio"] is None):
        return "waiting"
    if new["ratio"]>=1.10 and new["ratio"]-old["ratio"]>=.10:
        return "warning"
    return "observing"


def monitor(entries, now, methods):
    """Entries come from the observer's timely, previously saved intersection only."""
    end = now//HOUR*HOUR
    split = end-RECENT*HOUR
    first = split-PRIOR*HOUR
    buckets = [[],[]]
    for row,pred in entries:
        t = row["closed"]
        if row["status"]!="done" or t is None or not first<=t<end:
            continue
        if not (row["cost"] and row["cost"]>0 and row["pnl"] is not None):
            continue
        actual = row["pnl"]/row["cost"]
        if not all(math.isfinite(x) for x in (actual,pred["mean"],*(pred[k] for k in methods))):
            continue
        buckets[int(t>=split)].append((t,actual,pred))

    def summary(batch,k):
        errors = [(p[k]-y)*10000 for _,y,p in batch]
        return metrics(len(batch),len({t//HOUR for t,_,_ in batch}),
                       math.fsum(e*e for e in errors),
                       math.fsum(((p["mean"]-y)*10000)**2 for _,y,p in batch),math.fsum(errors))

    status = []
    for method in methods:
        old,new = [summary(batch,method) for batch in buckets]
        status.append(dict(model=method,prior=old,recent=new,state=classify(old,new)))
    return dict(end=end,rows=status)
