# Kdy prodat ztrátovou pozici a kdy počkat na zotavení

20. prosince 2026 · Binance Spot · historické simulace · leden 2025 až listopad 2026

**Model 53 s dřívějším prodejem a omezením opakovaných nákupů vydělal 5,77 USDC za 699 dní na účtu o 10 000 USDC.** Bez tří nejlepších dní ztratil 21,17 USDC. V roce 2026 do konce listopadu ztratil 5,69 USDC. Na dvou dalších strategiích nový prodej výsledky zhoršil. Žádná varianta nesplnila podmínky nasazení.

## Výsledky na virtuálním účtu

Částky jsou v USDC po započtení poplatků, skluzu a dostupného objemu. Každý sloupec znamená samostatné přehrání účtu s nejvýše jednou pozicí. Všechny pokusy používaly stejné nabídky ke vstupu v rámci daného řádku.

| Výběr nákupů | Původní prodej | Vždy prodat při poklesu | Model, další nákup povolen | Model, další nákup odložen |
|---|---:|---:|---:|---:|
| 53 · porovnání s podobnými ztrátami | +1,61 | −19,03 | −3,99 | +5,77 |
| 56 · minutové údaje při výběru | −15,92 | −15,24 | −19,41 | −20,87 |
| 40 · častější obchodování | −59,05 | −190,23 | −72,80 | −70,06 |

U modelu 40 mechanické prodeje vedly k zastavení účtu na limitu 2% propadu. Zbývající dny do konce testu účet neobchodoval.

### Co změnilo výsledek modelu 53

1. Z původních 96 obchodů se u 71 objevil varovný signál. Model zvolil dřívější prodej u 19. Ve 12 případech pomohl a v sedmi uškodil. Tři výdělečné obchody se změnily na ztrátové a jeden původně nevýdělečný skončil v zisku. Při zachování všech původních vstupů a částek by výsledek vzrostl na +5,75 USDC.
2. S volným návratem do trhu se uskutečnilo 108 obchodů. Na 94 společných vstupech se výsledek změnil o −3,25 USDC. Vynechání dvou vstupů přidalo 3,92 USDC a 14 nových vstupů prodělalo dohromady 6,27 USDC. Například 3. února 2025 se bot do LINK vrátil v 01.30 UTC a prodělal 11,26 USDC. Původní nákup v 01.45 by také prodělal, a to 9,46 USDC.
3. V následném pokusu 58 jsme po předčasném prodeji dál sledovali cenu prodané měny. Další nákup byl možný od první čtvrthodiny následující po původním signálu pro prodej. Bot vynechal 27 návrhů k nákupu. Zůstalo 96 původních vstupů s částkami podle aktuálního kapitálu. Rozdíl proti původnímu výsledku byl +4,16 USDC. Při 5 000 výběrech 28denních bloků vychází orientační 95% interval od −7,21 do +17,18 USDC.

| Model 53 s odloženým návratem | Celkem | Leden až listopad 2026 | Bez tří nejlepších dní |
|---|---:|---:|---:|
| Běžné náklady | +5,77 | −5,69 | −21,17 |
| Prodleva tři minuty | +3,97 | −4,73 | −23,77 |
| Nižší objem a vyšší skluz | +0,93 | −1,01 | −21,38 |

Při běžných nákladech účet obchodoval jen 36 dní, ze 96 obchodů bylo 37 ziskových. Největší propad hodnoty účtu od průběžného maxima byl 0,255 %. V každém obchodu mohl bot využít nejvýše 1,25 % hodnoty účtu, do 125 USDC. Výnos celého účtu byl za sledované období přibližně 0,058 %. Výsledky patří do vývoje. Podnětem ke zkoušce 58 byl výsledek pokusu 57 na stejných datech.

[Plán 57](plan57.json) · [Plán 58](plan58.json) · [Stejné nákupy](reports/exit57/fixed.csv) · [Rozdíly vstupů](reports/exit57/entry_changes.csv) · [Účty 57](reports/exit57/simulation.csv) · [Účty 58](reports/wait58/simulation.csv) · [Intervaly](reports/wait58/compare.csv) · [Vynechané nákupy](reports/wait58/blocked.csv)

## Co se model učil

Z archivu [pokusů 51 až 53](USDC53.md) jsme vybrali vyplněné virtuální nákupy. Každých pět minut od rozhodnutí o nákupu kontrolujeme poslední uzavřenou minutovou cenu. Při prvním poklesu alespoň o 0,3 % proti nákupní ceně před poplatky má model jednu možnost vystoupit. Původní pravidla prodeje mají při souběhu přednost. Obě varianty prodeje počítají s prodlevou, omezenou likviditou a částečnými plněními. Veškerý neprodaný zůstatek na konci dne má v testu nulovou hodnotu.

První trénink měl 344 213 příkladů za 1 089 dní. Každé čtvrtletí se model LightGBM učil z dostupné historie s vynecháním posledního dne před testem. Z 23 údajů vyhodnocoval průběh pozice, nabídnutý a skutečně využitý kapitál, pohyb bitcoinu i dalších měn a objemy uskutečněných obchodů. Kniha objednávek součástí tohoto testu nebyla. Cílem byl rozdíl čistých výsledků mezi časným prodejem a původním prodejem. Kladný odhad spustil pokyn.

Z 219 488 testovacích příkladů po poklesu by 25 949 při původním prodeji skončilo v zisku. Model doporučil prodat 111 931 pozic. Pomohl u 64 476, ale 11 918 původních výher by změnil na nevýdělečné obchody. Průměrný rozdíl přes všechny příklady činil +0,338 bazického bodu z modelové částky 125 USDC. Pouhých 15 rozhodnutí u případů s nedokončeným prodejem přispělo +0,173 bodu. U případů s úplným prodejem v obou větvích zbylo +0,165 bodu s orientačním intervalem od −0,313 do +0,639. Příklady se překrývají, proto z nich nelze sečíst výnos účtu.

Nezávislý přepočet ze 360 měsíčních archivů ověřil 11 886 obchodů v 54 scénářích, 5 015 rozhodnutí modelu a 1 580 vynechaných návrhů. Stejné obchody se mezi scénáři opakují. Tyto kontroly ověřují výpočet a načasování.

[Výsledky po čtvrtletích](reports/exit57/folds.csv) · [Složení příkladů](reports/exit57/inventory.csv) · [Vliv neprodaného zůstatku](reports/exit57/residual.csv) · [Kontrola](reports/exit57/audit.json)

## Další vývoj

Před dalším laděním prodeje má smysl ověřit, zda první výběr nákupů vydělává po nákladech i mimo několik výjimečných dní. Navazující test by měl při tréninku oddělit běžný výsledek od rizika nedokončeného prodeje. Při hodnocení účtu musí nadále zahrnout všechny zůstatky. Novější data ponecháme pro samostatné ověření.

### Opakování po přípravě archivu a výchozích účtů

```powershell
python exit57.py
.\.venv\Scripts\python.exe train57.py
.\.venv\Scripts\python.exe replay57.py
.\.venv\Scripts\python.exe wait58.py
.\.venv\Scripts\python.exe audit57.py
python review57.py
python -m unittest test_exit57
```
