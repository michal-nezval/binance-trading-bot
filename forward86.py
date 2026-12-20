"""Scheduled public-data observer with a separate delayed, historical fill ledger."""
import os
if __name__=="__main__":
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k] = "1"
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
import time
import traceback
from pathlib import Path
from urllib.error import HTTPError
from market import RateLimit
from paper_runner import single_instance
from intraday40 import lower_priority
from observe86 import (OUT,ROOT,START,FROZEN,ASSETS,STEP,DAY,LAST,MINUTE,utc,load,database,
                       observe,atomic,server_time)
from settle86 import settle,history,INITIAL

STOP = ROOT/"stop"
PAUSE = Path("data/paper-runtime/paused")
STATUS = OUT/"status.json"


def millis():
    return int(time.time()*1000)


def report(db,now,latest,error,clearing,active=True):
    preview = now<START
    records,candidates = db.execute("select count(*),coalesce(sum(candidate!=''),0) from decisions").fetchone()
    full,elapsed = divmod(max(now-START,0),DAY)
    due = full*LAST+min(LAST,max(0,(elapsed-MINUTE)//STEP+1))
    closed = db.execute("select count(*) from decisions where at<=?",(now-MINUTE,)).fetchone()[0]
    days = history()
    accounts = days[-1]["accounts"] if days else {}
    normal = accounts.get("normal",{})
    last = days[-1] if days else {}
    completed = sum(len(r["accounts"]["normal"]["trades"]) for r in days)
    state = dict(active=active,updated=now,preview=preview,version=FROZEN,begin=START,recorded=records,
                 candidates=int(candidates),gaps=max(0,due-closed),last=latest,error=error,
                 settlement=clearing,settled_days=len(days),pending_days=full-len(days),
                 revisions=sum(d["mismatch"] for d in days),trades=completed,
                 equity=normal.get("cash",INITIAL),btc=last.get("btc_value"),halt=normal.get("halt",""))
    label = "Příprava před začátkem měření" if preview else "Sledování návrhů"
    if not active:
        label = "Zastaveno"
    lines = ["# Virtuální účet 86 · Binance USDC","",f"**{label}** · poslední kontrola {utc(now)} UTC.",
             "Pouze simulace. Měření od 21. prosince 2026 00:00 UTC. Časy jsou v UTC.",
             "Pokud je kontrola starší než dvě minuty, ověřte běh úlohy.","",
             f"Včasných záznamů {records}, návrhů na nákup {candidates}, chybějících záznamů {state['gaps']}.",
             f"Vyúčtováno dní {len(days)}, čeká {state['pending_days']}. Rozdíly při ověření dat {state['revisions']}.",
             "Vyúčtování vzniká až po zveřejnění denních dat. Otevřená pozice může zabránit dalším nákupům.",""]
    if error:
        lines += ["**Problém se sledováním**  ",error,""]
    if clearing:
        lines += [clearing,""]
    if state["halt"]:
        lines += ["**Rizikový limit zastavil vstupy.** "+state["halt"],""]
    if latest:
        title = "Zkušební výpočet" if latest["preview"] else "Poslední uložené rozhodnutí"
        lines += [f"## {title} · {utc(latest['at'])}","",
                  ("Návrh na nákup "+latest["candidate"]+"/USDC." if latest["candidate"] else "Žádný návrh na nákup."),
                  "Hranice pro návrh je čistý odhad nad 0,30 % plánované částky.","",
                  "| Měna | Čistý odhad |","|---|---:|"]
        for a,v in sorted(zip(ASSETS,latest["scores"]),key=lambda x:-x[1]):
            lines.append(f"| {a} | {v/100:+.3f} % |")
    lines += ["","## Uzavřené dny","",f"Počáteční účet 10 000 USDC. Dokončené obchody v běžném scénáři {completed}."]
    if days:
        lines += [f"Stav do {utc(last['day'])[:10]} včetně.","",
                  "| Varianta | Hodnota v USDC | Výnos |","|---|---:|---:|"]
        for name,value in [("Běžná",normal["cash"]),("Zpoždění",accounts["late"]["cash"]),
                           ("Nižší likvidita",accounts["thin"]["cash"]),("Držení BTC",last["btc_value"]),
                           ("Hotovost",INITIAL)]:
            lines.append(f"| {name} | {value:,.2f} | {100*(value/INITIAL-1):+.3f} % |")
    else:
        lines += ["Dosud není vyúčtovaný žádný den."]
    lines += ["","[Denní výsledky](days.csv) · [Vyúčtované obchody](trades.csv) · [Pevný model](frozen.json)"]
    atomic(OUT/"stav.md","\n".join(lines)+"\n")
    atomic(STATUS,json.dumps(state,allow_nan=False,indent=2))


def last_observation(db):
    row = db.execute("select at,saved,scores,candidate,features from decisions order by at desc limit 1").fetchone()
    if row:
        return dict(at=row[0],saved=row[1],scores=json.loads(row[2]),candidate=row[3],features=row[4],
                    version=FROZEN,preview=False)


def due(now,last):
    at = now//STEP*STEP
    return (at%DAY//STEP<LAST and (not last or last["at"]!=at) and
            at+4000<=now and (now<START or now<at+MINUTE-1000))


def loop(watch):
    lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    with single_instance(ROOT/"observer.lock") as locked:
        if not locked:
            return
        models = load()
        with closing(database()) as db,ThreadPoolExecutor(1) as pool:
            latest = last_observation(db)
            error = clearing = ""
            cache = {}
            job = None
            next_try = next_day = publish = 0
            while not STOP.exists() and not PAUSE.exists():
                now = millis()
                if now>=next_try and due(now,latest):
                    try:
                        latest = observe(db,models,cache) or latest
                        error = ""
                        next_try = millis()+5000
                    except RateLimit as exc:
                        next_try = millis()+exc.seconds*1000
                        error = str(exc)
                    except Exception as exc:
                        next_try = millis()+10000
                        error = str(exc)
                        atomic(ROOT/"observation-error.log",traceback.format_exc())
                    publish = 0
                if job is None and now>=next_day:
                    job = pool.submit(settle,now,models)
                if job is not None and (not watch or job.done()):
                    try:
                        result = job.result()
                        clearing = ""
                        next_day = millis()+60000 if result!="current" else (now//DAY+1)*DAY+120000
                    except Exception as exc:
                        next_day = millis()+3600000
                        if isinstance(exc,HTTPError) and exc.code==404:
                            clearing = "Čeká se na zveřejnění denního souboru Binance."
                        else:
                            clearing = "Vyúčtování se zopakuje za hodinu. "+str(exc)
                        atomic(ROOT/"settlement-error.log",traceback.format_exc())
                    job = None
                    publish = 0
                if now>=publish:
                    report(db,millis(),latest,error,clearing,watch)
                    publish = millis()+30000
                if not watch:
                    print(STATUS.read_text(encoding="utf8"),flush=True)
                    return
                time.sleep(1)
            report(db,millis(),latest,error,clearing,False)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    try:
        loop(parser.parse_args().watch)
    except Exception:
        if ROOT.exists():
            atomic(ROOT/"startup-error.log",traceback.format_exc())
        raise
