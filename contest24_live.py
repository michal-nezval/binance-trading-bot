"""Read-only observer of paper24. Store forecasts separately before joining to outcomes."""
from contextlib import closing
import json
import sqlite3
import sys
import time

from contest24 import Contest,METHODS,VERSION
from contest24_review import ledger,errors
from learner24 import DAY,MIN_TRAIN,dump
from paper24 import DB,OUT,RUN
from report import atomic,save_csv
from drift26 import monitor,MAX_DELAY
import rebound24

STOP=RUN/"contest24_live.stop"
FILE=DB.with_name("contest24.sqlite3")
WINDOW=MAX_DELAY


def clock():
    return time.time_ns()//1000000


class Observer:
    version=VERSION
    title="live"
    scope=""
    days=90

    def __init__(self,source,db):
        self.source=source
        self.db=db
        self.day=None
        self.model=None
        self.source.row_factory=sqlite3.Row
        self.source.execute("PRAGMA query_only=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS forecasts(
            version TEXT, uid INTEGER, processed INTEGER, cutoff INTEGER, samples INTEGER,
            scores TEXT, saved INTEGER, PRIMARY KEY(version,uid,processed))""")
        db.execute("""CREATE TABLE IF NOT EXISTS runs(version TEXT PRIMARY KEY,started INTEGER)""")
        db.execute("INSERT OR IGNORE INTO runs VALUES(?,?)",(self.version,clock()))
        self.started=db.execute("SELECT started FROM runs WHERE version=?",(self.version,)).fetchone()[0]
        db.commit()

    def examples(self,day):
        return [(end,json.loads(x),pnl/cost) for end,x,pnl,cost in self.source.execute(
            f"""SELECT closed,features,pnl,cost FROM opportunities
               WHERE status='done' AND closed>=? AND closed<? {self.scope} ORDER BY id""",(day-self.days*DAY,day))]

    build=staticmethod(Contest)

    def train(self,day):
        examples=self.examples(day)
        self.n=len(examples)
        self.model=self.build(examples,day) if self.n>=MIN_TRAIN else None
        self.day=day

    def tick(self,now):
        day=now//DAY*DAY
        if self.day!=day:
            self.train(day)
        if self.model is None:
            return
        # Fetch only inputs. Never reconstruct predictions for older data.
        latest=self.db.execute("SELECT MAX(uid) FROM forecasts WHERE version=?",(self.version,)).fetchone()[0] or 0
        rows=self.source.execute(f"""SELECT id,processed,features FROM opportunities
                  WHERE id>? AND processed>=? AND processed<=? AND decision>=? {self.scope} ORDER BY id""",
                  (latest,max(self.started,day,now-WINDOW),now,day)).fetchall()
        for uid,t,x in rows:
            p=self.model.scores(json.loads(x))
            p["mean"]=self.model.mean
            self.db.execute("INSERT INTO forecasts VALUES(?,?,?,?,?,?,NULL)",
                            (self.version,uid,t,day,self.n,dump(p)))
            self.db.commit()
            # A crash between these writes leaves a forecast ineligible for evaluation.
            saved=clock()
            self.db.execute("UPDATE forecasts SET saved=? WHERE version=? AND uid=? AND processed=?",
                            (saved,self.version,uid,t))
            self.db.commit()

    def predictions(self,version,since):
        return {(uid,t):(scores,saved,n) for uid,t,scores,saved,n in self.db.execute(
            "SELECT uid,processed,scores,saved,samples FROM forecasts WHERE version=? AND processed>=?",
            (version,since))}

    @staticmethod
    def timely(t,saved,closed):
        return saved is not None and t<=saved<=t+WINDOW and (closed is None or saved<closed)

    def report(self,now):
        since=max(self.started,(now//DAY-29)*DAY)
        predictions=self.predictions(self.version,since)
        entries=[]
        records=[]
        late=unscored=0
        for r in self.source.execute(f"""SELECT id,asset,processed,decision,kind,status,closed,cost,pnl,
                json_extract(context,'$.reference') AS baseline
                FROM opportunities WHERE decision>=? {self.scope} ORDER BY id""",(since-5000,)):
            t=r["processed"]
            if t<since:
                continue
            pair=predictions.get((r["id"],t))
            if pair is None:
                unscored+=1
                continue
            scores,saved,n=pair
            if not self.timely(t,saved,r["closed"]):
                late+=1
                continue
            pred=json.loads(scores)
            pred["base"]=bool(r["baseline"])
            entries.append((r,pred))
            records.append([r["id"],r["asset"],t,saved,n,r["kind"],r["status"],int(pred["base"]),
                            *(pred[k] for k in METHODS),pred["mean"],r["closed"],r["pnl"],r["cost"]])
        return self.summary(now,since,entries,late,unscored),records

    def summary(self,now,since,entries,late,unscored):
        done=sum(r["status"]=="done" for r,p in entries)
        available=self.source.execute(f"""SELECT COUNT(*) FROM opportunities WHERE status='done'
                    AND closed>=? AND closed<? {self.scope}""",(self.day-(self.days-1)*DAY,now)).fetchone()[0]
        rows=[]
        for arm in ("base",*METHODS,"mean"):
            result=ledger(entries,arm)[1] if arm!="mean" else dict(arm=arm)
            if arm!="base" and done:
                n,sse=errors(entries,arm)
                result["rmse"]=100*(sse/n)**.5
            rows.append(result)
        return dict(now=now,since=since,n=self.n,available=available,minimum=MIN_TRAIN,
                    monitor=monitor(entries,now,METHODS),
                    count=len(entries),done=done,late=late,unscored=unscored,rows=rows)


class Rebounds(Observer):
    version="rebound-v1"
    title="rebounds"
    scope="AND kind IN ('bounce','pressure')"
    days=rebound24.DAYS
    build=staticmethod(rebound24.extended)

    def __init__(self,source,db,seed):
        super().__init__(source,db)
        # Exclude entire archive sessions overlapping the live collection.
        first=source.execute("SELECT MIN(decision) FROM opportunities").fetchone()[0]
        end=min(first if first is not None else self.started,self.started)//DAY*DAY
        self.seed=[row for row in seed if row[0]<end]

    def historical(self,day):
        return [r for r in self.seed if day-self.days*DAY<=r[0]<day]

    def examples(self,day):
        return self.historical(day)+super().examples(day)

    def summary(self,now,since,entries,late,unscored):
        data=super().summary(now,since,entries,late,unscored)
        data["archive"]=len(self.historical(self.day))
        data["available"]+=len(self.historical(self.day+DAY))
        data["other"]=sum(r["asset"] not in rebound24.MARKETS for r,p in entries)
        # Compare on the intersection only, using the original timestamped scores.
        original=self.predictions(VERSION,since)
        common=[]
        for r,p in entries:
            t=r["processed"]
            pair=original.get((r["id"],t))
            if r["status"]=="done" and pair and self.timely(t,pair[1],r["closed"]):
                old=json.loads(pair[0])
                common.append((r,{**p,**{"old_"+k:old[k] for k in METHODS}}))
        data["matched"]=len(common)
        data["pairs"]=[]
        for k in METHODS:
            for arm in ("old_"+k,k):
                result=ledger(common,arm)[1]
                if common:
                    result["rmse"]=100*(errors(common,arm)[1]/len(common))**.5
                data["pairs"].append(result)
        return data


def publish(observer,now):
    data,records=observer.report(now)
    target=OUT/"contest"
    target.mkdir(exist_ok=True,parents=True)
    save_csv(target/(observer.title+".csv"),"id asset processed saved train kind status base ridge neighbors trees mean closed pnl cost",records)
    atomic(target/(observer.title+"-accuracy.json"),dump(data["monitor"]))
    template=DB.parent.parent/"contest24_live.html"
    atomic(target/(observer.title+".html"),template.read_text(encoding="utf-8").replace("__DATA__",dump(data)))
    print(observer.version,"UTC cutoff",observer.day,"training",data["n"],"available",data["available"],
          "scored",data["count"],"closed",data["done"],"late",data["late"],flush=True)


def main():
    if sys.argv[1:]==["stop"]:
        RUN.mkdir(exist_ok=True,parents=True)
        STOP.touch()
        return
    if sys.argv[1:]!=["run"]:
        raise SystemExit("Spouštějte přes paper_runner.py contest24_live")
    while not DB.exists() and not STOP.exists():
        time.sleep(2)
    if STOP.exists():
        return
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as source,closing(sqlite3.connect(FILE)) as db:
        observer=Observer(source,db)
        try:
            focus=Rebounds(source,db,rebound24.load_seed())
        except (OSError,ValueError) as exc:
            print("Rebound observer inactive:",exc,flush=True)
            focus=None
        previous=0
        while not STOP.exists():
            now=clock()
            observer.tick(now)
            if focus:
                focus.tick(clock())
            if now-previous>=60000 or now//DAY!=previous//DAY:
                publish(observer,clock())
                if focus:
                    publish(focus,clock())
                previous=now
            time.sleep(2)


if __name__=="__main__":
    main()
