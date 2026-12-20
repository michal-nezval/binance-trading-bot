"""Isolated observer. Read the local market archive, write only a simulated ledger."""
import os
if __name__=="__main__":
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
import argparse
from contextlib import closing
import json
import sqlite3
import time
from pathlib import Path
import numpy as np

from periodic27 import (ASSETS,STEP,OUT,ROOT,LIMIT,CAPITAL,BUFFER,STOP,costs,edge,decide,
                        NAMES,YEARS,atomic,digest,utc,lower_priority)
from periodic27_data import indicators,LOOKBACK,SOURCE
from paper_runner import single_instance

FEED = "file:data/reversal-v2.sqlite3?mode=ro"
STATE = ROOT/"paper.json"
STOP_FILE = ROOT/"stop"
PAUSE = Path("data/paper-runtime/paused")
BUY,SELL = costs(BUFFER)
MAX_AGE = 120000
WORDS = {"cash":"Zůstat v hotovosti","hold":"Držet","buy":"Nákup","sell":"Prodej"}
WHY = {"cost":"Odhad nestačí na náklady","edge":"Odhad přesáhl náklady",
       "risk":"Ochranný výstup","outlook":"Odhad klesl na nulu nebo níž",
       "alternative":"Jiná měna nabízí vyšší odhad i po nákladech na změnu"}


def snapshot(db,now):
    quotes = []
    for asset in ASSETS:
        row = db.execute("""SELECT t,bid,ask,bid_depth,ask_depth,capacity FROM tape
                            WHERE asset=? AND t<=? ORDER BY t DESC LIMIT 1""",(asset,now)).fetchone()
        if (row is None or now-row[0]>MAX_AGE or not np.isfinite(row).all() or
                not 0<row[1]<row[2] or min(row[3:])<0):
            raise ValueError("Chybí aktuální kniha pro "+asset)
        quotes.append(row)
    if max(q[0] for q in quotes)-min(q[0] for q in quotes)>15000:
        raise ValueError("Nesoučasné snímky knihy")
    return quotes


def history(db,boundary,now):
    if boundary%STEP or not boundary<=now<boundary+STEP:
        raise ValueError("Neplatná časová hranice")
    bars = np.empty((LOOKBACK,len(ASSETS),7))
    for a,symbol in enumerate(ASSETS):
        begin = boundary-LOOKBACK*STEP
        prices = list(db.execute("""SELECT t,o,h,l,c FROM quotes WHERE asset=? AND t>=? AND t<?
                                ORDER BY t""",(symbol,begin,boundary)))
        # A tape snapshot contains volume of the preceding, fully closed quarter.
        vols = list(db.execute("""SELECT DISTINCT t/? AS q,turnover,buy_ratio,trades FROM tape
                     WHERE asset=? AND t>=? AND t<=? ORDER BY q""",(STEP,symbol,begin+STEP,now)))
        if len(prices)!=LOOKBACK or len(vols)!=LOOKBACK:
            raise ValueError("Neúplná historie pro "+symbol)
        for i,((t,o,h,l,c),(q,v,b,n)) in enumerate(zip(prices,vols,strict=True)):
            if t!=begin+i*STEP or q*STEP!=t+STEP or (v and b is None):
                raise ValueError("Nesouhlasí čas ceny a objemu")
            bars[i,a] = (o,h,l,c,v,v*(b or 0.),n)
    return bars


def initial(now,version):
    return dict(start=now,version=version,cash=CAPITAL,pos=None,pending=None,last=None,
                actions=[],trades=[],skipped=0)


def settle(s,quotes,now):
    intent = s["pending"]
    if not intent:
        return
    a = intent["index"]
    t,bid,ask,depth,_,capacity = quotes[a]
    if now-intent["time"]>240000:
        s["pending"] = None
        s["skipped"]+=1
        return
    if t<intent["time"]+60000:
        return
    side = intent["action"]
    if side=="buy":
        if s["pos"] is not None:
            raise ValueError("Pozice je již otevřená")
        amount = min(s["cash"]*LIMIT,capacity*BUY)
        if amount<10*BUY or 2*(ask-bid)/(ask+bid)>.0008:
            s["skipped"]+=1
            s["pending"] = None
            return
        qty = amount/BUY/ask
        s["cash"]-=amount
        s["pos"] = dict(index=a,price=ask,qty=qty,cost=amount,time=t)
        pnl = None
    elif side=="sell":
        pos = s["pos"]
        if not pos or a!=pos["index"]:
            raise ValueError("Není co uzavřít")
        if pos["qty"]*bid>.10*depth:
            return
        amount = pos["qty"]*bid*SELL
        pnl = amount-pos["cost"]
        s["cash"]+=amount
        s["pos"] = None
    else:
        raise ValueError("Neznámý pokyn")
    s["trades"].append(dict(time=t,asset=ASSETS[a],side=side,amount=amount,pnl=pnl,
                            decision=intent["time"],price=ask if side=="buy" else bid))
    s["pending"] = None


