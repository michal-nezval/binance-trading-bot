# Kolik vydělávají týdenní nákupy účtu 20

**Půlnoční nákupy zvýšily počet ziskových týdnů ze 49 na 192. Konečný stav účtu přitom klesl o 64,24 USDT.** Všech 143 nově ziskových týdnů by jinak bylo bez obchodu. Žádný z nich nepřidal alespoň 0,1 % hodnoty účtu. Tuto hranici jsem zvolil pro představu o velikosti zisku. Při zůstatku 10 000 USDT odpovídá 10 USDT.

## Společné hlavní signály, různé rozvrhy

Historická simulace od ledna 2022 do konce listopadu 2026 začíná vždy s 10 000 virtuálními USDT. Každý rozvrh přepočítává velikost dalších nákupů z vlastního zůstatku, včetně řízení rizika po ztrátě. Týden je od pondělí do neděle UTC. Týdenní statistiky obsahují pouze celé týdny, celkový zůstatek zahrnuje i okrajové dny. Uvádíme roční složený výnos a největší propad hodnoty účtu v minutové simulaci.

| Varianta | Týdny s obchodem | Ziskové týdny | Z toho aspoň +0,1 % | Zůstatek v USDT | Ročně | Propad |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pouze hlavní signály | 77 | 49 | 47 | 22 588,17 | 18,03 % | 8,17 % |
| Účet 20, po šesti dnech | 256 | 192 | 47 | 22 523,93 | 17,97 % | 8,27 % |
| Po sedmi dnech | 256 | 184 | 47 | 22 433,42 | 17,87 % | 8,15 % |
| V neděli, pokud od pondělí nebyl nákup | 255 | 186 | 47 | 22 512,23 | 17,95 % | 8,18 % |

Účet 20 připouští doplňkový nákup, pokud od předchozího nákupu uplynulo šest kalendářních dní UTC nebo účet ještě nenakupoval. Všechny varianty dávají hlavním obchodům přednost. Doplňková pozice je omezená na 1,25 % účtu. Přímý součet 253 doplňkových obchodů činil −53,76 USDT. Výsledek hlavních obchodů se změnil o dalších −10,47 USDT. Položky zaokrouhlujeme samostatně.

Medián týdne účtu 20 byl +0,00428 %, tedy zhruba 0,43 USDT na 10 000 USDT. Při zhoršeném plnění klesl počet ziskových týdnů na 139 z 256 a rozdíl proti samotným hlavním signálům činil −184,50 USDT. Ani nákup v každém kalendářním týdnu nezaručuje odstup nejvýše 168 hodin. U účtu 20 byla jedna mezera dlouhá 192 hodin, u samostatných hlavních signálů trvala nejdelší přestávka 107 dní.

Při samostatném startu od ledna 2025 měl účet 20 zisk v 72 z 99 úplných týdnů. Pouze hlavní signály vydělaly ve 14 týdnech. Obě varianty překročily nebo dosáhly 0,1 % ve 13 týdnech. Účet 20 skončil o 12,19 USDT níž.

## Jak citlivý je rozdíl na období

Porovnali jsme 5 000 výběrů stejně dlouhých jako původní řada úplných týdnů. Vybírali jsme souvislé úseky po 13 týdnech, pro oba účty vždy stejné, s možností přechodu z konce řady na začátek. Pátý až devadesátý pátý percentil poměru výsledných hodnot účtů po odečtení jedné byl při běžném plnění −0,72 % až +0,11 %. Při horším plnění vyšel −1,62 % až −0,67 %. Jde o citlivost na složení historického vzorku. Zkoušená nastavení už byla na těchto datech vyvíjena a skutečná historická kniha objednávek není k dispozici pro celé období.

## Odklad při dalším poklesu

Samostatná změna při šestém dni porovnává cenu vybrané měny při uzavření první čtvrthodiny UTC s posledním závěrem předchozího dne. Pokud klesla, účet doplněk vynechá. Sedmý den může znovu vybírat ze všech čtyř měn podle původních pravidel. Případný hlavní nákup mezitím obnoví čekací lhůtu. První nákup bez předchozí historie zůstává stejný.

| Období a plnění | Ziskové týdny původně | Po odkladu | Rozdíl zůstatku v USDT |
| --- | ---: | ---: | ---: |
| 2022 až listopad 2026, běžné | 192 | 194 | −19,69 |
| 2022 až listopad 2026, horší | 139 | 143 | +17,14 |
| Od ledna 2025, běžné | 72 | 75 | −6,61 |
| Od ledna 2025, horší | 47 | 56 | −3,02 |
| Dostupná část roku 2021, běžné | 30 | 32 | +23,86 |
| Dostupná část roku 2021, horší | 25 | 27 | +25,05 |

