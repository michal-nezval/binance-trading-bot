# Kdy se vyplatí nakoupit po rozdílném pohybu stejné měny na USDC a USDT?

20. prosince 2026 · Binance Spot · historické simulace · leden 2025 až listopad 2026

**Minutová kontrola přinesla za 699 dní +18,47 USDC na účtu o 10 000 USDC.** To je +0,185 % za celé období. Bez tří nejlepších dní skončila na −5,64 USDC. Stejné časy nákupu s náhodným výběrem jiné dostupné měny přinesly v průměru +18,40 USDC. Přínos konkrétního výběru měny se neprokázal. Žádnou variantu jsme nenasadili.

## Pokusy 60 a 61 · Rozdíl mezi dvěma trhy

Každou minutu porovnáváme poslední uzavřenou cenu měny v USDC a v USDT. Obvyklý poměr obou cen ve stejném okamžiku odhadujeme mediánem logaritmů poměrů alespoň čtyř dalších měn. Do výpočtu zahrnujeme pouze měny s nenulovým obratem na obou trzích v poslední minutě. Návrh nákupu vznikne, pokud je sledovaná měna relativně levnější o více než součet běžných nákladů na nákup a prodej, přibližně 0,30 %. Při více kandidátech vybíráme největší rozdíl. Bot drží jednu dlouhou spotovou pozici. Zisk závisí na dalším vývoji ceny.

Při původním rozhodování každých 15 minut vznikly jen čtyři návrhy na USDC, dva uskutečněné nákupy a výsledek +8,90 USDC. Signál jsme poté vyhodnotili každou minutu bez změny prahu. Kontrola prodeje zůstala po 15 minutách od rozhodnutí o nákupu s nejzazším zahájením uzávěrky ve 23.30 UTC. Nový simulátor při omezení na čtvrthodiny reprodukoval původní obchody i výsledky všech šesti scénářů.

| Minutový model 61 | Obchody | Ziskové | Obchodní dny | Čistý výsledek | Leden až listopad 2026 | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| USDC, běžné náklady | 31 | 15 | 23 | +18,47 | +22,11 | −5,64 |
| USDC, prodleva tři minuty | 32 | 13 | 24 | +3,08 | +12,43 | −15,08 |
| USDC, nižší likvidita a vyšší skluz | 31 | 13 | 23 | +14,44 | +20,97 | −8,66 |
| USDT, obrácený signál, běžné náklady | 28 | 10 | 22 | −33,99 | −2,22 | −55,30 |

Částky jsou v měně daného účtu. Každý nákup je omezen 125 jednotkami a 1,25 % hotovosti. Nejhlubší propad hodnoty účtu USDC byl v běžném scénáři 0,278 %. V roce 2026 vzniklo jen pět obchodů. Jediný nákup SOL 6. února 2026 přinesl 14,54 USDC. Celý rok 2025 skončil na −3,64 USDC.

### Co přineslo zisk

Ze 7 708 060 použitelných srovnání vzešlo 87 návrhů na 24 dnech. Z toho 39 připadlo na 10. října a 16 na 3. února 2025. Návrhy vznikají i během otevřené pozice. U 86 se dal přepočítat rozdíl v okamžiku možného nákupu při minutové prodlevě. Medián se změnil z +0,440 % na −0,016 %. Nad náklady zůstalo jen devět. Tato pozdější měření slouží pouze ke kontrole.

Pro každé plnění jsme porovnali cenu s objemově váženou cenou stejné měny na druhém trhu, přepočtenou poměrem ostatních měn. V běžném scénáři USDC šel takto rozložit celý hrubý výsledek. Z pohybu referenční ceny pocházelo +22,89 USDC. Změna rozdílu mezi oběma cenami přidala +1,11 USDC. Modelové náklady odečetly 5,53 USDC. Referenční cena je odhad z minutových obchodů. Skutečné současné nabídky k nákupu tím nelze doložit.

### Kontroly po zjištění výsledku

