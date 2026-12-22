"""Isolated observer of the frozen entry model. Public prices and local paper accounts only."""
import argparse
from contextlib import closing
import json
import time
import traceback
from market import RateLimit
import observe160 as o
import settle160 as settle
from observe160 import ctx,m,w,ROOT,OUT,START,MINUTE,STEP,utc,LOAD


def missing(now,proposals,items):
    m.check(set(items)<=set(proposals),"Orphan prediction")
    return sum(at+MINUTE<=now and at not in items for at in proposals)


def report(source,db,version_id,frozen,now,summary,ready,error,active):
    proposals={at:k for at,k in source.execute("select at,candidate from observations where candidate!=''")}
    items={}
    for at,text,sha in db.execute("select at,payload,sha from screen order by at"):
        row=json.loads(text)
        m.check(o.digest(row)==sha and row["version"]==version_id and row["asset"]==proposals.get(at)
                and at==row["at"]<=row["saved"]<at+MINUTE,"Invalid decision")
        items[at]=row
    gaps=missing(now,proposals,items)
    taken=sum(v["take"] for v in items.values())
    live=LOAD(w.OUT/"status.json")
    m.check(live["version"]==frozen,"Unexpected observer")
    source_ok=live["active"] and now-live["updated"]<120000
    state=dict(version=version_id,updated=now,active=active,preview=now<START,ready=ready,source_ok=source_ok,
               proposed=len(proposals),timely=len(items),missed=gaps,accepted=taken,error=error,**summary)
    label="Zkouška před měřením" if now<START else "Sledování návrhů"
    if not active:
        label="Zastaveno"
    lines=["# Virtuální účet 160 · výběr nákupů", "",f"**{label}** · poslední kontrola {utc(now)} UTC.",
        "", "Pouze simulace. Měření od 22. 12. 2026. Účet 105 vybírá měnu na USDC. Model sleduje trh USDT.",
        "",f"Návrhů {len(proposals)}, včasných rozhodnutí {len(items)}, přijato {taken}, odmítnuto {len(items)-taken}, zmeškáno {gaps}.",
        f"Vyúčtováno dní {summary['settled']}. Úplné dny s včasným odhadem a kontrolním nákupem **{summary['clean']} / 30**.",
        "Simulace prodejů se provede po zveřejnění denního archivu. Každá varianta začíná s 10 000 USDC."]
    if not source_ok:
        lines.extend(["","**Sběrač 105 nemá čerstvý stav.**"])
    if not ready:
        lines.extend(["","**Chybí aktuální týdenní historie.**"])
    if error:
        lines.extend(["",error])
    lines.extend(["","| Výběr | Nákupy | Výsledek v USDC | Max. propad | Zastavení |","|---|---:|---:|---:|---|"])
    labels=dict(all="Všechny návrhy 105",timely="Jen včas posouzené",filtered="Přijaté modelem")
    for sc,txt in (("normal","běžně"),("combined_stress","v zátěži")):
        for name,title in labels.items():
            r=summary["accounts"][name+"_"+sc]
            lines.append(f"| {title}, {txt} | {r['fills']} | {r['net']:+.2f} | {r['dd']:.3f} % | {r['halt']} |")
    lines.extend(["","[Rozhodnutí](decisions.csv) · [Dny](days.csv) · [Obchody](trades.csv) · [Metodika](../../USDC160.md)"])
    m.save_csv(OUT/"decisions.csv","at_utc asset saved_ms probability_hour value take sha",[
        (utc(at),r["asset"],r["saved"]-at,r["probability"],r["value"],int(r["take"]),o.digest(r)) for at,r in items.items()])
    m.atomic(OUT/"stav.md","\n".join(lines)+"\n")
    m.atomic(OUT/"status.json",json.dumps(state,indent=2,allow_nan=False))


def watch(source,db,run):
    version_id,frozen=o.version()
    model=LOAD(o.MODEL)["models"]["regime"]
    cached=ctx.read()[0] if ctx.CACHE.exists() else 0
    history=settle.settle(source,db,model,version_id,frozen,w.millis())
    settle.export(history)
    summary=settle.summary(history)
    update=retry=maintenance=verify=0
    error=""
    while not ctx.PAUSE.exists() and not ctx.STOP.exists():
        now=w.millis()
        if now>=verify:
            m.check(o.version()==(version_id,frozen),"Version changed")
            m.check(sum(p.stat().st_size for p in ROOT.iterdir() if p.is_file())<980000000,"Storage ceiling")
            verify=now+STEP
        if now>=retry:
            try:
                # Reserve the first minute of each slot for a possible signal.
                if MINUTE+5000<=now%STEP<2*MINUTE and now>=maintenance:
                    if now-cached>=ctx.PERIOD:
                        cached=ctx.prime()
                    history=settle.settle(source,db,model,version_id,frozen,w.millis())
                    settle.export(history)
                    summary=settle.summary(history)
                    maintenance=now+3*STEP-1000
                    error=""
                elif o.observe(source,db,model,version_id,frozen,now):
                    update=0
                    error=""
            except Exception as exc:
                retry=w.millis()+(exc.seconds*1000 if isinstance(exc,RateLimit) else 10000)
                error=f"{type(exc).__name__} {exc}"
                m.atomic(ROOT/"error.log",traceback.format_exc())
                update=0
        now=w.millis()
        if now>=update:
            report(source,db,version_id,frozen,now,summary,0<=now-cached<1000*MINUTE,error,True)
            update=now+30000
        if not run:
            return
        time.sleep(1)
    report(source,db,version_id,frozen,w.millis(),summary,False,error,False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    m.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    if args.freeze:
        print(o.version(True))
        return
    if ctx.PAUSE.exists() or ctx.STOP.exists():
        return
    with m.single_instance(ROOT/"watch.lock") as locked:
        if not locked:
            return
        try:
            with closing(o.upstream()) as source,closing(o.database()) as db:
                watch(source,db,args.watch)
        except Exception as exc:
            m.atomic(ROOT/"startup.log",traceback.format_exc())
            state=dict(updated=w.millis(),active=False,error=f"{type(exc).__name__} {exc}")
            m.atomic(OUT/"status.json",json.dumps(state,indent=2))
            m.atomic(OUT/"stav.md",f"# Měření 160 přerušeno\n\n{utc(state['updated'])} UTC\n\n{state['error']}\n")
            raise


if __name__=="__main__":
    main()
