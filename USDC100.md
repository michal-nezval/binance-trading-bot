# Průraz denního maxima a velikost spreadu

21. prosince 2026 · Binance Spot USDC · pouze historická simulace

**Průraz s vysokým obratem neprošel.** Přinesl obchodní příležitosti v 371 dnech, ale pokles účtu od maxima překročil hranici 2 %. Samotný rozdíl mezi nejlepší nákupní a prodejní cenou byl dostatečně velký k pokrytí modelových poplatků jen ve 12 dnech s dostupným měřením.

## 100 · Nákup po průrazu

Od 30. června 2025 do 19. prosince 2026 jsme přehráli 538 dní pro osm měn. První dva dny archivu sloužily pro výpočet předchozího maxima a vyloučení nedávných průrazů. Test byl předem popsaný v [plánu 100](plan100.json). Stejnou historii jsme už použili při vývoji.

Poslední úplná pětiminutová svíčka musela uzavřít výš než všechny nejvyšší ceny za předchozích 24 hodin. Její obrat musel dosáhnout alespoň 12 500 USDC a trojnásobku předchozího průměru. Při souběhu vítězil nejvyšší násobek. Průraz s obratem alespoň 12 500 USDC ve stejné měně během předchozí hodiny další vstup vyloučil. Kontrola používala stejné pravidlo bez požadavku trojnásobku.

### Vybrala strategie lepší měnu?

U všech 1 379 návrhů jsme porovnali nákup za 125 USDC s průměrem sedmi dalších měn ve stejném okamžiku. Výpočet zahrnuje i návrhy v době, kdy už účet držel pozici. Jde o samostatná srovnání, která se nesčítají do zisku účtu.

| Průměr na návrh | Vybraná měna | Ostatní měny |
|---|---:|---:|
| Změna zavírací ceny za čtyři hodiny bez nákladů a ochranného výstupu | +0,0496 % | +0,0448 % |
| Výsledek podle jednotlivých transakcí po nákladech a s ochranou | −0,239 USDC | −0,186 USDC |

Průměrný rozdíl v čistém výsledku činil −0,053 USDC. Orientační 95% interval od −0,115 do +0,001 USDC při převzorkování 28denních bloků zahrnuje nulu. U samotné vybrané měny byl interval od −0,366 do −0,127 USDC. Překrývající se návrhy nejsou nezávislé obchody.

### Účet s nejvýše jednou pozicí

Počáteční stav byl 10 000 USDC. Nákup nejvýše za 125 USDC a 1,25 % hotovosti. Výstup za čtyři hodiny nebo po uzavření minuty nejméně 3 % pod cenou nákupu. Běžně počítáme se zpožděním jedné minuty, s nejvýše 1 % skutečného zobchodovaného objemu na příslušné straně, poplatkem 0,1 % a skluzem 0,05 % na každé straně. Při propadu účtu o 2 % se zastavují další nákupy.

| Strategie | Obchody | Hrubě | Poplatky | Skluz | Čistě | Zastavení |
|---|---:|---:|---:|---:|---:|---|
| Trojnásobný obrat | 615 | −11,89 | 120,57 | 60,28 | −192,74 | 19. 11. 2026 |
| Bez podmínky trojnásobku | 504 | −35,56 | 105,13 | 52,57 | −193,26 | 26. 4. 2026 |

Částky jsou v USDC. Oba účty zasáhl stejný limit ztráty v různou dobu. Při samostatném přehrání bez zastavení dalších vstupů vyšlo −208,23 a −259,44 USDC. U hlavní strategie skončilo zpoždění tři minuty na −191,65 USDC a nižší účast s vyšším skluzem na −194,33 USDC. Také obě zátěžové varianty zastavily další vstupy.

Nezávislý postup prošel jednotlivé transakce chronologicky a ověřil 10 096 pokusů o nákup a 10 031 plnění v 18 přehráních. Ověřil i shodu časů, nákladů a denních zůstatků. Rozšíření uložených transakcí pro starší dny zabralo dalších 15,52 GB.

## 101 · Dokáže rozdíl nejlepších cen sám zaplatit oba poplatky?

V 539 dnech s připravenými indikátory jsme vyhodnotili 1 136 498 použitelných pozorování jednotlivých párů na pětiminutové mřížce. V 537 dnech bylo dostupné alespoň jedno. Medián rozdílu mezi nejlepšími cenami činil 0,0071 % středu. Devadesát devět procent pozorování nepřesáhlo 0,1067 %.

Při ideálním nákupu za nejlepší nabídku kupujících a prodeji za nejlepší nabídku prodávajících by na oba modelové poplatky po 0,1 % stačil rozdíl nad 0,2 % středu. To nastalo u 66 pozorování ve 33 různých okamžicích během 12 dní. Při započtení běžné rezervy na skluz zbylo 29 pozorování ve 13 okamžicích během tří dní.

Tento rozbor předpokládá nezměněné ceny a ideální plnění obou stran. Neověřuje pořadí ve frontě, skutečné plnění ani vývoj mezi pětiminutovými pozorováními. Poplatky jsou předpoklady simulace. Výsledek neposkytuje důvod spouštět strategii založenou jen na zachycení aktuálního spreadu.

[Návrhy a srovnání](reports/breakout100/matched.csv) · [Výsledky účtů](reports/breakout100/result.json) · [Kontrola](reports/breakout100/audit.json) · [Rozdíly cen](reports/spread101/result.json)
