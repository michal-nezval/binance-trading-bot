# Dokáže bot předem poznat nejvýnosnější procento obchodů?

20. prosince 2026 · Binance Spot · historické simulace

**Velké výhry dokázal model vyhledat častěji, po nákladech však prodělal.** Navíc většinu mimořádně výnosných signálů vyslal v době, kdy už držel jinou nebo stejnou měnu. Ani jedna z obou nových variant nesplnila podmínky nasazení.

## Knihovna pro další učení

Z [dat pokusu 51](USDC53.md) jsme použili všech 1 345 328 simulovaných příležitostí v osmi měnách od začátku roku 2022 do konce listopadu 2026. Do března 2024 pocházejí z USDT, potom z USDC. Každou čtvrthodinu jsme simulovali samostatný nákup do 125 jednotek měny účtu. Prodej při dvou po sobě jdoucích poklesech, ztrátě alespoň 3 % nebo konci dne podle [pravidel 40](plan40.json) nevyžaduje znalost budoucího maxima. Vstupy zahrnují 34 údajů o cenách, trendu, kolísavosti, objemu, aktivitě kupujících, BTC a zbytku trhu. Kniha objednávek pro celý vzorek chybí.

Před každým čtvrtletím model dostal jen minulost s jednodenní mezerou. Hranici velké výhry určoval 99. percentil dosavadních čistých výsledků v poměru k plánované částce. Velkou ztrátu určuje stejně velký pokles nebo neprodaný zůstatek. Ostatní příklady včetně neuskutečněných nákupů zůstaly v tréninku. Hranice se pohybovala od 3,14 % při prvním tréninku po 2,88 % při posledním.

Poslední trénink do 29. září 2026 zahrnoval 1 298 704 příležitostí. Z nich 12 988 mimořádných výher připadalo na 801 dní. Ve skupině velkých ztrát a neuzavřených pozic bylo 10 313 případů. Obě skupiny jsme vyexportovali samostatně od běžných příkladů. Soubory spojuje měna účtu, čas UTC a aktivum. Výsledek ani trénovací váha nesmí být vstupem při nákupu.

[Okolnosti před nákupem](reports/weights69/contexts.csv) · [Výsledky a váhy](reports/weights69/outcomes.csv) · [Počty a kontrolní součty](reports/weights69/library.json) · [Úplná data včetně běžných příkladů](data/examples51/dataset.npz)

## Pokus 68 · Nejvýnosnější procento

Změnili jsme pouze hranice tříd proti původnímu modelu 51. Mezi 525 648 příležitostmi při vyhodnocení od ledna 2025 do listopadu 2026 bylo 3 035 mimořádných výher (0,58 %). Mezi 5 259 příležitostmi s nejvyšším odhadem pravděpodobnosti výhry jich bylo 343 (6,52 %). Ve stejné skupině se ale vyskytlo i 280 velkých ztrát nebo zůstatků. Průměrný čistý výsledek skupiny byl −0,173 % z plánované částky. Původní model 51 zachytil ve vlastním stejně velkém výběru 348 mimořádných výher. Žebříček vznikl po skončení čtvrtletí pouze pro vyhodnocení.

Pro simulovaný účet vybíráme v každém okamžiku nejlepší měnu s kladným očekávaným výsledkem a vyšší pravděpodobností velké výhry než velké ztráty. Dokud je pozice otevřená, další nákup neprovádíme.

| Návrhy modelu 68 | Celkem | Mimořádné výhry | Velké ztráty či zůstatky |
|---|---:|---:|---:|
| Virtuální vstup | 163 | 13 | 11 |
| Již držel stejnou měnu | 222 | 35 | 7 |
| Již držel jinou měnu | 199 | 8 | 9 |
| Všechny návrhy | 584 | 56 | 27 |

Například 6. 2. 2026 v 06.45 UTC bot nakoupil XRP. Včetně tohoto vstupu připadlo na tutéž pozici 25 signálů s mimořádně ziskovým výsledkem při samostatné simulaci. Nelze je sčítat. Při skutečném pořadí simulovaných nákupů přineslo 13 největších výher +81,80 USDC, 11 mimořádných ztrát −60,81 a zbývajících 139 obchodů −58,30.

[Plán 68](plan68.json) · [Tréninková období](reports/tails68/models.csv) · [Rozpoznání](reports/tails68/recognition.csv) · [Překryv signálů](reports/tails68/overlap.csv) · [Účty](reports/tails68/simulation.csv) · [Kontrola](reports/tails68/audit.json)

## Pokus 69 · Omezení vlivu opakovaných výher a ztrát

V rámci každého tréninku jsme každé kombinaci měny a dne s velkou výhrou přiřadili stejnou celkovou váhu rozdělenou mezi její výhry. Totéž jsme provedli pro velké ztráty. Celková váha každé třídy se zachovala. Jeden den může zahrnovat i několik různých pohybů. Způsob vážení jsme zvolili po rozboru 68 a zkoušíme ho na stejné historii.

| Účet USDC od 10 000 za 699 dní | Obchody | Ziskové | Čistý výsledek | 2026 do listopadu | Bez tří nejlepších dní | Max. propad |
|---|---:|---:|---:|---:|---:|---:|
| 51 původní hranice 1 % z částky | 102 | 42 | −5,32 | −4,40 | −27,55 | 0,286 % |
| 68 nejvýnosnější 1 % případů | 163 | 64 | −37,30 | −8,46 | −71,38 | 0,553 % |
| 69 upravené váhy | 470 | 179 | −138,97 | −48,07 | −166,56 | 1,527 % |

Hrubý výsledek u modelu 68 byl +15,06 USDC před poplatky 34,91 a skluzem 17,45. U modelu 69 vyšlo +17,48 před poplatky 104,30 a skluzem 52,15. Při tříminutovém zpoždění skončily na −29,46 a −158,38 USDC. Při nižší účasti a vyšším skluzu na −57,66 a −194,52 USDC. V posledním případě se účet 69 zastavil při překročení limitu propadu 2 %.

Orientační 95% interval výsledku při 5 000 výběrech 28denních bloků je u 68 od −84,89 do +3,88 USDC a u 69 od −263,07 do −34,93. Jde o vývojová data používaná opakovaně. Plnění vychází z minutových svíček jako u modelu 51. [Přehrání jednotlivých transakcí](USDC67.md) se týká samostatné strategie. Testy kontrolují šest scénářů každého modelu a znovu počítají provedené nákupy a prodeje ze zdrojových minutových dat.

[Plán 69](plan69.json) · [Rozpoznání](reports/weights69/recognition.csv) · [Překryv](reports/weights69/overlap.csv) · [Účty](reports/weights69/simulation.csv) · [Náklady](reports/weights69/costs.csv) · [Kontrola](reports/weights69/audit.json)

## Opakování po dokončení pokusu 51

```powershell
.\.venv\Scripts\python.exe tails68.py
.\.venv\Scripts\python.exe review68.py
python overlap68.py
.\.venv\Scripts\python.exe weights69.py
python library69.py
python -m unittest test_sequence67
```