V prosinci 2026 do 18. prosince včetně se výsledky obou variant shodovaly. Šlo o jediný úplný týden. V hlavním období odklad snížil počet týdnů se ziskem alespoň 0,1 % ze 47 na 46. Výsledek neodůvodňuje změnu živého virtuálního účtu.

## Druhá vlna po ziskovém půlnočním nákupu

Zkusili jsme ještě jeden nákup stejné měny po ziskovém prodeji na cíli 0,6 %. Po skončení poslední prodejní minuty čekáme alespoň 15 celých minut. Na konci každé čtvrthodiny nejpozději ve 22.30 UTC kontrolujeme podmínku pro nákup. Při opětovném překročení musí jedna čtvrthodina po pauze uzavřít na původní nákupní ceně nebo níže a teprve další nad ní. Při souběhu má hlavní signál přednost. Nový nákup má stejná pravidla prodeje, limit 1,25 % aktuálního účtu a nové omezení podle objemu. Počítáme s minutovým zpožděním nákupu.

| Pravidlo pro druhý nákup | Ziskové druhé obchody | Čistě z druhých obchodů v USDT | Rozdíl konečného zůstatku proti účtu 20 v USDT | Ziskové týdny z 256 |
| --- | ---: | ---: | ---: | ---: |
| Žádný další nákup | — | 0 | 0 | 192 |
| Hned po pauze | 158 z 205 | −118,12 | −201,07 | 162 |
| Návrat na původní cenu nebo níže | 128 ze 160 | −64,45 | −125,93 | 169 |
| Opětovné překročení původní ceny | 96 ze 135 | −121,06 | −153,95 | 163 |

Při běžném plnění od ledna 2022 do listopadu 2026 měl návrat na původní cenu průměrný zisk 0,79 USDT a průměrnou ztrátu 5,17 USDT na druhý obchod. Ve 31 ze 160 případů druhý obchod ztratil celý zisk prvního a ještě něco navíc. Změny pozdějších nákupů snížily konečný zůstatek o dalších 61,48 USDT. Také při samostatném startu od roku 2025 klesl konečný zůstatek proti účtu 20 o 15,37 USDT a ziskové týdny ze 72 na 67 z 99. Všechny tři varianty prodělaly proti původní strategii i při horším plnění.

Omezení riskované částky na zisk prvního obchodu ponechává málo možností. Při modelovém minimu nákupu 10 USDT, poplatku 0,1 % a skluzu 0,05 % na každé straně vyjde prodej přesně na hranici ztráty 8 % na ztrátu 0,83 USDT. Při návratu k původní ceně by na to první zisk stačil jen ve 43 ze 160 případů. Skutečné provedení po propadu může být ještě horší. Tento výpočet posuzuje dostupnou částku, výsledek obchodování s menší pozicí jsme z něj neodvozovali.

Kontrola prošla 1 128 opakovaných nákupů na 212 unikátních kombinacích měny a dne včetně překryvu období a variant. Ověřila nákupní ceny a časy signálů z minutových dat i návaznost na původní obchody. Pravidla virtuálního účtu 20 zůstala beze změny.

[Výsledky](reports/daily/weekly/session/counterfactual/wave/summary.csv) · [Druhé nákupy](reports/daily/weekly/session/counterfactual/wave/orders.csv) · [Kontrola](reports/daily/weekly/session/counterfactual/wave/audit.csv) · [Riziko](reports/daily/weekly/session/counterfactual/wave/risk.csv)

## Lze zmenšit ztrátu při návratu k původní ceně?

U druhého obchodu jsme samostatně změnili vzdálenost stop-lossu z 8 % na 0,9 % a cílový růst z 0,6 % na 2,7 %. Při běžném poplatku a skluzu by prodej přesně na nových hranicích odpovídal zhruba −1,2 % nebo +2,4 % vložené částky. Plnění může přijít později i za horší cenu. Výběr vstupu vychází z předchozího zkoumání stejných dat.

V poslední variantě smí plánovaná ztráta při prodeji na stop-lossu spotřebovat nejvýše zisk z prvního obchodu. Při výpočtu velikosti pozice vždy předpokládáme poplatek 0,1 % a skluz 0,2 % na každé straně. Ponecháváme limity účtu, obratu a minimálního nákupu. Původní půlnoční nákup i hlavní signály mají ve všech variantách původní pravidla výstupu.

