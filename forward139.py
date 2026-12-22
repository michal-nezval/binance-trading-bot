"""One local refresh, without downloads or writes to observer 105."""
import argparse
from contextlib import closing
import json
import sqlite3
import shadow139 as s
from shadow139 import w,m,upstream,ROOT,OUT,START,DAY,utc,INITIAL,MAIN

STOP=ROOT/"stop"
PAUSE=m.BASE/"data/paper-runtime/paused"


def refresh(db,ledger,version,frozen,now,models):
    ledger.execute("create table if not exists days(day integer primary key, payload text not null, sha text not null)")
    past=ledger.execute("select day,payload,sha from days order by day").fetchall()
    db.execute("begin")
    sources=upstream.history(db,frozen)
    m.check(len(past)<=len(sources)<=max(0,(now-START)//DAY),"Missing or premature settlement")
    # Release the observer read lock before opening archives or replaying fills.
    observations=[[] for _ in sources]
    for row in db.execute("select * from observations where at>=? and at<? order by at",
                          (START,START+len(sources)*DAY)):
        observations[(row[0]-START)//DAY].append(row)
    db.commit()
    history=[]
    previous=version
    for i,source in enumerate(sources):
        day=source["day"]
        rows=observations[i]
        header=dict(day=day,previous=previous,source=s.digest([source,rows]))
        if i<len(past):
            when,payload,sha=past[i]
            item=json.loads(payload)
            m.check(when==day and s.digest(item)==sha and all(item[k]==v for k,v in header.items()),
                    "Historical record changed "+utc(day))
        else:
            prior=history[-1]["accounts"] if history else {}
            states=s.settle(source,rows,frozen,prior,models)
            item=dict(**header,accounts=states,gaps=len(source["gaps"]),changes=len(source["changes"]),
                      btc=source["btc"],selected=source["selected"])
            sha=s.digest(item)
            with ledger:
                ledger.execute("insert into days values(?,?,?)",(day,json.dumps(item,allow_nan=False),sha))
        previous=sha
        history.append(item)
    return history


def summarize(history):
    states=history[-1]["accounts"] if history else {}
    clean=sum(1 for day in history if not day["gaps"] and not day["changes"]
              and all(day["accounts"][f"500_{name}_normal"]["trade"] for name in ("hour","ten","learned")))
    results={}
    for label in s.CASES:
        a=states.get(label,{})
        net=[day["accounts"][label]["net"] for day in history]
        results[label]=dict(cash=a.get("cash",INITIAL),drawdown=a.get("drawdown",0.),halt=a.get("halt",""),
            fills=sum(bool(d["accounts"][label]["trade"]) for d in history),
            net_without_top3=sum(sorted(net,reverse=True)[3:]) if len(net)>3 else None)
    return clean,results


def export(history,now,version,source):
    clean,results=summarize(history)
    days,trades=[],[]
    for item in history:
        for label,res in item["accounts"].items():
            date=utc(item["day"])[:10]
            days.append([date,label,item["gaps"],item["changes"],res["submitted"],int(bool(res["trade"])),
                         res["net"],res["cash"],100*res["drawdown"],res["halt"]])
            if res["trade"]:
                trades.append([date,label,*(res["trade"][k] for k in s.FIELDS)])
    m.save_csv(OUT/"days.csv","date account gaps revisions submitted fills net cash drawdown_pct halt",days)
    m.save_csv(OUT/"trades.csv","date account "+" ".join(s.FIELDS),trades)
    pending=max(0,(now-START)//DAY-len(history))
    btc=history[-1]["btc"] if history else None
    status=dict(version=version,updated=now,preview=now<START,source_updated=source["updated"],
                recorded=source["recorded"],candidates=source["candidates"],gaps=source["gaps"],
                revisions=source["revisions"],settled=len(history),pending=pending,
                clean=clean,accounts=results,btc=btc,error="")
    label="Zkouška před začátkem měření" if now<START else "Srovnání od 22. 12. 2026"
    lines=["# Virtuální prodeje 139", "",f"**{label}** · {utc(now)} UTC",
           "","Účet 105 zaznamenává nákupní signály předem. Prodeje simulujeme zpětně po zveřejnění denního archivu.",
           "",f"Účet 105 má {source['recorded']} kontrol a {source['candidates']} návrhů na nákup. "
           f"Vynechaných kontrol je {source['gaps']}, rozdílů proti archivu {source['revisions']}.",
           f"Vyhodnoceno dní {len(history)}, na archiv čeká {pending}.",
           f"Úplné dny se společným nákupem pro první posouzení **{clean} / 30**. Ruční kontrola je nutná."]
    if not source["active"] or now-source["updated"]>120000:
        lines.extend(["","**Sběrač 105 je vypnutý nebo nemá čerstvý stav.**"])
    for msg in (source["error"],source["settlement"]):
        if msg:
            lines.extend(["",str(msg)])
    if history:
        lines.extend(["",f"Do {utc(history[-1]['day'])[:10]} by držení BTC za 500 USDC změnilo účet "
                         f"o {500*(btc/INITIAL-1):+.2f} USDC, za celý účet o {btc-INITIAL:+.2f} USDC."])
    lines.extend(["","Výchozí kapitál každé varianty je 10 000 USDC.",
        "","| Varianta | Nákupy | Čistý výsledek v USDC | Max. propad | Zastavení |","|---|---:|---:|---:|---|"])
    for label,res in results.items():
        lines.append(f"| {label} | {res['fills']} | {res['cash']-INITIAL:+.2f} | {100*res['drawdown']:.3f} % | {res['halt']} |")
    lines.extend(["","[Metodika](../../USDC139.md) · [Dny](days.csv) · [Obchody](trades.csv) · [Účet 105](../forward105/stav.md)"])
    m.atomic(OUT/"stav.md","\n".join(lines)+"\n")
    m.atomic(OUT/"status.json",json.dumps(status,allow_nan=False,indent=2))


def run(create):
    if STOP.exists() or PAUSE.exists():
        return
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(ROOT/"refresh.lock") as locked:
        if not locked:
            return
        try:
            version,frozen=s.version(create)
            models=json.loads(s.FIT.read_text())["models"]
            uri=(w.ROOT/"decisions.sqlite3").resolve().as_uri()+"?mode=ro"
            with closing(sqlite3.connect(uri,uri=True,timeout=10)) as db, closing(sqlite3.connect(ROOT/"daily.sqlite3")) as ledger:
                history=refresh(db,ledger,version,frozen,w.millis(),models)
            source=json.loads((w.OUT/"status.json").read_text(encoding="utf-8"))
            m.check(source["version"]==frozen,"Unexpected observer")
            export(history,w.millis(),version,source)
        except Exception as exc:
            err=dict(updated=w.millis(),error=f"{type(exc).__name__} {exc}")
            m.atomic(OUT/"status.json",json.dumps(err,indent=2))
            m.atomic(OUT/"stav.md",f"# Vyhodnocení 139 přerušeno\n\n{utc(err['updated'])} UTC\n\n{err['error']}\n")
            raise


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",action="store_true")
    run(parser.parse_args().freeze)
