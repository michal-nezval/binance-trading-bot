# Které okolnosti pomohou rozlišit výhru od ztráty?

20. prosince 2026 · Osm párů Binance Spot · Vývojové simulace bez skutečných příkazů

**Žádná ze tří úprav neprokázala vyšší čistý výnos.** Knihu objednávek máme ověřenou jen na krátkém období. Minutové obchody jsme otestovali dvěma způsoby na 699 dnech USDC. Obě varianty skončily ve ztrátě. Běžící virtuální účty jsme ponechali beze změny.

## Kniha objednávek před vstupem · Pokus 54

K [původním příkladům](USDC53.md) jsme přidali rozpětí cen, hloubku nákupů a prodejů v pásmu 0,1 % a jejich nerovnováhu. Změny těchto hodnot a středové ceny měříme za 30 sekund a pět minut. Poslední povolený údaj musel dorazit nejpozději milisekundu před rozhodnutím. Z prvních 21 listopadových dní prošlo kontrolou 14 936 z 15 792 okamžiků. V 637 chyběla souvislá historie a 219 mělo příliš staré údaje. Kontrola proti staršímu výpočtu potvrdila shodu 4 882 společných pozorování.

Z 1. až 7. listopadu 2026 jsme získali 41 dvojic pro trénink. Osmého listopadu jsme vynechali a od devátého už koeficienty neměnili. Ke každé velké výhře hledáme výrazně nepříznivý výsledek na stejném páru z jiného dne s podobnou volatilitou (ATR v toleranci 10 %). Výhra znamená čistý zisk aspoň 1 % z modelového nákupu za 125 USDC. Nepříznivý výsledek je ztráta aspoň 1 % nebo zůstatek po uzávěrce. V tabulce počítáme, kolikrát model dal vyšší skóre vítězi.

| Testovací dny v listopadu | Dvojic | Původní 53 | Samotná kniha | 53 s knihou |
|---|---:|---:|---:|---:|
| 9.–19. | 91 | 52 | 60 | 54 |
| 20.–21. samostatně | 65 | 42 | 39 | 39 |
| Oba úseky se zachovanými dvojicemi | 156 | 94 | 99 | 93 |
| 9.–21. při novém párování napříč oběma úseky | 206 | 129 | 130 | 129 |

Poslední dva řádky se překrývají. Při novém párování se našlo více srovnatelných případů. Kombinace snížila průměrnou logaritmickou ztrátu z 0,677 na 0,643 při stejné úspěšnosti 62,62 %. Při 100 náhodných výběrech přípustných protějšků byla přesnější v 67 případech. Na prvním úseku to bylo 96 ze 100. Opakované výběry využívají stejné pohyby cen.

**Přínos pro účet zatím neznáme.** Původní model otevřel v těchto dnech jedinou pozici. DOGE ze 14. listopadu ve 21.30 UTC skončil na −0,74 USDC. Doplnění knihy snížilo skóre z +0,022 na −0,501. To samo neurčuje, zda by bot nákup vynechal. Předem určenou podmínku zlepšení na 30 různých testovacích dnech nelze v listopadovém pilotu splnit ani po stažení celého měsíce. Ověření vyžaduje samostatný test na delším období.

[Plán 54](plan54.json) · [Dostupnost](reports/depth54/first21/coverage.csv) · [První úsek](reports/depth54/first19/summary.csv) · [Pevné dvojice](reports/depth54/first21/frozen.json) · [Nové párování](reports/depth54/first21/summary.csv) · [Citlivost](reports/depth54/first21/sensitivity.json)

**Rozšíření do 24. listopadu** přidalo samostatný blok 35 dvojic. Původní model správně určil 26 vítězů, samotná kniha 17 a kombinace 18. Při zachování všech tří bloků dosáhly varianty postupně 120, 116 a 111 správných rozhodnutí ze 191. Při novém párování přes celé testovací období mají 170, 168 a 165 správně z 284. Kombinace stále snižuje logaritmickou ztrátu. Na stejných datech byla přesnější jen ve 48 ze 100 náhodných přiřazení. Pro účet zůstává jediný vstup.

[Oddělené bloky do 24. listopadu](reports/depth54/first24/blocks.json) · [Celé období do 24. listopadu](reports/depth54/first24/summary.csv) · [Citlivost do 24. listopadu](reports/depth54/first24/sensitivity.json)

**Dokončení listopadu.** V bloku 25.–27. listopadu uspěl původní model u 21 z 23 dvojic a kombinace s knihou u 12. Ve dnech 28.–30. listopadu původní model uspěl u 13 z 27 dvojic a kombinace u 18. Koeficienty a první tři bloky zůstaly stejné. V pěti oddělených blocích činí součet 154 správných případů z 241 u původního modelu a 141 u kombinace. Při novém párování přes celé období 9.–30. listopadu vychází 215 proti 214 z 382 a logaritmická ztráta 0,682 proti 0,685. Ze 100 náhodných přiřazení měla kombinace vyšší přesnost v 17 případech. Přínos se nepotvrdil. Za celý měsíc máme stále jediný vstup modelu 53.

[Oddělené bloky](reports/depth54/blocks.json) · [Celý listopadový test](reports/depth54/summary.csv) · [Citlivost](reports/depth54/sensitivity.json) · [Pokrytí](reports/depth54/coverage.csv)

## Poslední minuta a pět minut obchodů · Pokus 55

Pro obě délky jsme ze zavřených minutových svíček přidali změnu ceny, obrat, převahu aktivních nákupů nad prodeji, podíl na čtvrthodinovém obratu, odchylku od objemově vážené ceny a podíl minut bez obchodů. Na 752 rozhodnutích jsme zkontrolovali všech 9 024 hodnot proti zdrojovým svíčkám včetně půlnoci na přelomu roku. Minutové údaje neobsahují neprovedené objednávky.

