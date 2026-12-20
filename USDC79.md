# Kdy se vyplatí ponechat účet volný

20. prosince 2026 · Binance Spot · simulace od 1. ledna 2025 do 30. listopadu 2026

**Žádná z variant nesplnila podmínky nasazení.** Filtr hodnotící i další příležitosti zlepšil jeden z účtů na +12,30 USDC za 699 dní. Vydělával ale hlavně v několika dnech. Po rozšíření výběru na všech osm měn každou čtvrthodinu skončil účet se ztrátou 65,90 USDC. Rychlejší kontrola rizika ji snížila na 44,06 USDC.

Všechny průběžné účty začínají s 10 000 virtuálními jednotkami měny účtu. Nákup omezujeme na 125 a současně 1,25 % hotovosti. Držíme nejvýše jednu pozici. Při běžném plnění počítáme na každé straně 0,1 % poplatku, 0,05 % skluzu a jednu minutu prodlevy. Srovnáváme i prodlevu tři minuty nebo poloviční účast a trojnásobný skluz. [Pravidla 40](plan40.json) vyžadují mimo jiné zisk po vynechání tří nejlepších dní, aspoň 30 obchodních dní a maximální propad pod 2 %. Jde o vývoj na opakovaně použité historii.

## Pokus 74 · Dvě pokračování stejného dne

U každého nákupu z [pokusů 71 a 72](USDC73.md) zachováme stav účtu před rozhodnutím včetně hotovosti, dosavadního maxima a propadu. V první simulaci nakoupíme, ve druhé odmítneme pouze tento návrh. V obou pokračujeme podle stejných pravidel až do půlnoci UTC. Větev s nákupem přesně zopakovala následující obchody i konečné zůstatky všech šesti původních účtů. Počítáme rozdíl konečných zůstatků jako tréninkovou hodnotu rozhodnutí.

| Běžné plnění USDC | Vstupy | Výhodnější nákup | Výhodnější odmítnutí | Výherní obchod bylo lepší vynechat | Ztrátový obchod zabránil větší ztrátě |
|---|---:|---:|---:|---:|---:|
| Okamžitý vstup | 163 | 77 | 86 | 19 | 30 |
| Po potvrzení růstu | 120 | 62 | 58 | 6 | 17 |

Pro učení vznikla i druhá sada. Znovu začínáme s volným účtem při každém z 584 návrhů, z toho u 283 se včas potvrdil růst. Vznikají tak i příklady z doby, kdy by byl původní účet obsazený. Rozdíly koncových stavů se překrývají a nelze je sčítat jako výnos účtu.

[Plán 74](plan74.json) · [Jednotlivá rozhodnutí](reports/branches74/branches.csv) · [Souhrn](reports/branches74/summary.csv)

## Pokusy 75 a 76 · Učení hodnoty rozhodnutí

Pro každý kvartál od roku 2023 jsme získali návrhy původního modelu 68 trénovaného výhradně z dřívějších dat s jednodenní mezerou. Ověřili jsme shodu s uloženými předpověďmi prvního čtvrtletí 2025. Roky 2023 a 2024 přidaly 668 návrhů na 116 dnech. Do března 2024 používáme USDT, dál USDC. Starší příklady používají minutovou cenu váženou objemem. Od ledna 2025 používáme jednotlivé transakce z pokusu 71. Historické obchody nedokládají skutečné plnění vlastní objednávky.

Před každým čtvrtletím od ledna 2025 odhadujeme dvě veličiny ze stejných vstupů. První je výsledek samotného obchodu, druhá jeho přínos do konce dne. Používáme lineární regresi s penalizací, stejnou celkovou váhou každého dne a pouze staršími příklady. Vstupy zahrnují původní odhad, změnu ceny, ATR, objem, aktivitu kupujících, pohyb bitcoinu, šíři trhu, zbývající čas, počet nedávných návrhů a dobu čekání na potvrzení. Bot může koupit jen při kladném odhadu. Prodej zůstává stejný.

