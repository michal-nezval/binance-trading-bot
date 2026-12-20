"""Account 23. Public depth changes, no keys, no exchange orders."""
from collections import defaultdict,deque
from contextlib import closing
import json
import math
import os
import queue
import threading
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

from liquidity import FEE,BUFFER,MAX_SPREAD,MAX_IMPACT,levels,sweep
from market import STEP,utc
from report import atomic,save_csv
from spot_archive import ASSETS,DAY

BASE=Path(__file__).resolve().parent
DB=BASE/"data/ws-paper.sqlite3"
OUT=BASE/"reports/websocket"
RUN=BASE/"data/paper-runtime"
MIN=60000
BUY=(1+FEE)*(1+BUFFER)
SELL=(1-FEE)*(1-BUFFER)
CAPITAL=10000.
LIMIT=.0125


def validate(raw):
    a,t,seq=raw["asset"],raw["t"],raw["id"]
    if a not in ASSETS or any(type(x)!=int or x<=0 for x in (t,seq,raw["received"])):
        raise ValueError("Invalid book identity")
    bids,asks=levels(raw["bids"],-1),levels(raw["asks"],1)
    if (bids[0][0]!=raw["bid"] or asks[0][0]!=raw["ask"] or bids[0][0]>=asks[0][0]
            or not all(0<=raw[k]<math.inf for k in ("buyers","sellers"))):
        raise ValueError("Invalid book")
    return a,t,seq


def evaluate(history):
    """Last 15 minutes. Only actual observations vote in the last minute."""
    now,bid,_=history[-1]
    if now-history[0][0]<STEP-5000 or len(history)<450:
        return None
    peak=max(p for t,p,_ in history if t<=now-3*MIN)
    low=min(p for t,p,_ in history if t>now-3*MIN)
    votes=[v for t,_,v in history if t>now-MIN]
    prev=next(p for t,p,_ in reversed(history) if t<=now-30000)
    if len(votes)<30:
        return None
    return dict(fall=1-low/peak,bounce=bid/low-1,change=bid/prev-1,
                sustained=sum(v>=.55 for v in votes)/len(votes),samples=len(votes))


def conditions(metrics):
    return dict(fall=metrics["fall"]>=.008,low=metrics["bounce"]>=.0015,
                high=metrics["bounce"]<=.006,rising=metrics["change"]>0,
                pressure=metrics["sustained"]>=.6)


def qualifies(metrics,pressure=True):
    if not metrics:
        return False
    flags=conditions(metrics)
    if not pressure:
        flags.pop("pressure")
    return all(flags.values())