def step(s,model,db,now):
    quotes = snapshot(db,now)
    settle(s,quotes,now)
    pos = s["pos"]
    held = pos["index"] if pos else None
    boundary = now//STEP*STEP
    s["equity"] = s["cash"]+(pos["qty"]*quotes[held][1]*SELL if pos else 0.)
    if s["last"]==boundary or s["pending"] or min(q[0] for q in quotes)<boundary:
        return
    bars = history(db,boundary,now)
    x = indicators(bars)[-1]
    scores = model.predict(x,num_threads=1)
    risk = bool(pos and bars[-1,held,3]<=pos["price"]*(1-STOP))
    spread = np.array([20000*(q[2]-q[1])/(q[1]+q[2]) for q in quotes])
    allowed = [bool(spread[i]<=8 and q[5]>=10) for i,q in enumerate(quotes)]
    # Charge the observed spread for each potential new position. Holding does not cross it.
    adjusted = scores-spread
    if held is not None:
        adjusted[held] = scores[held]
    action,a,why = decide(adjusted,held,risk,allowed=allowed)
    if action in ("buy","sell"):
        s["pending"] = dict(time=now,index=a,action=action)
    s["last"] = boundary
    s["actions"].append(dict(time=now,bar=boundary,action=action,asset=ASSETS[a] if a is not None else "",
                             reason=why,forecasts=scores.tolist(),eligible=allowed))
    s["latest"] = [dict(asset=sym,forecast=float(scores[i]),eligible=allowed[i],
                        spread_bp=20000*(q[2]-q[1])/(q[2]+q[1]),
                        depth_share=q[3]/(q[3]+q[4]) if q[3]+q[4] else None,
                        features=dict(zip(NAMES,x[i].tolist()))) for i,(sym,q) in enumerate(zip(ASSETS,quotes))]


def publish(s,now,status):
    lines = ["# Virtuální účet 27", "",f"Kontrola {utc(now)} UTC. {status}",
             "Samostatná simulace. Žádné skutečné pokyny na burze.", ""]
    if s["actions"]:
        r = s["actions"][-1]
        label = (WORDS[r['action']]+" "+r["asset"]).strip()
        lines += [f"Poslední rozhodnutí v {utc(r['time'])} UTC. **{label}**. {WHY[r['reason']]}.",
                  f"Hodnota při posledním ocenění {s['equity']:.2f} USDT. Provedené nákupy a prodeje celkem {len(s['trades'])}.",
                  f"Pozice {ASSETS[s['pos']['index']] if s['pos'] else 'žádná'}. Čeká na plnění {'ano' if s['pending'] else 'ne'}.",
                  "",f"Model odhaduje průměr pohybů za 1, 4, 12 a 24 hodin. Náklady na obě strany odhadujeme na {edge():.2f} bazického bodu plus spread. Kladný odhad sám o sobě nezaručuje zisk.",
                  "","| Měna | Odhad před náklady v bp | RSI | Podíl nákupů | Spread v bp | Likvidita dovolí nákup |",
                  "|---|---:|---:|---:|---:|---|"]
        for row in sorted(s["latest"],key=lambda x:-x["forecast"]):
            f = row["features"]
            lines.append(f"| {row['asset']} | {row['forecast']:+.2f} | {100*f['rsi14']:.1f} | {100*f['buy_share']:.1f} % | {row['spread_bp']:.3f} | {'ano' if row['eligible'] else 'ne'} |")
    atomic(OUT/"stav.md","\n".join(lines)+"\n")


def run(watch):
    import lightgbm as lgb
    lower_priority()
    model_path = OUT/f"model-{YEARS[-1]}.txt"
    meta = json.loads((OUT/"manifest.json").read_text())
    version = digest(model_path)
    if (version!=meta["weights"][str(YEARS[-1])] or meta["code"]!=SOURCE
            or meta["code_policy"]!=digest(Path("periodic27.py"))):
        raise ValueError("Model or policy mismatch")
    model = lgb.Booster(model_file=str(model_path))
    if model.feature_name()!=list(NAMES):
        raise ValueError("Feature mismatch")
    with single_instance(ROOT/"watch.lock") as locked:
        if not locked:
            raise RuntimeError("Account 27 is already running")
        s = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else initial(int(time.time()*1000),version)
        if s["version"]!=version:
            raise ValueError("Paper ledger belongs to a different model")
        while not (STOP_FILE.exists() or PAUSE.exists()):
            now = int(time.time()*1000)
            before = len(s["actions"]),len(s["trades"])
            try:
                with closing(sqlite3.connect(FEED,uri=True,timeout=2)) as db:
                    db.execute("BEGIN")
                    step(s,model,db,now)
                status = "Sledování je aktivní."
            except (sqlite3.Error,ValueError) as err:
                status = "Pozastaveno kvůli datům. "+str(err)
            atomic(STATE,json.dumps(s,allow_nan=False))
            publish(s,now,status)
            if not watch or before!=(len(s["actions"]),len(s["trades"])):
                print(utc(now),status,s["last"],len(s["trades"]),flush=True)
            if not watch:
                break
            time.sleep(20)
        else:
            publish(s,int(time.time()*1000),"Sledování bylo zastaveno.")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    run(parser.parse_args().watch)
