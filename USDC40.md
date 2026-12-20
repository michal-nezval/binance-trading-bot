# USDC · Obchody během dne a náklady

20. prosince 2026 · Binance Spot · pouze historické simulace

**Žádná z variant 39 a 40 nesplnila podmínky nasazení.** Pokus 40 opět obchoduje v roce 2026, ale od ledna do listopadu prodělal i před odečtením nákladů. Žádný běžící obchodní účet jsme nezměnili.

## Archiv

V týdnu od 1. do 7. listopadu 2026 dorazilo všech 1 512 souborů pro osm párů. Kontrolou prošlo všech 56 denních archivů jednotlivých obchodů, 56 agregovaných archivů a 56 kontrol první hodiny. U knihy prošlo 1 303 z 1 344 hodin párů (96,95 %). Ve 32 souborech byly dva snímky v jedné hodině, z toho dvakrát s porušením časového pořadí. Dalších devět souborů nevyhovělo kontrole platnosti. Týden jako celek má omezené pokrytí. K dispozici je [80 souvislých úseků](reports/learning32/sources/2026-11-01/segments.csv).

Za týden přibylo na datech této sedmidenní sady 1,614 GB. Při shodné průměrné velikosti by 540 dní zabralo 124,53 GB. [Přehled archivu](reports/learning32/sources/archive.html) přepočítává odhad z celých dní včetně vyřazených souborů, vynechává neúplné a přednostně stažené hodiny mimo kompletní dny. Při vyšší aktivitě trhu se odhad může zvýšit. Ponecháváme 43,15 GB USDT, jeho fronta zůstává pozastavená. Po zvýšení celkového rozpočtu na 400 GB je limit USDC 306,85 GB. Dalších 50 GB je vyhrazeno na ostatní data, přípravu tréninku a režii. Sběr hlídá i 40 GB volného místa na disku.

## Pokus 39 · Více příkladů pro původní filtr

[Plán](plan39.json) · [Trénovací měsíce](reports/broad39/fit.csv) · [Výsledky](reports/broad39/simulation.csv)

Zachovali jsme podmínku pro nákup i původní prodej z [pokusu 38](USDC38.md). Pro výuku zařazujeme nejlepší příležitost s kladným skóre každých 15 minut, i kdyby nepřekonala náklady. Každý den má stejnou váhu. Trénink pro listopad 2026 se rozšířil z 241 příkladů za 14 dní na 30 606 za 351 dní. Ve všech jedenácti měsících 2026 vyšel koeficient pro úpravu skóre po omezení na interval od nuly do jedné nulový. Filtr nepovolil nákup.

Základní výsledek na USDC byl +35,68 za 58 obchodů za leden 2025 až listopad 2026. Všechny nákupy proběhly v roce 2025 a 26 pozic přešlo přes půlnoc. Nové přehrání bez tří nejlepších dní skončilo na −38,68. S vyššími náklady vyšlo −48,68.

## Pokus 40 · Učení přímo na USDC

[Plán](plan40.json) · [Měsíční modely](reports/intraday40/models.csv) · [Simulace](reports/intraday40/simulation.csv) · [Rozklad nákladů](reports/intraday40/costs.csv)

Každý měsíc se LightGBM učí z předchozích nejvýše 365 dní. Poslední den před začátkem měsíce vynecháváme. První model má 205 296 příkladů, poslední 273 728. Příklady se překrývají, nejde o stejný počet nezávislých obchodů. Vstupy tvoří 32 ukazatelů účtu 27 z uzavřených svíček a zbývající část dne UTC. Knihu objednávek tento model zatím nepoužívá. Cílem je odhad čistého výsledku při pokynu na 125 USDC včetně neprovedených a částečných nákupů.

Z počátečních 10 000 USDC může být v jedné pozici nejvýše 1,25 % hotovosti a současně nejvýše 125 USDC. Každých 15 minut lze při kladném odhadu vybrat nejlepší z osmi párů. Prodej nastane při poklesu závěrečné ceny o 3 % proti vstupní ceně, po dvou poklesech v řadě nebo ve 23.30 UTC. Kontrola po 15 minutách nezaručuje ztrátu omezenou na 3 %. Všechny pozice se v simulaci uzavřely do půlnoci.

