# USDC · Co rozhoduje o výsledku nákupu

20. prosince 2026 · Binance Spot · výhradně virtuální obchody

**Závěr pro vývoj**  
Oddělení cenového pohybu a objemu zatím nepomohlo ke zisku. Odhad nákladů se dá podstatně zpřesnit. Pro další test má největší smysl ověřit, zda dokážeme včas poznat, kdy se vůbec vyplatí podstoupit riziko nákupu. Při srovnání párů je třeba měřit i výsledek na stejnou částku. Menší plnění se ve ztrátovém období může jevit jako lepší výběr měny.

## Pokus 42 · Dva samostatné odhady

[Plán](plan42.json) · [Výsledky](reports/split42/simulation.csv) · [Náklady](reports/split42/costs.csv) · [Přesnost předpovědí](reports/split42/calibration.csv)

Pro každý z 23 měsíců se na historických minutových datech USDC učily dva modely. Jeden předpovídá proveditelnou část pokynu na 125 USDC. Druhý odhaduje pohyb mezi nákupem a prodejem před náklady. Při jeho trénování má příklad váhu podle realizované části nákupu. Při rozhodování se používá pouze odhad objemu. Všechny ostatní podmínky včetně 33 vstupů a průběžného prodeje odpovídají [pokusu 40](USDC40.md). Veškeré pozice skončily během dne UTC.

| USDC od ledna 2025 do listopadu 2026 | Obchody | Čistý výsledek | Leden až listopad 2026 | Bez tří nejlepších dní | Největší propad |
|---|---:|---:|---:|---:|---:|
| 40 původní | 636 | −59,05 | −45,09 | −88,47 | 0,85 % |
| 42 základ | 426 | −55,48 | −51,33 | −94,90 | 0,78 % |
| 42 tři minuty prodlevy | 425 | −67,17 | −33,36 | −101,27 | 0,81 % |
| 42 dražší a menší plnění | 426 | −117,93 | −69,46 | −153,65 | 1,33 % |

Z počátečních 10 000 USDC v základu zůstalo 9 944,52. Pohyb ceny přinesl 72,22 USDC, poplatky činily 85,13 a skluz 42,57 USDC. V roce 2026 byl pohyb cen sám o sobě ztrátový (−5,64 USDC). Při přenosu modelu na USDT skončil základ na −63,50 USDT. [Přepočet podle původních archivů](reports/split42/audit.json) ověřil 2 533 provedených obchodů v šesti scénářích. Žádný scénář nesplnil podmínky.

U všech 1 720 čtvrthodin s kladným nejvyšším skóre 42 činilo odhadované průměrné plnění 82,16 % a simulované 82,81 %. U jednotlivých příležitostí byla průměrná absolutní chyba 11,36 procentního bodu. Odhadovaný hrubý pohyb vážený očekávaným plněním dosáhl +0,616 %, simulovaný pohyb vážený skutečně přiděleným objemem jen +0,101 %. Průměrná čistá předpověď na původní rozpočet byla +0,258 %, výsledek −0,165 %. Tyto hypotetické příležitosti se překrývají, proto se jejich výsledky nesčítají do výnosu účtu.

## Pokus 43 · Odhad nákladů z knihy

[Plán](plan43.json) · [Před rozhodnutím](reports/panel43/features.csv) · [Pozdější výsledky](reports/panel43/outcomes.csv) · [Chyby podle páru](reports/panel43/errors.csv)

Za 1. až 7. listopad 2026 jsme zkontrolovali 5 376 čtvrthodin napříč osmi páry. V 5 053 případech byla těsně před rozhodnutím použitelná kniha, v 5 020 i změna nerovnováhy za posledních 30 sekund. Vstupy zachycují stav přijatý nejpozději 1 ms před rozhodnutím. Do výstupů se promítá až kniha po 60 sekundách a po dalších 15 minutách. Vyřazujeme mezery, přechody přes půlnoc a stav starší než tři sekundy. Kvalitu celého úseku ověřujeme zpětně. V živém provozu předem nevíme, zda bude dostupná i kniha při prodeji.

