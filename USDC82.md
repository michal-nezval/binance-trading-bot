# Dokáže bot poznat další velkou výhru podle podobných obchodů?

20. prosince 2026 · Binance Spot · vývojové simulace · 1. ledna 2025 až 30. listopadu 2026

**Filtr podle minulých obchodů snížil čistý zisk z 65,84 na 35,06 USDC.** Bez tří nejlepších dní skončily obě varianty ve ztrátě. Žádná nesplnila podmínky nasazení. Výsledky zachycují celých 699 dní, počáteční účet činil 10 000 USDC. Jedna pozice smí využít nejvýše 125 USDC a 1,25 % volných peněz.

## Pokus 82 · Co předcházelo úspěchu i neúspěchu

V [knihovně 51](USDC53.md) máme 1 345 328 samostatně simulovaných příležitostí v osmi měnách od začátku roku 2022 do konce listopadu 2026. Do března 2024 je zdrojem USDT, poté USDC. [Model 68](USDC69.md) se už učil poznat nejvýnosnější procento. V nejvýše hodnoceném procentu našel 343 mimořádných výher a zároveň 280 velkých ztrát nebo neuzavřených pozic. V tomto pokusu jsme vyzkoušeli, co lze vyčíst z jednotlivých podobných případů.

1. U každého návrhu modelu 81 porovnáváme 32 údajů dostupných před nákupem, včetně vývoje ceny, trendu, volatility, objemů, podílu aktivních nákupů a chování BTC. Pro celou historii chybí kniha objednávek.
2. Na začátku každého čtvrtletí zmrazíme historii s jednodenní mezerou. U každého aktiva vydělíme hodnoty směrodatnou odchylkou z jeho minulosti. Historické příklady vybíráme podle euklidovské vzdálenosti, bez znalosti výsledku. Z jednoho dne může hlasovat jediná nejbližší situace stejného aktiva.
3. Teprve u 20 nejbližších dnů načteme čistý výsledek simulace 51 s původním čtvrthodinovým výstupem. Velká výhra znamená dosažení 99. percentilu z celé tehdy dostupné historie. Velká ztráta znamená překročení téže hranice dolů nebo neprodaný zůstatek. Návrh projde, když výher této velikosti je více a průměr všech 20 výsledků je kladný. Běžné výsledky i nulová plnění se započítávají.
4. V testu nakupujeme podle pravidel 81 s minutovou kontrolou rizika. I při několika kladných signálech smí být otevřená jen jedna pozice. Hlavním srovnáním v pokusu 82 je přímý odhad, který v 81 dopadl lépe. Stejné období jsme opakovaně použili pro vývoj.

Obě větve nabídly dohromady 507 různých příležitostí. Ve 306 případech se u podobných situací vyskytly oba extrémy. Celkem prošlo 199 návrhů. V hlavní větvi prošlo 166 ze 425 a po zohlednění otevřených pozic vzniklo 79 obchodů.

| Model a běžné náklady | Aktivní dny | Obchody | Čistý výsledek | 2026 do listopadu | Bez 3 nejlepších dní | Max. propad |
|---|---:|---:|---:|---:|---:|---:|
| 81 přímý odhad | 39 | 128 | +65,84 | +12,91 | −1,55 | 0,412 % |
| 82 přímý odhad a podobnost | 24 | 79 | +35,06 | +19,16 | −9,05 | 0,340 % |
| 81 včetně ceny čekání | 35 | 104 | +44,11 | +12,13 | −11,91 | 0,534 % |
| 82 včetně ceny čekání a podobnosti | 19 | 58 | +31,99 | +19,03 | −1,10 | 0,400 % |

Všech devět obchodů hlavní větve 82 v roce 2026 připadá na 5. a 6. února. Při zpoždění tři minuty vyšlo za celé období +20,57 USDC, při nižší účasti a vyšším skluzu +24,01. Po vynechání tří nejlepších dní vyšlo −16,35 a −15,50 USDC.

