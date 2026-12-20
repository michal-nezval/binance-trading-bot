# Kontrola závislosti účtu 11 na třech dnech

Dne 20. 12. 2026 proběhlo přehrání již uložených [pokynů](../../reports/strength/orders.csv) pro hlavní koš a filtr `both`. Začíná s 10 000 virtuálními USDT k 1. 1. 2025, končí po 30. 11. 2026. Vstupy zůstaly pevné. Kód využívá původní [minutový](../../risk_replay.py) a [sekundový simulátor](../../second_replay.py). Ověřuje soulad časových řad a reprodukuje [minutový souhrn](../../reports/strength/summary.csv) i [sekundové řádky side/strict/recent](../../reports/strength/seconds.csv). Nepřepočítává samotnou tvorbu signálů z cen a nevytváří nezávislé nové tržní období.

Každý scénář prochází vlastním výběrem tří nejlepších dní podle procentního výnosu celého účtu. Po jejich úplném vynechání se znovu spočítá disponibilní kapitál, omezení velikosti po ztrátě a plnění. Jde o zpětnou kontrolu citlivosti. Předem tyto dny znát nelze. Varianta 0.0125 sníží součet plánovaných vah v každé dávce nejvýše na 1,25 % poměrným krácením před následnými omezeními. Ponechává souběh měn i původní výstupy. Shodný horní limit s účty 26 a 27 tak nezajišťuje shodnou dobu expozice, rozdělení rizika ani obrat. Poplatky a minimální velikost se řídí stávajícím simulátorem. Test nezohledňuje historické změny filtrů burzy.

## Reprodukce z kořene projektu v prostředí Python s knihovnou NumPy

```python
import csv,math,seconds
from exits import MARKETS, Order, Exit
from technical_test import minute_bars
from second_replay import Trial,simulate
from market import stamp,utc
from collections import defaultdict
from datetime import datetime,timezone
from risk_replay import replay
orders=defaultdict(list)
trends={}
for r in csv.DictReader(open("reports/strength/orders.csv")):
    if (r["basket"],r["rule"]) != ("main","both") or r["planned_utc"]<"2025": continue
    t=int(datetime.strptime(r["planned_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp()*1000)
    o=Order(r["pair"],t,*[float(r[k]) for k in ("open","capacity","weight")])
    bars=minute_bars(o)
    ticks=seconds.load(o)
    seconds.reconcile(ticks,bars)
    orders[t].append((o,bars,ticks))
    if int(r["trend"]):trends[t]=Exit("day",hold=1440,lead=30)
book=sorted(orders.items())
print(len(book),sum(len(b) for _,b in book),max(sum(o.weight for o,b,s in ba) for t,ba in book))
from dataclasses import replace
source=book
for cap in (None,0.0125):
    book=[]
    for t,ba in source:
        ratio=1. if cap is None else min(1.,cap/math.fsum(o.weight for o,b,s in ba))
        book.append((t,[(replace(o,weight=o.weight*ratio),b,s) for o,b,s in ba]))
    for market in MARKETS:
        for method in ["second","minute"]:
            if market.label=="late" and method=="second": continue
            def run(book):
                if method=="second": return simulate(book,trends,Trial(10,60,True,True),market,cooldown=True)[:2]
                return replay([(t,[(o,b) for o,b,s in ba]) for t,ba in book],trends,"stopped",market,stamp("2025-01-01"),stamp("2026-12-01"),reversal=Exit("time",lead=30))[:2]
            stats,days=run(book)
            top=sorted(days,key=days.get,reverse=True)[:3]
            red=run([(t,ba) for t,ba in book if utc(t)[:10] not in top])[0]
            ix=[0,1,2,3,4] if method=="second" else [0,2,4,5,6]
            print(cap,market.label,method,[round(stats[i],7) for i in ix],top,round(red[ix[1]],7),round(math.prod(1+x for d,x in days.items() if d.startswith('2026'))-1,7))
```

## Výstup

První řádek udává počet dní, pokynů a maximální součet plánovaných vah. Další řádky obsahují strop (None ponechává původní nastavení), scénář, model vstupu a pětici údajů v hranatých závorkách. Postupně jde o počet obchodů, čistý kumulativní výnos, maximální propad, výnos při vynulování tří dnů bez změny dalších rozhodnutí a počet nedokončených obchodů. Za daty těchto dnů následuje nový kumulativní výnos po úplném přehrání bez nich a samostatný výnos roku 2026 do listopadu v běhu se všemi dny. Čísla výnosů a propadů jsou desetinné podíly.

```text
44 84 0.6
None normal second [84, 0.2103779, 0.0538005, 0.0269294, 0] ['2025-10-10', '2026-02-06', '2025-05-10'] 0.0272695 0.0301541
None normal minute [84, 0.2486125, 0.0569154, 0.0487852, 0] ['2025-10-10', '2026-02-06', '2025-04-07'] 0.0479887 0.0286572
None thin second [83, 0.1613834, 0.0507541, -0.0026874, 0] ['2025-10-10', '2026-02-06', '2025-04-07'] -0.0020765 0.017742
None thin minute [83, 0.1875111, 0.0568543, 0.0022197, 0] ['2025-10-10', '2026-02-06', '2025-04-07'] -0.0002714 0.01782
None late minute [84, 0.2227721, 0.0565204, 0.0439182, 0] ['2025-10-10', '2026-02-06', '2025-05-10'] 0.0439732 0.0259469
0.0125 normal second [84, 0.0060561, 0.0025129, 0.0014478, 0] ['2025-10-10', '2025-07-17', '2025-04-07'] 0.0014509 0.0004395
0.0125 normal minute [84, 0.0061423, 0.0024822, 0.001126, 0] ['2025-10-10', '2025-07-17', '2025-04-07'] 0.0011258 0.0004528
0.0125 thin second [83, 0.0037612, 0.0026698, -0.0005299, 0] ['2025-10-10', '2025-07-17', '2025-04-07'] -0.0005301 -0.0005035
0.0125 thin minute [83, 0.0045492, 0.0026243, -0.0003322, 0] ['2025-10-10', '2025-07-17', '2025-04-07'] -0.0003322 -0.0001307
0.0125 late minute [84, 0.005409, 0.0024334, 0.0009155, 0] ['2025-10-10', '2025-07-17', '2025-04-07'] 0.0009155 0.0004548
```