V základu používáme minutové zpoždění, cenu váženou objemem celé minuty, poplatek 0,10 % a skluz 0,05 % na každé straně. Povolujeme účast do 1 % objemu agresivních obchodů příslušného směru. Prodej může pokračovat v dalších minutách. Jde o předpoklady simulace. Cenu a objem minuty známe až po jejím skončení a slouží jen k výpočtu výsledku. Zatížená varianta snižuje podíl na 0,5 % a zvyšuje skluz na 0,15 % na každé straně.

| USDC za 699 dní od ledna 2025 do listopadu 2026 | Obchody | Čistý výsledek | Z toho v roce 2026 | Bez tří nejlepších dní | Nejvyšší propad účtu |
|---|---:|---:|---:|---:|---:|
| Základ | 636 | −59,05 | −45,09 | −88,47 | 0,85 % |
| Tříminutová prodleva | 628 | −55,24 | −30,08 | −91,05 | 0,76 % |
| Nižší objem a dražší plnění | 636 | −121,53 | −60,05 | −143,35 | 1,37 % |

V základu bylo 236 ziskových obchodů. Nakupovalo se ve 244 dnech, z toho ve 139 dnech roku 2026. Z 636 nákupů se 347 provedlo částečně, z toho 120 za méně než 10 USDC. Sedm dalších pokynů se neprovedlo vůbec. Prodej trval u 256 pozic déle než minutu. Výsledek podle pohybu cen byl +84,50, poplatky činily 95,70 a skluz 47,85 USDC. Za rok 2026 do konce listopadu byl výsledek před náklady −0,43. Při přenosu stejných modelů na USDT skončil základ na −155,59 USDT.

[Nezávislý přepočet](reports/intraday40/audit.json) ověřil 3 127 provedených obchodů šesti scénářů proti 226 původním archivům minutových dat. Prošel výběr páru podle skóre, čas, rozpočet, objem nákupu a prodeje, důvod prodeje, zůstatek i čistý výsledek. Neověřuje dosažitelnost cen na burze. Období již známe z vývoje, pro potvrzení výsledku bude potřeba nový vzorek.

## Pokus 41 · Kontrola na skutečné historické knize

[Plán](plan41.json) · [Srovnání po obchodech](reports/book41/comparison.csv) · [Aktuální souhrn](reports/book41/summary.json)

V prvním dokončeném týdnu se do ověřených souvislých úseků vešlo všech deset obchodů z 5. a 6. listopadu. Ponechali jsme časy nákupu a prvního pokusu o prodej. Každá strana využívá dostupné cenové hladiny známé v daný okamžik a platí modelový poplatek. Rozpětí cen je v knize započtené přímo. Viditelné objednávky mohou do provedení zmizet.

| Způsob přepočtu | Objem nákupů v USDC | Čistý výsledek v USDC |
|---|---:|---:|
| Minutová simulace | 540,81 | −3,60 |
| Kniha se stejnou utracenou částkou, doplňková kontrola | 540,81 | −3,25 |
| Kniha s původním rozpočtem | 1 243,68 | −4,68 |
| Původní rozpočet a další sekunda čekání | 1 243,68 | −4,66 |
| Původní rozpočet a další tři sekundy čekání | 1 243,68 | −4,58 |

Minutový limit povolil jen 43,5 % zamýšlených nákupů. Při stejném objemu přinesla kniha zlepšení o 0,35 USDC. Částka minutového plnění je známá až zpětně, proto toto srovnání nelze použít jako obchodní pravidlo. Vzorek obsahuje jen dva dny a pokyny vybrané minutovým modelem. Výsledek nelze přenést na celé portfolio.

**Další krok.** Zopakovat přepočet po dalších týdnech archivu. Pro další model oddělit odhad změny ceny od odhadu proveditelného objemu a nákladů na základě knihy dostupné při rozhodnutí. Zachovat ztrátový základ 40 pro kontrolní srovnání a oddělit nové období pro konečné ověření.

### Opakování výpočtů

Spustit v kořeni projektu nad stejnými archivy. Poslední příkaz samostatně přepočítá všechny dokončené bloky USDC podle aktuálního indexu.

```powershell
python broad39.py
python intraday40.py
.\.venv\Scripts\python.exe walk40.py
python replay40.py
python verify40.py
python book41.py
```