| Výsledky USDC | Dní | Obchodů | Běžné náklady | Tři minuty | Vyšší skluz a menší účast | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| Po potvrzení, přínos do konce dne, hlavní test | 8 | 9 | −1,18 | −1,25 | −0,90 | −9,54 |
| Okamžitě, přínos do konce dne | 10 | 26 | +12,30 | +9,94 | +8,01 | −4,94 |

Při okamžitém vstupu vyšla původní strategie na −27,81 USDC a odhad samotného obchodu na +7,82 USDC. U varianty s přínosem do konce dne vydělalo 13 z 26 obchodů, hrubý výsledek činil +20,61 USDC, poplatky 5,54 a skluz 2,77. Největší propad hodnoty účtu byl 0,141 %. Za leden až listopad 2026 vznikly pouze tři nákupy za +2,89 USDC. Orientační 95% interval celého výsledku při 5 000 výběrech 28denních bloků je −4,59 až +36,46 USDC. Rozdíl proti odhadu samotného obchodu byl +4,47 s intervalem od −7,23 do +20,07. Nezávislý výpočet ověřil 867 předpovědí a 1 054 plnění v 18 scénářích.

V pokusu 76 mělo 160 z 1 000 náhodných účtů při zachování stejných dní a počtu schválených návrhů alespoň stejný výsledek jako +12,30 USDC. Skutečně provedených obchodů měly v průměru 37,3. Ve druhém srovnání jsme z 16 317 simulací zachovali prvních 1 000 účtů s přesně 26 obchody. Průměr byl −0,74 USDC a 154 účtů výsledek dorovnalo nebo překonalo. Srovnání jsou podmíněná zpětně známými počty. Nepředstavují pravděpodobnost zisku v novém období.

[Plán 75](plan75.json) · [Rozšíření historie](reports/continuation75/earlier.csv) · [Příklady](reports/continuation75/examples.csv) · [Výsledky](reports/continuation75/simulation.csv) · [Intervaly](reports/continuation75/intervals.csv) · [Kontrola](reports/continuation75/audit.json) · [Plán 76](plan76.json) · [Náhodná srovnání](reports/random76/summary.csv)

## Pokus 77 · Co dovolují původní signály i s perfektní znalostí cen

Předchozí účty si vybírají z velmi malého počtu dní. Spočítali jsme tři zpětné scénáře. V prvním známe předem výsledek každého obchodu při běžném plnění a částce 125 USDC. Vybereme nejvýnosnější nepřekrývající se obchody. Jejich přehrání vyšlo stejně i s omezením podle hotovosti. V dalších dvou scénářích dovolíme nakoupit celou částku na minimu nákupní minuty a prodat za nejvyšší obchodovanou cenu od první možné prodejní minuty do dalšího vybraného signálu nebo půlnoci. Odstraňujeme omezení objemem, rizikový limit a pravidla určující konkrétní prodej. Každý obchod musí být dokončen před dalším návrhem. Poslední scénář odstraňuje i náklady. Horní meze vyšly shodně při výpočtu od začátku i od konce dne.

| Nejlepší okno 365 dní v historii, vždy rok 2025 | Zpětný výběr při běžném plnění | Ideální ceny s náklady | Ideální ceny bez nákladů |
|---|---:|---:|---:|
| Původní okamžité návrhy | +164,12 | +680,76 | +767,18 |
| Po potvrzení růstu | +116,08 | +461,93 | +511,60 |

**I mimořádně příznivá horní mez 767,18 USDC odpovídá jen 7,67 % z počátečních 10 000 USDC.** Původní ambici 30 % ročně tedy v této historii nelze splnit samotným filtrováním těchto návrhů při stejném limitu velikosti a časových možnostech vstupu a výstupu. Závěr se nevztahuje na jiné strategie nebo budoucí období. Žádné budoucí maximum ani zpětný výběr nevstupují do učení.