| Druhý obchod po návratu ceny | Počet | Čistý výsledek druhých obchodů v USDT | Rozdíl zůstatku proti účtu 20 v USDT | Ziskové týdny z 256 |
| --- | ---: | ---: | ---: | ---: |
| Vynechán | 0 | 0 | 0 | 192 |
| Původní hranice | 160 | −64,45 | −125,93 | 169 |
| Jen bližší stop-loss | 160 | −89,40 | −272,35 | 142 |
| Jen vyšší cíl | 160 | −187,03 | −289,64 | 136 |
| Obě nové hranice | 160 | −130,56 | −422,41 | 109 |
| Obě nové hranice a omezení částky podle prvního zisku | 156 | −26,68 | −254,72 | 189 |

Tabulka uvádí běžné plnění od ledna 2022 do listopadu 2026. U poslední varianty se stop-loss aktivoval 106krát. Šestkrát ztráta přesáhla zisk prvního obchodu. Při horším plnění k tomu došlo ve 24 z 53 uskutečněných druhých obchodů. Omezení částky tedy při horší prodejní ceně nezaručuje zachování zisku z prvního obchodu.

### Dopad na pozdější hlavní nákupy

Po stop-lossu se na sedm dalších dní UTC zmenšují nákupy stejné měny. Při společném omezení spadlo do této lhůty po druhém obchodu 12 hlavních nákupů. Například po uzavření druhé pozice 30. ledna 2026 na stop-lossu vydělal hlavní nákup SOL 6. února při společném omezení 74,45 USDT a při odděleném 149,86 USDT. Při odděleném omezení sledujeme stop-lossy zvlášť pro hlavní a doplňkové pozice. Obě skupiny stále sdílejí hotovost.

| Období a plnění | Rozdíl při společném omezení v USDT | Rozdíl při odděleném omezení v USDT |
| --- | ---: | ---: |
| 2022 až listopad 2026, běžné | −254,72 | −37,86 |
| 2022 až listopad 2026, horší | −27,64 | −10,12 |
| Od ledna 2025, běžné | −7,20 | −5,64 |
| Od ledna 2025, horší | −2,02 | −2,02 |
| Dostupná část roku 2021, běžné | +189,86 | −9,11 |
| Dostupná část roku 2021, horší | +198,46 | −6,86 |

Každý sloupec srovnává variantu s omezením částky podle prvního zisku s vynecháním druhého obchodu při stejném řízení rizika. V roce 2021 přinesly samotné druhé obchody při společném omezení a běžném plnění −9,19 USDT. Kladný výsledek celého porovnání vysvětlují hlavně menší pozice v DOGE. Jen 8. května 2021 činila ztráta při společném omezení 176,72 USDT a při odděleném 352,86 USDT. V prosinci 2026 do 18. prosince včetně došlo při běžném plnění k jedinému druhému obchodu za +0,29 USDT. Při horším plnění se neuskutečnil žádný. Pro změnu průběžné simulace tato data nestačí.

[Společné omezení](reports/daily/weekly/session/counterfactual/wave/risk/summary.csv) · [Oddělené omezení](reports/daily/weekly/session/counterfactual/wave/risk/separate/summary.csv) · [Rozdíly a překročení plánované ztráty](reports/daily/weekly/session/counterfactual/wave/risk/spillover.csv) · [Následné nákupy](reports/daily/weekly/session/counterfactual/wave/risk/subsequent.csv)

## Kontrola

Původní účet se shoduje po jednotlivých operacích se starším deníkem. Nezávislý součet uzavřených obchodů ověřil zůstatky, týdenní výnosy, rozestupy kalendářních dní a limity doplňkových nákupů. U odkladu bylo ověřeno 328 záznamů nákupů šestý den proti minutovým závěrům. Počet zahrnuje opakované termíny ve dvou obdobích a dvou scénářích plnění.

[Souhrn](reports/daily/weekly/session/counterfactual/summary.csv) · [Týdny](reports/daily/weekly/session/counterfactual/weeks.csv) · [Obchody](reports/daily/weekly/session/counterfactual/trades.csv) · [Kontrola](reports/daily/weekly/session/counterfactual/audit.csv) · [Odklad](reports/daily/weekly/session/counterfactual/defer.csv) · [Kontrola minut](reports/daily/weekly/session/counterfactual/defer_check.csv)

Výpočet používá místní data z předchozích testů účtu 20, včetně uložených scénářů plnění, a měsíční minutové archivy. V kořenové složce projektu jej lze zopakovat těmito příkazy.

```powershell
python midnight_counterfactual.py
python midnight_defer.py
python midnight_counterfactual_audit.py
python midnight_wave.py
python midnight_wave_check.py
python midnight_wave_risk.py
python midnight_wave_risk.py --separate
python midnight_wave_risk_check.py
python -m unittest -q
```