class Trial:
    number=23
    control_prefix="control_"

    def __init__(self,db,*,pressure=True,paired=False,local_wait=False,control=False):
        self.db=db
        self.pressure=pressure
        self.paired=paired
        self.local_wait=local_wait
        self.processed=None
        self.dirty=False
        self.control_ledger=control or not pressure
        prefix=self.control_prefix if self.control_ledger else ""
        self.accounts=prefix+"account"
        self.journal=prefix+"journal"
        db.execute(f"CREATE TABLE IF NOT EXISTS {self.accounts}(id INTEGER PRIMARY KEY,state TEXT)")
        db.execute(f"""CREATE TABLE IF NOT EXISTS {self.journal}(id INTEGER PRIMARY KEY,t INTEGER,asset TEXT,
            action TEXT,reason TEXT,qty REAL,amount REAL,pnl REAL,detail TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS samples(t INTEGER,asset TEXT,seq INTEGER,bid REAL,ask REAL,
            buyers REAL,sellers REAL,PRIMARY KEY(t,asset)) WITHOUT ROWID""")
        row=db.execute(f"SELECT state FROM {self.accounts} WHERE id=?",(self.number,)).fetchone()
        self.state=json.loads(row[0]) if row else dict(start=None,cash=CAPITAL,pos=None,pending=None,
                                                    day=None,buys=0,next_buy=0,exits=0,wins=0)
        self.history=defaultdict(deque)
        self.latest={}
        self.metrics={}
        self.saved={}
        self.flush_at=0
        self.trim_at=0
        self.updates=0
        self.gaps=0
        self.refreshes={}
        if self.state["pending"]:
            self.gap(None,int(time.time()*1000),"Restart")

    def log(self,t,a,action,reason,detail,qty=0.,amount=0.,pnl=None):
        self.db.execute(f"INSERT INTO {self.journal}(t,asset,action,reason,qty,amount,pnl,detail) VALUES(?,?,?,?,?,?,?,?)",
                        (t,a,action,reason,qty,amount,pnl,json.dumps(detail,allow_nan=False)))
        self.save()

    def save(self):
        self.dirty=True
        if not self.paired:
            self.write_state()
            self.db.commit()

    def write_state(self):
        self.db.execute(f"INSERT OR REPLACE INTO {self.accounts} VALUES(?,?)",(self.number,json.dumps(self.state,allow_nan=False)))
        self.dirty=False

    def gap(self,a,t,reason):
        self.gaps+=1
        for key in ASSETS if a is None else [a]:
            self.history.pop(key,None)
            self.metrics.pop(key,None)
            self.latest.pop(key,None)
        pending=self.state["pending"]
        if pending and a in (None,pending["asset"]):
            self.state["pending"]=None
            self.log(t,pending["asset"],"SKIP","Výpadek před nákupem",pending)
        self.log(t,a or "*","GAP",reason,{})

    def tick(self,r,now):
        a,t,seq=validate(r)
        if not (-1000<=now-t<=3000 and -1000<=r["received"]-t<=3000):
            return
        prior=self.latest.get(a)
        if prior and (t<=prior["t"] or seq<=prior["id"]):
            return
        if prior and t-prior["t"]>15000:
            self.gap(a,t,"Mezera přes 15 s")
        self.latest[a]=r
        if "refreshes" in r:
            self.refreshes[a]=(r["refreshes"],r["refreshFailures"])
        self.updates+=1
        s=self.state
        if s["start"] is None:
            s["start"]=t
        if s["day"] is None or t//DAY>s["day"]:
            s.update(day=t//DAY,buys=0)
        history=self.history[a]
        total=r["buyers"]+r["sellers"]
        history.append((t,r["bid"],r["buyers"]/total if total else 0.))
        while history[0][0]<t-STEP:
            history.popleft()
        if t//5000>self.saved.get(a,-1):
            self.saved[a]=t//5000
            if not self.control_ledger or not self.paired:
                self.db.execute("INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?,?)",
                                (t,a,seq,r["bid"],r["ask"],r["buyers"],r["sellers"]))
            self.metrics[a]=evaluate(history)
        if t>=self.trim_at and (not self.control_ledger or not self.paired):
            self.db.execute("DELETE FROM samples WHERE t<?",(t-7*DAY,))
            self.trim_at=t+3600000
        if self.local_wait:
            self.processed=max(now,r["received"])
        self.decide(r)
        if t>=self.flush_at:
            self.save()
            self.flush_at=t+5000

    def matches(self,metrics):
        return qualifies(metrics,self.pressure)

    def decide(self,r):
        a,t,seq=r["asset"],r["t"],r["id"]
        s=self.state
        pos=s["pos"]
        if pos:
            if a!=pos["asset"] or t<=pos["entry"] or seq<=pos["last_id"]:
                return
            qty,value=sweep(r["bids"],pos["qty"],False)
            rate=value*SELL/qty/pos["unit"]-1
            if pos.get("exit"):
                if t>=pos["exit"]+1000 and r["received"]>=pos.get("sell_after",0):
                    self.sell(r,qty,value*SELL)
                return
            reason=("Stop-loss" if r["bid"]<=pos["price"]*.992 else
                    "Cíl" if rate>=.015 and qty>=pos["qty"]-1e-12 else
                    "Časový limit" if t>=pos["deadline"] else None)
            if reason:
                pos.update(exit=t,reason=reason,last_id=seq)
                if self.local_wait:
                    pos["sell_after"]=self.processed+1000
                self.log(t,a,"EXIT",reason,dict(r,processed=self.processed) if self.local_wait else r)
            return
        p=s["pending"]
        if p:
            expired=("processed" in p and self.processed is not None and self.processed-p["processed"]>5000)
            if expired or t-p["t"]>5000 or t//DAY!=p["t"]//DAY and t>p["t"]:
                s["pending"]=None
                self.log(t,p["asset"],"SKIP","Vypršel čas vstupu",p)
            elif (a==p["asset"] and t>=p["t"]+1000 and seq>p["id"] and r["received"]>p["received"]
                  and ("processed" not in p or r["received"]>=p["processed"]+1000)):
                s["pending"]=None
                self.buy(r)
            return
        if (t//DAY!=s["day"] or s["buys"]>=3 or t<s["next_buy"] or t%DAY>=DAY-65*MIN
                or not self.matches(self.metrics.get(a))):
            return
        current=evaluate(self.history[a])
        if not self.matches(current):
            return
        reason="Odraz a převaha kupujících" if self.pressure else "Odraz bez filtru převahy"
        self.request(r,current,reason)

    def request(self,r,current,reason,**context):
        a,t,seq=r["asset"],r["t"],r["id"]
        s=self.state
        s["pending"]=dict(t=t,asset=a,id=seq,received=r["received"])
        s["next_buy"]=t+MIN
        detail=dict(metrics=current,book=r,**context)
        if self.local_wait:
            s["pending"]["processed"]=self.processed
            detail["processed"]=self.processed
        if self.paired:
            detail.update(history=list(self.history[a]),gate=self.metrics[a])
        self.log(t,a,"SIGNAL",reason,detail)

    def position_limit(self):
        return LIMIT

    def buy(self,r):
        a,t=r["asset"],r["t"]
        s=self.state
        mid=(r["ask"]+r["bid"])/2
        fraction=self.position_limit()
        if not 0<=fraction<=LIMIT:
            raise ValueError("Invalid cash limit")
        budget=min(s["cash"]*fraction/BUY,.1*min(r["buyers"],r["sellers"]))
        qty,value=sweep(r["asks"],budget,True)
        if (budget<10 or value<budget-1e-8 or (r["ask"]-r["bid"])/mid>MAX_SPREAD
                or value/qty>mid*(1+MAX_IMPACT)):
            self.log(t,a,"SKIP","Spread nebo likvidita",r)
            return
        cost=value*BUY
        s.update(cash=s["cash"]-cost,buys=s["buys"]+1,
                 pos=dict(asset=a,qty=qty,cost=cost,price=value/qty,unit=cost/qty,entry=t,
                          deadline=min(t+60*MIN,(t//DAY+1)*DAY-5*MIN),last_id=r["id"],net=0.))
        self.log(t,a,"BUY","Potvrzený vstup",r,qty,cost)

    def sell(self,r,qty,amount):
        s=self.state
        pos=s["pos"]
        pnl=amount-pos["unit"]*qty
        s["cash"]+=amount
        pos.update(qty=pos["qty"]-qty,net=pos["net"]+pnl,last_id=r["id"])
        if pos["qty"]<1e-12:
            s.update(pos=None,exits=s["exits"]+1,wins=s["wins"]+int(pos["net"]>0),next_buy=r["t"]+30*MIN)
        self.log(r["t"],r["asset"],"SELL",pos["reason"],r,qty,amount,pnl)


class Forward:
    """Same event, same processing time and one durable commit across ledgers."""
    def __init__(self,db,*,local_wait=False):
        self.db=db
        self.main=Trial(db,paired=True,local_wait=local_wait)
        self.control=Trial(db,pressure=False,paired=True,local_wait=local_wait)
        self.flush()

    @property
    def ledgers(self):
        return (self.main,self.control)

    def flush(self):
        if any(trial.dirty for trial in self.ledgers):
            self.save()

    def save(self):
        for trial in self.ledgers:
            trial.write_state()
        self.db.commit()

    def apply(self,msg,now):
        try:
            for trial in self.ledgers:
                if msg["type"]=="gap":
                    trial.gap(msg.get("asset"),now,msg["reason"])
                elif msg["type"]=="book":
                    trial.tick(msg,now)
                else:
                    raise ValueError("Invalid stream message")
            self.flush()
        except Exception:
            self.db.rollback()
            raise


def valuation(trial,now):
    state=trial.state
    equity=state["cash"]
    pos=state["pos"]
    if pos:
        book=trial.latest.get(pos["asset"])
        if not book or now-book["t"]>5000:
            equity=None
        else:
            qty,value=sweep(book["bids"],pos["qty"],False)
            equity=equity+value*SELL if qty>=pos["qty"]-1e-12 else None
    return equity


def export(trial,file):
    trades=trial.db.execute(f"SELECT t,asset,action,reason,qty,amount,pnl FROM {trial.journal} WHERE action!='GAP' ORDER BY id")
    save_csv(file,"observed_utc asset action reason qty amount_usdt net_usdt observed_ms",
             ([utc(t),*row,t] for t,*row in trades))


def publish(trial,now,folder=OUT,control=None):
    folder.mkdir(exist_ok=True,parents=True)
    state=trial.state
    equity=valuation(trial,now)
    rows=[]
    for a in ASSETS:
        r=trial.latest.get(a)
        if not r:
            rows.append([a,None])
            continue
        hist=trial.history[a]
        rows.append([a,r["t"],r["bid"],r["ask"],hist[-1][2],hist[-1][0]-hist[0][0],
                     trial.metrics.get(a)])
    entries=trial.db.execute("SELECT t,asset,action,reason,qty,amount,pnl FROM journal ORDER BY id DESC LIMIT 25").fetchall()
    data=dict(account=state,equity=equity,markets=rows,events=entries,now=now,updates=trial.updates,gaps=trial.gaps)
    if trial.refreshes:
        data["refreshes"]=trial.refreshes
    if control:
        if trial.local_wait:
            data["localWait"]=True
        data["control"]=dict(account=control.state,equity=valuation(control,now))
        export(control,folder/"control.csv")
    template=(BASE/"ws_view.html").read_text(encoding="utf-8")
    atomic(folder/"paper.html",template.replace("__DATA__",json.dumps(data,allow_nan=False).replace("<",r"\u003c")))
    export(trial,folder/"trades.csv")
    return equity


def pump(source,messages):
    try:
        for line in source:
            messages.put(line)
    finally:
        messages.put(None)


def monitor(pair,seconds=None,*,stop_file="ws_paper.stop",report=None,flow=False):
    trial=pair.main
    if report is None:
        def report(now):
            return publish(trial,now,control=pair.control)
    node=shutil.which("node.exe") or str(Path(os.environ.get("ProgramFiles","C:/Program Files"))/"nodejs/node.exe")
    start=time.monotonic()
    messages=queue.Queue(maxsize=256)
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    proc=subprocess.Popen([node,str(BASE/"ws_feed.cjs"),*(["--flow"] if flow else [])],cwd=BASE,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",creationflags=flags)
    last=start
    report_at=log_at=0
    try:
        threading.Thread(target=pump,args=(proc.stdout,messages),daemon=True).start()
        while not (RUN/"paused").exists() and not (RUN/stop_file).exists():
            if seconds and time.monotonic()-start>=seconds:
                break
            try:
                line=messages.get(timeout=1)
            except queue.Empty:
                if time.monotonic()-last>90:
                    raise TimeoutError("WebSocket přestal odpovídat")
                line=""
            now=int(time.time()*1000)
            if line is None:
                raise RuntimeError("WebSocket byl ukončen")
            if line:
                last=time.monotonic()
                try:
                    msg=json.loads(line)
                except ValueError as exc:
                    raise RuntimeError(line[:200]) from exc
                pair.apply(msg,now)
            if now>=report_at:
                equity=report(now)
                report_at=now+10000
                if now>=log_at:
                    fresh=sum(now-r["t"]<=5000 for r in trial.latest.values())
                    swaps=sum(n for n,_ in trial.refreshes.values())
                    failures=sum(n for _,n in trial.refreshes.values())
                    print(utc(now),"UTC | účet",trial.number,"|",fresh,"/ 8 |",trial.updates,"snímků |",equity,
                          "USDT | obnovy",swaps,"| neúspěšné",failures,"| výpadky",trial.gaps,flush=True)
                    log_at=now+60000
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
        proc.stdout.close()
        if sys.exc_info()[0] is None:
            pair.save()
            report(int(time.time()*1000))


def main():
    if sys.argv[1:]==["stop"]:
        RUN.mkdir(parents=True,exist_ok=True)
        (RUN/"ws_paper.stop").touch()
        return
    if sys.argv[1:]!=["run"]:
        raise SystemExit("Spouštějte přes paper_runner.py ws_paper")
    DB.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(DB)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        monitor(Forward(db,local_wait=True))


if __name__=="__main__":
    main()