**Kam se zisk ztratil?** Padesát společných vstupů přineslo téměř stejně, asi 56,50 USDC. Filtr odmítl 75 původních obchodů s celkovým ziskem 14,06 USDC. Otevřel tím prostor pro 29 jiných obchodů se ztrátou 21,44 USDC. Ty zablokovaly tři původní ztrátové vstupy za −4,71 USDC. [Úplný rozklad](reports/analog82/changes.csv)

V 1 000 náhodných výběrech jsme v každém čtvrtletí ponechali stejný počet návrhů a znovu přehráli účet. Medián vyšel +5,98 USDC. Filtr překonal 801 výběrů, požadovali jsme alespoň 950. Orientační 95% interval rozdílu proti 81 z 5 000 výběrů 28denních bloků sahá od −86,38 do +20,45 USDC. Výsledky zatím nedokládají spolehlivou výhodu. Další test má rozlišit přínos výběru konkrétní měny od obecného růstu trhu ve stejném okamžiku a následně ověřit směr pohybu na nových datech z knihy objednávek.

[Plán 82](plan82.json) · [Návrhy](reports/analog82/decisions.csv) · [10 140 přiřazení k historii](reports/analog82/matches.csv) · [Účty](reports/analog82/simulation.csv) · [Náhodné výběry](reports/analog82/random.csv) · [Intervaly](reports/analog82/intervals.csv) · [Ověření 410 obchodů](reports/analog82/audit.json)

## Jak vzniklo srovnání

**80 · Rezerva na náklady.** U původních 451 vstupů přímého modelu 79 byl průměrný odhad +0,183 % z plánované částky a výsledek při pevném rozpočtu −0,085 %. U nejsilnějšího návrhu jsme proto vyžadovali odhad čistého zisku nad 0,30 % z plánované částky. Při odmítnutí další měnu nevybíráme. Jde o podmínku vstupu, poplatky se účtují jednou. Při minutových průměrných cenách se přímá varianta změnila z −48,14 na +41,75 USDC a tehdejší hlavní varianta s cenou čekání z −44,06 na +21,03. Ta na USDT skončila na −11,66.

[Plán 80](plan80.json) · [Odhady a skutečnost](reports/margin80/calibration.csv) · [Účty](reports/margin80/simulation.csv) · [Kontrola 1 355 obchodů](reports/margin80/audit.json)

**81 · Jednotlivé transakce.** Ve 98 denních souborech jednotlivých párů USDC jsme zkontrolovali 56 031 866 transakcí. Při běžném scénáři minutu po rozhodnutí čerpáme až 1 % z každé odpovídající transakce v pořadí burzy. Nákup končí po dosažení rozpočtu nebo na konci minuty. Riziko kontrolujeme při každém minutovém uzavření. Prodej pokračuje až do vyčerpání pozice nebo konce dne. Na každé straně předpokládáme 0,10 % poplatek a 0,05 % skluz. Skutečné provedení, dostupnou hloubku a pořadí v knize tím nelze zaručit.

Přímá varianta měla hrubý zisk 111,82 USDC, poplatky 30,65 a skluz 15,33. Při zpoždění tři minuty vyšlo čistých +35,60 a při účasti 0,5 % a skluzu 0,15 % na stranu +32,70 USDC. Ani jedna z šesti simulací neuspěla po novém přehrání bez tří vlastních nejlepších dní.

[Plán 81](plan81.json) · [Pokrytí](reports/prints81/coverage.csv) · [Účty](reports/prints81/simulation.csv) · [Náklady](reports/prints81/costs.csv) · [Kontrola 701 obchodů](reports/prints81/audit.json)

## Opakování po dokončení 79

```powershell
python margin80.py
python audit80.py
python source81.py
python prints81.py
python audit81.py
python analog82.py
python replay82.py
python audit82.py
python changes82.py
python -m unittest test_margin80
```
