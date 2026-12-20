# Účet 22 proti účtu 20

**Závěr z 19. 12. 2026** — Přísný filtr omezil počet nákupů. Samostatná kontrola ztráty po hodině zhoršila historický výsledek. Pro celý účet 22 nelze z dostupných dat věrohodně určit roční výnos ani počet ziskových týdnů. Pravidla živých simulací se při testování neměnila.

## Společné vstupy s dostupnou knihou

Od ledna 2022 do listopadu 2026 připadlo osm z 253 doplňkových nákupů účtu 20 na první den měsíce. Pro těchto osm příležitostí je k dispozici [historie změn knihy Binance Spot od Tardis](https://docs.tardis.dev/historical-data-details/binance). Archiv nabízí [veřejná data pro první den měsíce](https://docs.tardis.dev/downloadable-csv-files). Minutové svíčky z [archivu Binance](https://github.com/binance/binance-public-data) obsahují uskutečněné obchody. Nelze z nich získat čekající objednávky na jednotlivých cenách.

Z počátečního snímku a následných změn se podle času přijetí obnovilo nejlepších 100 úrovní na každé straně knihy. Výchozí vzorkování v desáté sekundě minuty se blíží dosavadnímu provozu. Ostatní časy ukazují citlivost na okamžik měření. Nejde o další nezávislé obchody. Rozpočet každého vstupu je nejvýše 125 USDT. Obě pravidla využívají stejnou simulaci nákupu a postupného prodeje v knize, včetně poplatků a skluzu. Stop-loss se kontroluje podle aktuální nákupní ceny a minim dokončených minut po minutě vstupu. Pohyb uvnitř první minuty mezi snímky může uniknout.

| Sekunda v minutě | Nákupy 20 | Nákupy 22 | Čistý součet 20 | Čistý součet 22 |
|---:|---:|---:|---:|---:|
| 10 | 8 | 0 | −0,38 USDT | 0,00 USDT |
| 1 | 8 | 0 | +0,05 USDT | 0,00 USDT |
| 30 | 8 | 1 | −0,03 USDT | −0,07 USDT |
| 50 | 8 | 1 | −0,09 USDT | −0,17 USDT |

Při výchozím měření účet 22 vynechal sedm zisků i jednu ztrátu. [Výsledky z knihy](reports/daily/weekly/session/dynamic/books.csv) obsahují navíc jeden kontrolní případ z dalšího testu označený `matched=0`. [Deník plnění](reports/daily/weekly/session/dynamic/book-events.csv) umožňuje zkontrolovat množství a zúčtování každého prodeje.

## Nový start na začátku jednotlivých měsíců

Samostatný test začíná vždy bez předchozích obchodů. Za 59 měsíců vyšlo 56 přípustných doplňkových vstupů včetně osmi výše. Na každý připadá nejvýše 125 USDT. Kniha určuje vstupní filtr, nákup a prodej se v tomto srovnání simulují z minutových svíček s běžnými náklady. Každý vynechaný obchod přináší nulu. Test neobsahuje hlavní signály ani návaznost šestidenní lhůty mezi měsíci.

| Sekunda | Povolené z 56 | Čistý součet 20 | Čistý součet 22 |
|---:|---:|---:|---:|
| 10 | 1 | −28,72 USDT | −0,34 USDT |
| 1 | 4 | −28,72 USDT | −2,21 USDT |
| 30 | 5 | −28,72 USDT | −1,59 USDT |
| 50 | 6 | −28,72 USDT | +0,32 USDT |

Jediný vstup při výchozím měření byl XRP/USDT dne 1. 1. 2023. Při dodatečném přehrání nákupu i prodeje přímo v historické knize účet 20 ztratil 0,26 USDT, účet 22 po hodinové kontrole 0,37 USDT. Každý ze čtyř časů při horším minutovém plnění skončil u účtu 22 celkovou ztrátou.

[Hloubky a ceny](reports/daily/weekly/session/dynamic/gates.csv) · [Jednotlivé příležitosti](reports/daily/weekly/session/dynamic/monthly.csv) · [Souhrn obou testů](reports/daily/weekly/session/dynamic/comparison.csv)

## Jak samotná kontrola po hodině změnila výnos účtu 20

Tady je filtr knihy vypnutý. Jde o dva průběžné účty od ledna 2022 do listopadu 2026 se stejnými hlavními pravidly. Druhý používá navíc hodinovou kontrolu u doplňků. Závěr poslední dokončené minuty zastupuje nabídky kupujících. Pokud by čistý výnos z prodeje nepokryl nákup, začne se prodávat od další minuty. Zůstatek, rozpočet a omezení po ztrátách se přepočítávají pro každý účet zvlášť.

| Plnění | Pravidlo | Roční složený výnos | Max. propad | Ziskové týdny z 256 | Výsledek doplňků |
|---|---|---:|---:|---:|---:|
| Běžné | Účet 20 | 17,97 % | 8,27 % | 192 | −53,76 USDT |
| Běžné | Účet 20 s hodinovou kontrolou | 17,86 % | 8,18 % | 114 | −123,04 USDT |
| Horší | Účet 20 | 10,30 % | 6,88 % | 139 | −165,57 USDT |
| Horší | Účet 20 s hodinovou kontrolou | 10,23 % | 7,04 % | 77 | −214,25 USDT |

Při odděleném přehrání totožných nákupů s běžnými náklady nastal hodinový výstup 157krát. Ve 111 případech se původní zisk změnil ve ztrátu. Opačný případ nenastal. Dřívější prodej snížil některé velké ztráty, ale častěji znemožnil pozdější zotavení. Rozdíl při shodných částkách je −69,54 USDT. U průběžných účtů se mění i velikosti dalších nákupů.

[Propočet účtů](reports/daily/weekly/session/dynamic/hour.csv) · [Srovnání shodných nákupů](reports/daily/weekly/session/dynamic/paired.csv) · [Deník účtů](reports/daily/weekly/session/dynamic/trades.csv)

## Zkouška na kopii běžící simulace

Dne 19. prosince 2026 v 15.22 UTC měl účet 20 od spuštění záznam o dostupné strategii v 18 z 18 pozorovaných čtvrthodin, účet 22 v 7 ze 7. První čtvrthodina obou účtů byla neúplná. Na účtu 20 byla jedna prodleva 286,631 sekundy. Na účtu 22 trvala nejdelší prodleva 63,697 sekundy. Oba účty byly bez pozice a šestidenní lhůta nebránila příštímu půlnočnímu výběru. Skutečné podmínky výběru a dostupnost dat bude možné ověřit až v době rozhodnutí.

Program `midnight_drill.py` otevírá zdrojovou databázi pouze ke čtení. Každý scénář spouští v samostatné kopii v paměti. Časy pozorování účtu 20 z úseku začínajícího ve 13.30 UTC přenesl k půlnoci. Výběr měny se opíral o 17 předchozích čtvrthodinových svíček. Hlavní signály byly pro zkoušku vypnuté, RSI nastavený na 50 a kniha, obrat i pohyb po vstupu simulované. Šlo o ověření chování obchodního programu. Z těchto zkoušek nelze vypočítat očekávaný výnos.

| Zkouška | Účet 20 | Účet 22 |
|---|---|---|
| Rostoucí hloubka, potom ztráta po hodině | Pozdější prodej po růstu | Pět prodejů až od dalšího snímku po kontrole |
| Slábnoucí hloubka | Nákup | Vynechání |
| Chybí prostřední ze tří minut | Nákup | Vynechání |
| Příliš široké rozpětí při vstupu | Vynechání | Vynechání |
| První snímek po uplynutí dvouminutové lhůty | Bez nákupu | Bez nákupu |
| Zmeškaná hodinová kontrola | Pozdější prodej po růstu | Zápis zmeškání a pozdější prodej po růstu |
| Prudký pokles po vstupu | Stop-loss | Stop-loss |

Každý scénář skončil bez zbytkové pozice. Součty nakoupeného a prodaného množství i stav hotovosti souhlasily. [Kontrola provozních časů](reports/reversal/drill/coverage.csv) · [Umělé scénáře](reports/reversal/drill/synthetic.csv)

## Jak často společně rostla hloubka a držela se cena

Program `midnight_observations.py` vyhodnotil dostupné snímky od večera 18. prosince do odpoledne 19. prosince 2026. Zpětně opakoval výběr nejslabší měny ze čtyř kandidátů každou dostupnou čtvrthodinu podle předchozích čtyř hodin. Pro měření použil čas společného cyklu v tabulce hodnot účtu 1 a přiřadil pouze jednoznačné snímky v toleranci 15 sekund. V každé ze tří minut před možným vstupem rozhoduje poslední pozorování. Pravidla živého účtu 22 se nezměnila. Doplňkový výběr ve skutečnosti připadá pouze na půlnoc UTC a podléhá dalším omezením.

V 64 posouzených oknech vybrané měny bylo pět neúplných sad snímků a jeden pozdní vstupní snímek. Z 58 úplných pozorování nejlepší nákupní cena neklesala v 16 a hloubka dvakrát za sebou vzrostla v osmi. **Obě podmínky současně nesplnila vybraná měna ani jednou.** U zbývajících měn současně platily v 10 ze 172 úplných pozorování. Jediný půlnoční výběr ve vzorku předcházel spuštění účtu 22. Malý časový vzorek neumožňuje odhadnout čekací dobu na skutečný signál.

Sloupec `hour_mark` je orientační změna mezi nejlepší prodejní cenou při možném vstupu a nejlepší nákupní cenou o hodinu později po modelových nákladech. Nezohledňuje množství na jednotlivých cenách ani výstupní pravidla. Okna se překrývají. [Pozorování](reports/reversal/drill/quarters.csv) · [Rozklad podmínek](reports/reversal/drill/conditions.csv) · [Souhrn](reports/reversal/drill/gates.csv)

Příkazy `python midnight_drill.py` a `python midnight_observations.py` čtou aktuální místní data. Výsledky se s časem mění. První zkouška vyžaduje oba účty bez otevřené pozice a s možností doplňkového vstupu následující den.

## Mírnější podmínka před nákupem

Zkouška z 19. prosince 2026 zachovává požadavek na tři čerstvé, navazující snímky. V posledním musí být hloubka nákupních objednávek vyšší než v prvním a nejlepší nákupní cena musí být stejná nebo vyšší. Prostřední snímek může kolísat. Ve všech variantách zůstává limit 125 USDT na jeden nákup. Výsledky jsou součty samostatných půlnočních pokusů. Nejde o výnos průběžného účtu.

| Pravidlo v desáté sekundě minuty | Vstupy z 56 | Ziskové vstupy | Čistý součet při běžném plnění | Při horším plnění |
|---|---:|---:|---:|---:|
| Účet 20 bez filtru | 56 | 39 | −28,72 USDT | −45,27 USDT |
| Účet 22 s původním filtrem | 1 | 0 | −0,34 USDT | −0,35 USDT |
| Mírnější podmínka a hodinová kontrola | 13 | 3 | −7,24 USDT | −12,04 USDT |
| Mírnější podmínka bez hodinové kontroly | 13 | 7 | −7,66 USDT | −12,19 USDT |

Tabulka používá knihu pro rozhodnutí o vstupu a minutové svíčky pro plnění. **Mírnější podmínku jsme do účtu 22 nepřidali.** Při měření v 1., 10., 30. i 50. sekundě minuty byla varianta s hodinovou kontrolou ztrátová. Vedle pevných časů jsme přehráli 11 úplných rozvrhů odečtu z provozu 19. prosince mezi 12. a 15. hodinou UTC. U každé měny se použil její vlastní čas snímku. Mírnější filtr dovolil 13 až 17 vstupů a s hodinovou kontrolou prodělal 6,72 až 13,24 USDT v běžném scénáři. Jednotlivé rozvrhy opakují stejná data.

Na osmi dalších příležitostech z roku 2021 a prosince 2026 v desáté sekundě neprošla ani jedna varianta filtru. U DOGE 1. února 2021 chyběla potřebná hloubka ve vymezeném pásmu. U 11 rozvrhů skutečných odečtů by mírnější podmínka propustila dva až tři vstupy a v běžném scénáři s hodinovou kontrolou vyšla na +1,13 až +4,02 USDT. Malý počet vstupů a závislost na sekundě měření omezují spolehlivost.

### Kontrola všech třinácti vstupů podle knihy

Při přehrání nákupů a prodejů v knize v desáté sekundě minuty byly ziskové dva obchody ze třinácti. Jeden drobný zisk z minutového modelu se změnil ve ztrátu. Čistý součet byl **−7,43 USDT**. Druhá rekonstrukce z původních změn ověřila množství a ceny všech 78 plnění včetně poplatku a rezervy. Použili jsme pravidla virtuálního účtu pro výběr zisku a hodinovou kontrolu. Minima dokončených minut pomáhají zachytit propad mezi odečty, nejdříve od první celé minuty po nákupu.

U 11 obchodů byla při všech použitých odečtech potvrzena dostupnost prvních 100 úrovní na obou stranách. Tato podskupina skončila na −8,34 USDT. U ETH 1. července 2024 a 1. února 2025 přestala po nákupu stačit původní hranice pokrytí na straně prodejních nabídek. Oba nákupy měly ještě plné pokrytí. Následné prodeje se řídily dosažením cíle na straně nákupních nabídek před hodinovou kontrolou. Tato strana měla po celou dobu známých 100 úrovní. U obou obchodů jsme doložili první dosažení cíle, pět dílčích prodejů i jejich výnos. V kontrole jsou označeny samostatně.

[Časy odečtů](reports/daily/weekly/session/dynamic/endpoints/clocks.csv) · [Podmínky](reports/daily/weekly/session/dynamic/endpoints/gates.csv) · [Minutový model](reports/daily/weekly/session/dynamic/endpoints/summary.csv) · [Plnění v knize](reports/daily/weekly/session/dynamic/endpoints/books.csv) · [Jednotlivá plnění](reports/daily/weekly/session/dynamic/endpoints/book_events.csv) · [Druhá rekonstrukce](reports/daily/weekly/session/dynamic/endpoints/audit.csv)

Po přípravě původního testu níže lze mírnější pravidlo ověřit těmito příkazy. První dva příkazy stahují chybějící veřejné vzorky. Pro přehrání časů odečtů je potřebný uložený soubor `clocks.csv` nebo příslušná historie místní simulace.

```powershell
python dynamic_endpoints.py --download
python dynamic_endpoint_fills.py --download
python dynamic_endpoint_fills.py
python dynamic_endpoint_audit.py
python -m unittest -q test_dynamic_endpoints
```

## Reprodukce

Výpočet používá stávající minutové archivy, panel 32 párů a původní deník účtu 20. První dva příkazy doplní chybějící veřejné vzorky. Ostatní pracují lokálně.

```powershell
python dynamic_archive.py --monthly
python dynamic_archive.py --exits
python dynamic_hour.py
python dynamic_books.py
python dynamic_sample.py
python dynamic_results.py
python -m unittest -q test_dynamic_history
```
