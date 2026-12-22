"""Prospective public observations of the fixed immediate control of study 104."""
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
from urllib.error import HTTPError
from market import RateLimit,utc
import observe105 as w
import settle105 as s
from observe105 import m,ROOT,OUT,START,DAY,STEP,MINUTE,OPEN,SLOTS,millis

STOP=ROOT/"stop"
PAUSE=m.BASE/"data/paper-runtime/paused"
STATUS=OUT/"status.json"


def last_observation(db,frozen):
    m.check(not db.execute("select 1 from observations where version!=? limit 1",(frozen,)).fetchone(),
            "Changed observer version")
    row=db.execute("select at,saved,shock,candidate from observations order by at desc limit 1").fetchone()
    if row:
        return dict(at=row[0],saved=row[1],shock=row[2],candidate=row[3],preview=False)


def report(db,now,latest,error,clearing,frozen,active=True):
    full,elapsed=divmod(max(0,now-START),DAY)
    expected=full*SLOTS+min(SLOTS,max(0,(elapsed-OPEN-MINUTE)//STEP+1))
    records,candidates,closed=db.execute(
        "select count(*),count(nullif(candidate,'')),count(case when at<=? then 1 end) from observations",
        (now-MINUTE,)).fetchone()
    days=s.history(db,frozen)
    last=days[-1] if days else {}
    accounts=last.get("accounts",{})
    normal=accounts.get("normal",{})
    trades=sum(bool(day["accounts"]["normal"]["trade"]) for day in days)
    state=dict(active=active,updated=now,preview=now<START,version=frozen,begin=START,recorded=records,
               candidates=candidates,gaps=max(0,expected-closed),last=latest,error=error,
               settlement=clearing,settled_days=len(days),pending_days=full-len(days),
               revisions=sum(len(d["changes"]) for d in days),trades=trades,
               equity=normal.get("cash",s.INITIAL),btc=last.get("btc"),ticket=last.get("ticket"),
               halt=normal.get("halt",""))
    label="Zkušební provoz" if now<START else "Sledování propadů"
    if not active:
        label="Zastaveno"
    lines=["# Virtuální účet 105 · Binance USDC","",f"**{label}** · poslední kontrola {utc(now)} UTC.",
           "Pevné pravidlo pro nákup po propadu. Pouze simulace. Měření od 22. prosince 2026.",
           "Časy jsou v UTC. Pokud je přehled starší než dvě minuty, zkontrolujte běh úlohy.","",
           f"Včasných záznamů {records}, návrhů na nákup {candidates}, chybějících záznamů {state['gaps']}.",
           f"Vyúčtováno dní {len(days)}, čeká {state['pending_days']}. Rozdíly v datech {state['revisions']}.",
           f"Počet dní s vyplněným obchodem {trades}. První hodnocení nejdříve po 30 takových dnech.",
           "Po vynechané kontrole se další nákupy do konce dne přeskočí.",""]
    if latest:
        title="Zkouška bez zápisu" if latest["preview"] else "Poslední uložené rozhodnutí"
        lines.extend([f"## {title} · {utc(latest['at'])}",""])
        if latest["candidate"]:
            lines.append("Návrh na nákup "+latest["candidate"]+"/USDC.")
        elif latest["shock"]:
            lines.append("Propad "+latest["shock"]+"/USDC bez návrhu na nákup.")
        else:
            lines.append("Bez společného propadu.")
    for warning in (error,clearing,state["halt"]):
        if warning:
            lines.extend(["",str(warning)])
    if days:
        lines.extend(["",f"## Vyúčtováno do {utc(last['day'])[:10]}","","| Varianta | Hodnota v USDC | Výnos |","|---|---:|---:|"])
        for name,value in [("Běžná",normal["cash"]),("Zpoždění",accounts["late"]["cash"]),
                           ("Nižší likvidita",accounts["thin"]["cash"]),("BTC za 125 USDC",last["ticket"]),
                           ("BTC za celý účet",last["btc"]),("Hotovost",s.INITIAL)]:
            lines.append(f"| {name} | {value:,.2f} | {100*(value/s.INITIAL-1):+.3f} % |")
    else:
        lines.extend(["","Výchozí stav je 10 000 USDC. Vyúčtování vzniká až po zveřejnění denního archivu."])
    lines.extend(["","[Denní výsledky](days.csv) · [Obchody](trades.csv) · [Pevné pravidlo](frozen.json)"])
    m.atomic(OUT/"stav.md","\n".join(lines)+"\n")
    m.atomic(STATUS,json.dumps(state,allow_nan=False,indent=2))
    return state


def loop(watch):
    m.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(ROOT/"observer.lock") as locked:
        if not locked:
            return
        frozen = w.version()
        with closing(w.database()) as db,ThreadPoolExecutor(1) as pool:
            latest = last_observation(db,frozen)
            error = clearing = ""
            job = None
            next_try = next_day = publish = 0
            while not STOP.exists() and not PAUSE.exists():
                now = millis()
                initial_preview=latest is None and now<START and 5000<=now%STEP<STEP-15000
                if now>=next_try and (initial_preview or w.due(now,latest["at"] if latest else None)):
                    try:
                        latest = w.observe(db,frozen) or latest
                        error = ""
                        next_try = millis()+5000
                    except RateLimit as exc:
                        next_try = millis()+exc.seconds*1000
                        error = str(exc)
                    except Exception as exc:
                        next_try = millis()+10000
                        error = str(exc)
                        m.atomic(ROOT/"observation-error.log",traceback.format_exc())
                    publish = 0
                if job is None and now>=next_day:
                    job = pool.submit(s.settle,now,frozen)
                if job is not None and (not watch or job.done()):
                    try:
                        result = job.result()
                        clearing = ""
                        next_day = millis()+60000 if result else (now//DAY+1)*DAY+120000
                    except Exception as exc:
                        next_day = millis()+3600000
                        if isinstance(exc,HTTPError) and exc.code==404:
                            clearing = "Čeká se na zveřejnění denního souboru Binance."
                        else:
                            clearing = "Vyúčtování se zopakuje za hodinu. "+str(exc)
                        m.atomic(ROOT/"settlement-error.log",traceback.format_exc())
                    job = None
                    publish = 0
                if now>=publish:
                    report(db,millis(),latest,error,clearing,frozen,watch)
                    publish = millis()+30000
                if not watch:
                    print(STATUS.read_text(encoding="utf8"),flush=True)
                    return
                time.sleep(1)
            report(db,millis(),latest,error,clearing,frozen,False)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--freeze",action="store_true")
    args=parser.parse_args()
    if args.freeze:
        print(w.version(create=True))
    else:
        try:
            loop(args.watch)
        except Exception:
            if ROOT.exists():
                m.atomic(ROOT/"startup-error.log",traceback.format_exc())
            raise
