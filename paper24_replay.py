"""Replay isolated L2 days with closed volume bars. Never touch the live ledgers."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import json
import sqlite3

from learner24 import MARGIN, evaluate_path, fit, predict
from market import stamp
from minute_spot import read
from paper24 import DAY, MIN, OUT, Service
from report import save_csv
from ws_basket_replay import merged, packets
from ws_bounce import DAYS, FRESH, MARKETS, MINUTES
from ws_paper import CAPITAL


def volume_rows(start,asset,bars):
    # Approximate the once-per-minute observation with the previous closed
    # quarter, first visible one minute after close. No live receipt times here.
    for stop in range(15,1440,15):
        quote,trades,taker=bars[stop-15:stop,5:8].sum(axis=0)
        if quote>0:
            for minute in range(stop+1,stop+16):
                yield asset,start+minute*MIN,float(quote),float(taker/quote),int(trades)


def replay(day,*,export=None,volumes=None):
    start=stamp(day)
    with closing(sqlite3.connect(":memory:")) as db,closing(sqlite3.connect(":memory:")) as tape:
        tape.execute("CREATE TABLE tape(asset,t,turnover,buy_ratio,trades,PRIMARY KEY(asset,t))")
        for asset in MARKETS:
            rows=volumes(asset) if volumes else volume_rows(start,asset,read(asset,day[:7])[:1440])
            tape.executemany("INSERT INTO tape VALUES(?,?,?,?,?)",rows)
        account=Service(db,tape)
        last=start
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            now=r.get("received",r["t"])
            if now<last or now>=start+DAY:
                raise ValueError("Invalid archive clock")
            last=now
            if r["type"]=="gap":
                r.setdefault("reason","Snapshot reset")
            account.apply(r,now)
        s=account.main.state
        if s["pos"] or s["pending"]:
            raise ValueError("Unresolved position")
        counts=dict(db.execute("SELECT status,count(*) FROM opportunities GROUP BY status"))
        account.main.models.nightly(start+DAY)
        trained,verdict=db.execute("SELECT n,verdict FROM models WHERE day=?",(start+DAY,)).fetchone()
        if trained!=counts.get("done",0) or verdict!="testing":
            raise ValueError("Missing or invalid training examples")
        outcomes=db.execute("""SELECT decision,closed,pnl,cost,allowed,features FROM opportunities
                               WHERE status='done' ORDER BY id""").fetchall()
        if export is not None:
            save_csv(export,"id asset decision processed kind features allowed status closed cost pnl",
                     db.execute("""SELECT id,asset,decision,processed,kind,features,allowed,status,
                                   closed,cost,pnl FROM opportunities ORDER BY id"""))
        return [day,account.main.updates,account.main.gaps,sum(counts.values()),trained,
                counts.get("skip",0),counts.get("gap",0),s["exits"],s["wins"],s["cash"]-CAPITAL],outcomes


def forward(batches):
    """Test a fixed model on each later day. This cannot qualify a live model."""
    examples=[]
    prev=0
    for row,outcomes in batches:
        day=stamp(row[0])
        if day<=prev or any(not day<=r[0]<r[1]<day+DAY for r in outcomes):
            raise ValueError("Invalid training chronology")
        prev=day
        examples=[r for r in examples if day-90*DAY<=r[0]<day]
        weights=fit(examples,day)
        paths=[]
        new=[]
        for t,end,pnl,cost,allowed,features in outcomes:
            x=json.loads(features)
            new.append((end,x,pnl/cost))
            if weights:
                paths.append((t,end,pnl,cost,allowed,predict(weights,x)>MARGIN))
        if weights:
            yield [row[0],len(examples),len(paths),*evaluate_path(paths,4),*evaluate_path(paths,5)]
        examples.extend(new)


if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=[]
        batches=[]
        for row,outcomes in pool.map(replay,FRESH+DAYS):
            print(row,flush=True)
            rows.append(row)
            batches.append((row,outcomes))
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"replay.csv","day updates gaps observations trained skips interrupted trades wins net_usdt",rows)
    comparisons=list(forward(batches))
    for result in comparisons:
        print(result)
    save_csv(OUT/"forward.csv","day train_n complete reference_n reference_net model_n model_net",comparisons)