V osmi postupných testech od ledna 2025 do listopadu 2026 se přesnost na stejných 16 395 dvojicích zvýšila z 52,68 na 52,90 %. Model opravil 905 chyb, ale přidal 869 nových. Zlepšení nastalo v pěti z osmi období. Na účtu se výsledek zhoršil.

| Simulace s počátečními 10 000 USDC | Původní filtr 53 | Minutový filtr 55 |
|---|---:|---:|
| Obchody / ziskové obchody | 96 / 39 | 96 / 39 |
| Čistý výsledek za 699 dní | +1,61 | −7,12 |
| Leden až listopad 2026 | −4,81 | −4,40 |
| Nový běh bez tří nejlepších dní | −20,97 | −29,35 |
| Prodleva tři minuty | −0,95 | −12,47 |
| Horší likvidita a vyšší skluz | −0,57 | −5,11 |

Rozdíl −8,74 USDC má při 5 000 opakovaných výběrech bloků po 28 dnech orientační 95% interval od −27,44 do +1,23 USDC. Záporný výsledek sám nestačí k závěru, že minutová data obecně škodí.

Z 525 648 příležitostí na USDC navrhl první model 51 jen 219 kandidátů. Filtry 53 a 55 přijaly každý 207 kandidátů, z toho 203 společných včetně všech 35 přijatých velkých výher. Účet mohl držet jen jednu pozici. Shodovalo se 94 z 96 vstupů. Například 3. února 2025 nákup LINK ve 13.00 UTC prodělal 2,31 USDC a obsadil místo pozdějšího vstupu ve 14.15, který v druhé simulaci vydělal 7,25 USDC. Samostatné výsledky příležitostí proto nesčítáme.

[Plán 55](plan55.json) · [Přesnost po obdobích](reports/minute55/rank.csv) · [Rozhodnutí o všech 219 kandidátech](reports/minute55/funnel.csv) · [Účet](reports/minute55/simulation.csv) · [Porovnání](reports/minute55/comparison.json)

## Minutová data při prvním výběru · Pokus 56

V novém tréninku jsme 12 minutových ukazatelů přidali rovnou k [modelu 51](USDC53.md). Každé čtvrtletí se učil ze všech dřívějších příkladů s vynecháním posledního dne před testem. Zachovali jsme tři třídy výsledků, stejných 80 kol učení a pravidlo nákupu. Dodatečný filtr jsme u tohoto srovnání nepoužili. Rozhodnutí na všech 525 648 příležitostech jsme znovu spočítali z pravděpodobností a průměrných výsledků původního tréninku. Samostatná kontrola ověřila 260 obchodů v šesti scénářích.

| Výběr | Navrženo | Velké výhry | Nepříznivé výsledky | Obchodů na účtu | Čistý výsledek |
|---|---:|---:|---:|---:|---:|
| Původní 51 | 219 | 39 | 47 | 102 | −5,32 USDC |
| S minutami 56 | 141 | 27 | 35 | 83 | −15,92 USDC |

Shodovalo se jen 33 provedených vstupů. Z 49 nově navržených příležitostí bylo šest velkých výher a 13 nepříznivých výsledků. Rozdíl ve výsledku účtu proti modelu 51 byl −10,60 USDC s orientačním 95% intervalem od −47,67 do +25,25 USDC při stejném výběru bloků jako v pokusu 55.

| Období pro model 56 | Obchody | Hrubý výsledek | Poplatky | Skluz | Čistý výsledek v USDC |
|---|---:|---:|---:|---:|---:|
| 2025 | 71 | −6,53 | 11,69 | 5,84 | −24,06 |
| Leden až listopad 2026 | 12 | +10,71 | 1,72 | 0,86 | +8,14 |
| Celkem | 83 | +4,19 | 13,41 | 6,70 | −15,92 |

Hodnoty jsou zaokrouhleny jednotlivě. Modelové náklady vycházejí z 0,10 % poplatku a 0,05 % skluzu na každé straně. Při prodlevě tři minuty účet ztratil 24,17 USDC a při horší likviditě 10,36 USDC. Bez nejlepších tří dní nový běh skončil na −30,03 USDC. Zisk v roce 2026 vznikl na pouhých 12 obchodech.

Devět obchodů uzavřených kvůli riziku přineslo dohromady −30,87 USDC. Důvod prodeje známe až po nákupu. Příští experiment má ověřit, zda se nebezpečí dalo poznat dříve z průběhu otevřené pozice. Potřebuje i příklady dočasných propadů před zotavením a kontrolu ztracených výher. Každou změnu prodeje je potřeba přehrát na celém účtu včetně nově uvolněných vstupů. Dosud zkoumaná období zůstávají vývojová.

[Plán 56](plan56.json) · [Kandidáti](reports/select56/candidates.csv) · [Účet](reports/select56/simulation.csv) · [Náklady](reports/select56/costs.csv) · [Kontrola](reports/select56/audit.json) · [Porovnání](reports/select56/comparison.json)

### Opakování výpočtů

Pokus 54 využívá dostupné celé dny z listopadu. Skript hold54.py potřebuje uložený původní snímek prvních 19 dní v reports/depth54/first19. Při přidání dalších dní se rozšíří druhá skupina. Pokusy 55 a 56 používají archiv a kontrolní modely z pokusů 51 a 53.

```powershell
python depth54.py
python review54.py
python sensitivity54.py
python hold54.py
python blocks54.py
.\.venv\Scripts\python.exe minute55.py
python review55.py
python funnel55.py
.\.venv\Scripts\python.exe select56.py
python review56.py
```