- **Volba měny.** Při stejných 87 signálech jsme 1 000krát losovali jinou aktivní měnu a vždy přehráli celý účet. Výsledek modelu překonalo 495 účtů. Rozdíl proti průměru činil +0,07 USDC. Orientační 95% interval rozdílu při opakovaném výběru 28denních bloků vychází od −34,32 do +22,96 USDC.
- **Načasování.** Stejnou měnu a minutu dne jsme zkoušeli o jeden až 28 kalendářních dní dříve. Zachovali jsme podmínku aktivity obou trhů. Průměr byl −4,24 USDC, žádný běh nepřekonal původní výsledek. Jeden se zastavil kvůli neprodanému zůstatku. Orientační interval rozdílu oproti průměru kontrol je −15,53 až +65,82 USDC. Posuny sdílejí historii a nenahrazují nezávislé ověření.

[Plán 60](plan60.json) · [Plán 61](plan61.json) · [Čtvrthodiny](reports/relative60/simulation.csv) · [Minuty](reports/minute61/simulation.csv) · [Časy nákupů](reports/minute61/trades.csv) · [Změna rozdílu](reports/minute61/decay.csv) · [Rozklad výnosu](reports/minute61/totals.csv) · [Jiné měny](reports/minute61/alternatives.json) · [Jiné dny](reports/minute61/calendar.json)

## Pokus 59 · Riziko nedokončeného prodeje

U častěji obchodující strategie 40 jsme odhad běžného čistého výnosu oddělili od rizika neprodané pozice. První model se učil i z neuskutečněných nákupů a částečných plnění, pokud den skončil bez zůstatku. Druhý odhadoval pravděpodobnost zůstatku z času, obratu, počtu obchodů, nákupního tlaku, volatility a měny. Oba se přetrénovaly každý měsíc na nejvýše 365 předchozích dnech s vynecháním posledního dne. Do odhadu jsme zahrnuli průměrný výsledek neuzavřených obchodů z tréninku. Při simulaci měl neprodaný zůstatek nulovou hodnotu a zastavil účet.

| Varianta na USDC | Obchody | Výsledek za 699 dní | Leden až listopad 2026 | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Původní 40 | 636 | −59,05 | −45,09 | −88,47 |
| Běžný výnos bez započtení rizika | 718 | −39,86 | −38,00 | −82,32 |
| Výnos se započtením rizika | 682 | −32,12 | −38,37 | −87,66 |

Ze 525 648 hypotetických vstupů mělo 54 neprodaný zůstatek. V nejrizikovějším procentu jich model zachytil 12, samotný čas tři. Celkový počet však odhadl na 101. Proti historické četnosti zlepšil logaritmickou ztrátu, ale mírně zhoršil průměrnou čtvercovou chybu pravděpodobností. Ani u jedné ze tří variant se skutečně zvolený nákup v běžné simulaci nedostal do potíží s nedokončeným prodejem. Přínos samotného započtení rizika +7,74 USDC má při porovnání stejných kalendářních dní orientační 95% interval od −12,67 do +38,74 USDC.

[Plán 59](plan59.json) · [Odhady rizika](reports/settle59/risk.csv) · [Vybrané návrhy](reports/settle59/proposals.csv) · [Simulace](reports/settle59/simulation.csv) · [Porovnání](reports/settle59/comparison.json)

## Ověření a pokračování

Ze zdrojových archivů jsme ověřili 7 072 obchodů u obou nových variant pokusu 59, dále 15 v pokusu 60 a 178 v pokusu 61. Pokusy sdílejí vývojová období. Pro další test načasování má smysl oddělit prudký plošný propad trhu a následný návrat od rozdílu mezi cenami USDC a USDT. Výsledek musí přežít vynechání nejsilnějších dní i prodlevu.

```powershell
$env:OPENBLAS_NUM_THREADS="1"
.\.venv\Scripts\python.exe settle59.py
python review59.py
python relative60.py
python -c "from relative60 import OUT,sources; from replay40 import replay; from verify40 import main; replay(OUT,sources()); main(OUT)"
python minute61.py
python audit61.py
python peers61.py
python timing61.py
python -m unittest test_settle59 test_minute61
```
