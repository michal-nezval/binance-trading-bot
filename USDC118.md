# Přináší společný signál modelu lepší čas nákupu?

**U hranice 60 % model překonal jednoduché načasování v šesti ze sedmi společných dní. Tři dny však vysvětlují celou výhodu.** U hlavní varianty s proměnnou hranicí se přínos nepotvrdil. Žádné pravidlo z testu se nenasazuje.

## Co jsme změnili

Zachováváme předpovědi ze [studie 117](USDC117.md) a měníme zvlášť čas nákupu a výběr měny. Při každém rozhodnutí se sleduje osm měn. Vstup může nastat, když alespoň čtyři měny vyhoví jedné z těchto podmínek.

- Jednoduché pravidlo čeká na pokles za posledních 15 minut nejméně o dvě směrodatné odchylky. Odchylku počítáme z logaritmických výnosů za posledních 16 uzavřených čtvrthodin včetně nejnovější, s minimem 0,003.
- Hlavní varianta používá hranici z předchozích 60 dní podle studie 117. Čtyři měny musí současně překonat 99. percentil dřívějších nejvyšších pravděpodobností.
- Průzkumná varianta sleduje pravděpodobnost alespoň 60 % u čtyř měn. Tuto hranici jsme zkoumali až po zhlédnutí dřívějších výsledků.

Každé ze tří pravidel kombinujeme se dvěma způsoby výběru jedné měny z osmi. Buď kupujeme měnu s největším poklesem v poměru k odchylce, nebo měnu s nejvyšším odhadem pravděpodobnosti růstu přesahujícího náklady. Každý účet může držet jen jednu pozici. Při rozdílném čase prodeje se tak mohou lišit také další vstupy.

## Virtuální účty

Čisté výsledky v USDC při běžném plnění včetně poplatků a skluzu. Obě období začínají s 10 000 USDC. Limit nákupu je 125 USDC. Ochranný výstup se spouští při propadu o 3 %, jinak se prodává po čtyřech hodinách.

| Vstup | Výběr měny | Listopad 2025 až březen 2026 | Duben až 19. prosinec 2026 |
|---|---|---:|---:|
| Jednoduchý | Největší pokles | −88,72 | −48,33 |
| Jednoduchý | Model | −61,90 | −45,78 |
| Proměnná hranice | Největší pokles | −5,02 | +10,21 |
| Proměnná hranice | Model | +0,65 | +3,68 |
| Alespoň 60 % | Největší pokles | Bez obchodů | +10,60 |
| Alespoň 60 % | Model | Bez obchodů | +17,67 |

Jednoduchý vstup byl aktivní 128 a 182 dní, hlavní varianta pouze 8 a 12 dní. U hlavní varianty po vynechání tří nejlepších dní v každém období zbylo −14,55 a −12,34 USDC. Při nižší likviditě vyšlo i se všemi dny −0,14 a −2,28 USDC. Podmínky pro další provoz nesplnila.

## Srovnání na společných dnech

Porovnáváme vždy stejný způsob výběru měny. Oběma účtům necháváme jejich vlastní nákupní časy. Jde o zpětný rozbor již provedených virtuálních obchodů. Informace, zda oba účty v daném dni obchodují, není předem dostupná.

| Hranice pro vstup, vybírá model | Společné dny | Jednoduchý vstup | Vstup podle modelu | Převaha modelu ve dnech |
|---|---:|---:|---:|---:|
| Proměnná, starší období | 7 | +4,36 | −3,43 | 2 ze 7 |
| Proměnná, novější období | 11 | +11,33 | +4,46 | 8 z 11 |
| Alespoň 60 %, novější období | 7 | +2,35 | +17,67 | 6 ze 7 |

U hranice 60 % činil rozdíl +15,32 USDC. Bez tří dní s největším rozdílem vychází −0,82 USDC. Při výběru největšího poklesu je převaha časování podobná (+15,14 USDC), po stejném druhu kontroly opět mizí (−2,66 USDC). Výběr podle budoucí shody dní nelze použít jako obchodní pravidlo.

## Srovnání ve stejných okamžicích

Ve stejných 16 okamžicích, kdy model při hranici 60 % zadal pokyn, jsme přepočítali stejný limit 125 USDC pro všechny měny. Průměrný čistý výsledek měny zvolené modelem činil +1,10 USDC, proti +0,59 USDC při výběru největšího poklesu a +0,43 USDC v průměru ostatních sedmi měn. Spodní hranice 95% intervalu rozdílu proti výběru podle poklesu je při výběru 28denních bloků nulová. U hlavní varianty vyšel průměr při výběru podle modelu nižší než podle poklesu v obou obdobích. Nemáme tak přenositelný důkaz o lepším výběru měny.

Při opakování kontroly s náhodným výběrem stejného počtu aktivních dní jednoduchého pravidla v každém měsíci dosáhlo výsledku hlavní varianty nebo vyššího 29,83 % výběrů ve starším období a 24,45 % v novějším. U dodatečné hranice 60 % to bylo 6 z 10 000 výběrů. Tento podíl není pravděpodobnost budoucí ziskovosti ani test nezávislý na předchozím hledání pravidel. Všechny signály pro hranici 60 % pocházejí z jediného období od října 2026.

## Ověření

Z minutových dat jsme znovu vypočítali všech 778 320 hodnot poklesu vztaženého k odchylce. Shodovaly se časy vstupních signálů i výběr měny. U obou variant ze studie 117 souhlasily pokyny, výsledky a kontrola bez tří nejlepších dní ve všech scénářích. Ke spuštění slouží ve virtuálním prostředí postupně `cross118.py` a `audit118.py`. Plán je v `plan118.json`, výsledky a podklady v `reports/cross118`. Testy spustí `python -m unittest test_cross118`.
