# Přinesl obchodní objem na dvou trzích více výnosných dní?

20. prosince 2026 · Binance Spot USDC · vývojové simulace od 1. ledna 2025 do 30. listopadu 2026

**Model našel návrhy ve 142 ze 699 dní, ale účet přišel o 209,97 USDC z 10 000.** Ochrana zastavila nové vstupy 3. února 2025 po 41 obchodech. Žádná větev nesplnila podmínky nasazení. [Virtuální účet 86](reports/forward86/stav.md) dál sleduje původní model.

## Pokus 89 · Rozhodnutí mezi hotovostí a dvěma velikostmi

Každou čtvrthodinu jsme pro osm měn porovnali čistý odhad při nákupu za 125 a 1 000 USDC. První model se učil výsledek menší částky, druhý dodatečný přínos navýšení o 875 USDC. Odhady vycházejí z [minutových simulací 88](USDC88.md). Při tréninku se výsledek na jednotku plánované částky dělil relativním ATR z uzavřených svíček s dolní hranicí 0,003. Před rozhodnutím jsme odhad převedli zpět na USDC. Vstup vyžadoval kladný odhad po nákladech. Při poklesu hotovosti pod 10 000 se částka poměrně snížila. Platila jediná pozice, nejvýše 1 % odpovídajícího obratu v běžném scénáři, kontrola rizika po každé minutě, poplatek 0,10 % a skluz 0,05 % na každé straně.

Kontrolní větev dostala 33 dosavadních vstupů. Nová pracovala se 106 vstupy včetně pohybu, návratu od minima, vzdálenosti od maxima, směru zobchodovaného objemu, obratu a počtu aktivních minut na USDC i USDT za poslední 1, 5, 15 a 60 minut. Sledovala i odchylku od ostatních měn. USDT sloužilo jen jako zdroj informací. Trénink začínal 2. dubna 2024 a před každým vyhodnocovaným čtvrtletím vynechal celý poslední den. Všechny výsledky jsou ze známého vývojového období.

| Účet s ochranou po dosažení 2% propadu | Dny s nákupem | Obchody | Čistý výsledek | Zpoždění 3 minuty | Horší likvidita | Největší propad v běžném scénáři |
|---|---:|---:|---:|---:|---:|---:|
| Původní vstupní údaje, dvě částky | 17 | 55 | −310,00 | −150,17 | −310,67 | 3,72 % |
| Nové údaje, dvě částky | 14 | 41 | −209,97 | −197,08 | −216,98 | 2,26 % |
| Nové údaje, jen 125 | 42 | 142 | +9,82 | −17,47 | −16,36 | 0,41 % |

Ochrana se vztahuje na další vstupy. Ztráta z posledního obchodu může propad prohloubit. Větev se 125 USDC po novém přehrání bez tří nejlepších dní ztratila 35,83 USDC. Zpoždění a horší likvidita se testují odděleně.

### Co se stalo v běžných dnech

Pouze pro rozbor jsme samostatně přehráli celé období bez zastavení při propadu účtu, se stejnými prodeji. Nová varianta se dvěma částkami obchodovala ve 140 dnech. Na 312 obchodech vydělala hrubého 27,84 USDC, poplatky činily 314,91 a skluz 157,46. Čistý výsledek byl −444,52 USDC při propadu 5,54 %. Kontrola ztratila 446,54 USDC.

Mimo 39 dní, ve kterých navrhoval nákup původní model 81, provedla nová varianta 151 obchodů. Hrubá ztráta činila 80,84 USDC, po nákladech 298,85 USDC. Při samostatném přehrání pouze těchto ostatních dní se zapnutou ochranou došlo k zastavení 12. září 2025 při ztrátě 179,80 USDC. Informaci o budoucích aktivních dnech používáme jen při zpětném vyhodnocení.

[Plán 89](plan89.json) · [Přehled 27 simulací](reports/flow89/simulation.csv) · [Náklady](reports/flow89/costs.csv) · [Kontrola modelů](reports/flow89/verified.json) · [Kontrola obchodů](reports/flow89/audit.json)

## Pokus 90 · Proč model upřednostnil větší obchod

Po zjištění ztráty jsme rozdělili 312 obchodů z celého běžného scénáře bez zastavení podle předpovědi před vstupem. Výsledky nejsou simulací účtu, který by některou skupinu přeskočil. Takový účet by měl jiné navazující obchody.

| Vybraný nákup | Obchody | Ziskové | Hrubě | Čistě |
|---|---:|---:|---:|---:|
| 125 USDC | 48 | 22 | −3,40 | −16,11 |
| 1 000 USDC, kladný odhad obou částek | 58 | 32 | +322,80 | +194,23 |
| 1 000 USDC, kladný odhad jen větší částky | 206 | 69 | −291,56 | −622,64 |

Poslední skupinu jsme znovu ocenili při stejných časech za pevné částky 125 a 1 000 USDC. V obou případech vydělalo stejných 69 obchodů. Celková ztráta jednotlivých vstupů vzrostla z 96,71 na 638,46 USDC. Z rozdílu vysvětluje 541,22 USDC větší nakoupené množství při stejném procentním výsledku, 0,53 USDC změna cen prodeje při vyšším objemu. Skutečná částka v simulovaném účtu klesala s hotovostí, proto se součet při pevné částce liší od výsledku v tabulce.

Minutová simulace připisuje oběma částkám stejnou průměrnou nákupní cenu. Odlišit se mohou množstvím, délkou prodeje a případným nedoprodaným zůstatkem. V celém souboru 525 648 příležitostí přešel nekladný výsledek do zisku jen v 1 022 případech. Vztah se může při přehrávání jednotlivých transakcí lišit. Předpověď většího očekávaného výnosu může být ovlivněna i tím, při jakém budoucím objemu by se objednávka naplnila.

Z 58 obchodů s kladnými odhady obou částek pouze čtyři připadly mimo původních 39 dní. Pouhé odstranění nesouhlasných odhadů proto samo o sobě nedokládá přínos pro běžné dny. Příští výzkum má oddělit odhad změny ceny od dostupného množství a nákladů na provedení. Nejdříve ověřit, že předpověď směru přináší dostatečný hrubý výnos na nových pozorováních.

[Plán 90](plan90.json) · [Porovnání při stejných vstupech](reports/explain90/matches.csv) · [Skupiny a náklady](reports/explain90/totals.csv) · [Změny znaménka na celém trhu](reports/explain90/grid.csv)

### Kontroly a opakování

Znovunačtení 32 modelů potvrdilo shodu 2 102 592 odhadů, včetně obou velikostí a obou sad vstupů. Patnáct kontrolních řezů na hranicích měsíců a uvnitř dní reprodukovalo nové vstupy pouze z údajů uzavřených před rozhodnutím. Ze 108 měsíčních souborů jsme zkontrolovali 3 834 simulovaných obchodů napříč scénáři a 56 neprovedených nákupů.

```powershell
python flow89.py
.\.venv\Scripts\python.exe -E -s train89.py
.\.venv\Scripts\python.exe -E -s check89.py
python replay89.py
python audit89.py
python explain90.py
python -m unittest test_flow89
```