Předpokládáme 125 USDC, modelový poplatek 0,10 % za každou stranu a plnění podle viditelných cen a množství. Rozpětí cen platíme přímo při průchodu knihou. Náklad měříme jako růst středu mezi nabídkou a poptávkou potřebný k pokrytí všech těchto nákladů. Posun ceny během čekání na nákup není součástí tohoto měřítka. Viditelná objednávka může před provedením zmizet.

Původní porovnání zahrnovalo 5 031 pozorování s dostupnou knihou před rozhodnutím i po minutě. Průměrná absolutní chyba pevného nákladu byla 8,48 bazického bodu, chyba poslední známé knihy 0,40 bodu. Další kontrola přidala medián za předchozích 24 hodin u stejného páru. Při stejném pokrytí všech tří variant vyšlo následující srovnání. Jeden bazický bod je 0,01 %.

| Náklady pro 4 925 případů | Průměrný náklad v bodech | Chyba pevné hodnoty | Chyba mediánu | Chyba poslední knihy |
|---|---:|---:|---:|---:|
| Okamžitý nákup a prodej po minutové prodlevě | 21,57 | 8,50 | 0,34 | 0,39 |
| Prodej 15 minut po nákupu | 21,58 | 8,48 | 0,32 | 0,40 |

Medián měl ve druhém srovnání menší chybu na všech osmi párech. Samostatný výpočet z původních souborů potvrdil [5 076 cenových kontrol](reports/panel43/audit.json) po minutové prodlevě včetně případů bez dostupných vstupů. Jeden týden nestačí ke změně dlouhodobých předpokladů. Tento časový horizont slouží výhradně k měření nákladů.

## Pokus 44 · Výběr páru a okamžiku

[Plán](plan44.json) · [Srovnání a intervaly](reports/attribution44/paired.csv)

Srovnáváme nejlepší kladně hodnocený pár se zbývajícími sedmi v téže čtvrthodině. Pro načasování porovnáváme výsledek celého trhu ve vybraných okamžicích se stejnou denní dobou v předchozích 28 dnech. Vše je měřeno na původní rozpočet. Po prvním výpočtu jsme navíc rozložili rozdíl na efekt ceny a objemu. Obě strany každé dvojice jsme přepočetli na menší z jejich realizovaných částek při zachování původních výstupů. Tento objem je znám až zpětně.

| Model a období | Příležitosti | Čistý výsledek na příležitost v bodech | Náskok před jinými páry | Z toho při stejném objemu | Rozdíl v načasování |
|---|---:|---:|---:|---:|---:|
| 40 celé období | 2 384 | −11,44 | +8,79 | +4,27 | −0,48 |
| 40 leden až listopad 2026 | 925 | −7,88 | +7,27 | +0,24 | +0,03 |
| 42 celé období | 1 720 | −16,46 | +2,25 | +1,90 | +1,07 |
| 42 leden až listopad 2026 | 603 | −17,77 | −6,24 | −4,52 | +2,00 |

Při 5 000 opakovaných výběrech 28denních bloků vychází pro cenovou výhodu modelu 40 v roce 2026 rozpětí mezi 2,5. a 97,5. percentilem od −2,57 do +4,27 bodu. Spolehlivý náskok z toho nevyplývá. Ani dodatečné odebrání skluzu při stejných množstvích a poplatcích nedává v průměru kladný výsledek za celé období. U modelu 40 vychází −5,15 bodu a u modelu 42 −8,19 bodu.

**Další kontrola**  
U nových modelů zvlášť porovnat výběr okamžiku, výběr páru a efekt objemu. Všechny výše uvedené měsíce již sloužily vývoji. Konečné ověření vyžaduje nové období bez dolaďování podle jeho výsledků.

### Opakování výpočtů v kořeni projektu

```powershell
.\.venv\Scripts\python.exe split42.py
python review42.py
python panel43.py
python review43.py
python attribution44.py
```

Přepočet knih použije všechny v té době dokončené bloky, takže se po rozšíření archivu výsledky mohou změnit.