[Plán 77](plan77.json) · [Výsledky podle let](reports/ceiling77/summary.csv) · [Nejlepší roční okna](reports/ceiling77/rolling.csv)

## Pokusy 78 a 79 · Širší výběr a rychlejší kontrola ztráty

Každou čtvrthodinu nyní posuzujeme všech osm měn včetně vstupů dříve vyřazených modelem 68. Na 1 071 600 historických příkladech od ledna 2023 do listopadu 2026 se přínos do konce dne lišil od výsledku samostatného vstupu v 24 745 případech. Při tréninku předpokládáme po tomto rozhodnutí pokračování podle původního pravidla 68, plnou plánovanou částku a pevnou velikost účtu. Pokud se nákup neprovede, účet může znovu nakoupit při dalším rozhodnutí. Výsledky tohoto výpočtu jsme ověřili přehráním dalších obchodů dopředu.

V každém čtvrtletí se oba modely LightGBM trénují pouze na minulosti. Při kladném odhadu obou výsledků vybere účet nejvyšší odhad přínosu do konce dne. Pro široký výběr používáme minutové plnění a v samotném účtu původní limity hotovosti, pozic a propadu. Srovnáváme přínos druhého odhadu proti modelu s jediným odhadem. Účty používající stejná pravidla na USDT také neprošly.

| USDC, běžné náklady | Dní | Obchody | Hrubě | Čistě | Leden až listopad 2026 | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| 78 samotný obchod | 157 | 441 | +82,61 | −54,45 | −31,13 | −120,08 |
| 78 oba odhady | 107 | 303 | +33,01 | −65,90 | −3,03 | −123,71 |
| 79 oba odhady a minutová kontrola rizika | 107 | 317 | +59,26 | −44,06 | +3,31 | −108,91 |

Z 303 obchodů v prostřední řadě jich 29 ukončila hranice ztráty a tyto případy skončily celkem na −156,95 USDC. Proto jsme v pokusu 79 kontrolovali stejnou hranici 3 % na konci každé minuty včetně vstupní minuty. Ponechali jsme prodlevu po rozhodnutí. Nelze předpokládat prodej přesně na hranici.

Na stejných vstupech se změnilo načasování 40 prodejů. Zlepšilo se 23 z nich, celkový přínos byl pouze +0,54 USDC. Změny následných nákupů měly podstatně větší vliv. Na samostatném účtu vyšel rozdíl +21,85 USDC s intervalem −5,72 až +53,39. Poplatky 68,88 a skluz 34,44 USDC převýšily hrubý výsledek. Při tříminutové prodlevě vyšlo −52,73 a při menším objemu s vyšším skluzem −95,00 USDC. Zdroje potvrdily plnění 4 298 obchodů pokusu 78 a 4 421 obchodů pokusu 79.

[Plán 78](plan78.json) · [Rozsah dat](reports/wide78/inventory.csv) · [Samostatný odhad](reports/wide78/single/simulation.csv) · [Oba odhady](reports/wide78/joint/simulation.csv) · [Plán 79](plan79.json) · [Změny výstupů](reports/stop79/fixed.csv) · [Účty](reports/stop79/simulation.csv) · [Náklady](reports/stop79/costs.csv) · [Kontrola](reports/stop79/audit.json)

## Opakování

Vycházíme z připravených lokálních souborů pokusů 40, 51, 68 a 71 až 73. Mezipaměť pro přehrávání zabírá přibližně 121 MB. Skripty níže používají lokální data.

```powershell
python cache74.py
python branches74.py
.\.venv\Scripts\python.exe history75.py
python dataset75.py
python continuation75.py
python audit75.py
python random76.py
python ceiling77.py
.\.venv\Scripts\python.exe wide78.py
python review78.py
python stop79.py
python audit79.py
python -m unittest test_continuation75 test_wide78
```
