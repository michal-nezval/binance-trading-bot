# Co přináší výběr měny a kniha objednávek

20. prosince 2026 · Binance Spot · vývojové výsledky po nákladech · virtuální účty od 10 000 USDC

**Další filtr jsme nepřijali.** Pro nové období jsme zmrazili přímou variantu 81. Ta od ledna 2025 do listopadu 2026 za 699 dní vydělala 65,84 USDC a bez tří nejlepších dní ztratila 1,55. Ani tento výsledek nesplňuje podmínky nasazení.

## 83 · Stejný okamžik, jiná měna

Na minutových datech jsme zopakovali všech 425 návrhů přímé varianty 80. V každém čase jsme pro každý z tisíce účtů rovnoměrně vybrali jednu ze sedmi zbývajících měn. Každý účet má vlastní otevřené pozice, rozpočet, výstupy a další dostupné příležitosti. Stejné losování platí ve všech třech scénářích. Minutové plnění se u obou stran liší od přehrávání jednotlivých transakcí v pokusu 81.

| Předpoklady | Bot | Průměr jiných měn | Překonané účty | Rozdíl v roce 2026 do listopadu |
|---|---:|---:|---:|---:|
| Běžné | +41,75 | +5,30 | 929 z 1 000 | +2,61 |
| Zpoždění 3 minuty | +51,37 | +3,62 | 970 z 1 000 | −3,63 |
| Menší účast a vyšší skluz | +12,01 | −16,14 | 860 z 1 000 | +1,40 |

U běžného účtu je orientační 95% interval rozdílu z 5 000 výběrů 28denních bloků −15,02 až +95,37 USDC. Při porovnání jen 132 skutečně využitých vstupů překonala zvolená měna průměr ostatních přesně v 66 případech. Samotné časování s nákupem BTC vydělalo −3,46 USDC. To je aktivní obchodování BTC ve stejných časech, dlouhodobé držení má jiný průběh. Žádný z 54 účtů s pevnou nebo modelovou volbou měny nesplnil podmínky.

[Plán](plan83.json) · [Výsledky](reports/assets83/comparison.csv) · [Účty](reports/assets83/simulation.csv) · [Kontrola 6 302 obchodů](reports/assets83/audit.json)

## 84 · Skutečně dostupná hloubka

Z původních 128 obchodů přímé větve 81 spadá 45 do období archivu od 28. června 2025. Pro dva obchody existují úplné snímky a navazující změny obou stran. Při doplnění omezené rekonstrukce z průběžných změn je možné přecenit 37 obchodů. U nich vyšel při původním načasování výsledek +37,48 USDC proti +35,32 při simulaci na transakcích. Při přidání jedné a tří sekund vyšlo +36,27 a +35,90. Časy pokynů a použité částky jsou pevné. Hloubka zahrnuje viditelné nabídky a poplatky, skutečné plnění zaručit nelze.

V 38 případech jsme mohli porovnat hodnotu pěti nejbližších cenových úrovní na obou stranách 30 a 1 sekundu před rozhodnutím. Změna převahy za tento čas přinesla podobné průměry +0,57 a +0,53 USDC. Větší nebo stejný objem prodejních nabídek sekundu před vstupem dopadl lépe, proto jsme tuto hypotézu prověřili v 85.

[Plán](plan84.json) · [Časy a ceny](reports/depth84/summary.csv) · [Okolnosti vstupů](reports/depth84/signals.csv)

## 85 · Přehrání účtu se všemi návrhy

Z celkem 165 návrhů bylo 154 použitelných, z toho pouze pět se snímkem. Ostatní použitelné návrhy vycházejí z pozorovaných aktualizací s omezenou hloubkou. Při výpadku navazujících změn pracujeme s čistou částí do okamžiku výpadku. Původní kontrola celé hodiny vyřadila i tři dřívější signály XRP 10. října 2025. Po opravě byl první platný a další dva měly zastaralá data. První znamenal ztrátu 23,80 USDC pro účet požadující pouze dostupná data. Filtr ho odmítl kvůli převaze nákupních objednávek.

| Nový účet od začátku okna | Aktivní dny | Obchody | Čistý výsledek | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Původní pravidla | 15 | 45 | +19,42 | −3,39 |
| Pouze použitelná kniha | 15 | 44 | −14,29 | −33,84 |
| Navíc převaha nebo rovnost prodejních nabídek | 10 | 31 | +14,17 | −5,87 |

Filtr vybral 70 návrhů. Překonal 462 z 1 000 náhodných výběrů se stejným počtem návrhů v každém dni z použitelných dat. Medián vyšel +14,78 USDC. Zpoždění u filtru vedlo k +2,55 a horší likvidita k +7,48 USDC. Po vynechání tří nejlepších dní byly všechny scénáře ztrátové. Pravidlo vzniklo po pohledu na část stejných dat.

[Plán](plan85.json) · [Signály](reports/filter85/signals.csv) · [Účty](reports/filter85/simulation.csv) · [Nezávislé ověření 154 hodnot knihy a 363 obchodů](reports/filter85/audit.json)

## 86 · Test na nových datech

**[Aktuální stav účtu 86](reports/forward86/stav.md)** · [Denní výsledky](reports/forward86/days.csv) · [Vyúčtované obchody](reports/forward86/trades.csv) · [Pevná specifikace](reports/forward86/frozen.json)

Sledování bylo spuštěno 20. prosince v 20.52 českého času. Příprava do konce dne UTC nemění účet. Měření začíná 21. prosince 2026 v 00.00 UTC, tedy v 01.00 v Praze. Výchozí stav je 10 000 USDC. Žádné skutečné pokyny, přístupové klíče ani změny stávajících účtů. [Kontrola](freeze86.py) přesně reprodukuje všech 45 872 odhadů z října a listopadu včetně pěti návrhů.

### Co běží

- [Pozorovatel](observe86.py) načítá veřejné uzavřené minutové svíčky osmi párů USDC a každou čtvrthodinu od půlnoci do 23.15 UTC včetně počítá odhad. Uloží čas, osm odhadů, otisk vstupů a případný návrh před minutou určenou pro nákup. Požaduje odhad nad 0,30 % čistého výnosu z plánované částky. Návrhy vznikají i během otevřené pozice. Chybějící rozhodnutí se nedoplňují.
- [Vyúčtování](settle86.py) čeká na zveřejnění denních ZIP souborů Binance. Ověří kontrolní součty, přepočítá vstupy a zaznamená rozdíly. Vychází výhradně z včas uložených návrhů. Postupně přehrává jednotlivé transakce, kapacitu, držení jediné pozice, výstupy a poplatky stejně jako v 81. Běžný účet a dvě zátěžové varianty vedou vlastní zůstatky. Při dosažení limitu propadu nebo neuzavřené pozici zastaví další vstupy. Dny bez obchodů a mezery jsou vykázané zvlášť. Při nedostupnosti souborů další den čeká, aby se nepřerušila návaznost účtu.
- Pro srovnání začíná pasivní BTC/USDC za otevírací cenu prvního měřeného dne, s náklady běžného scénáře na nákup i hypotetickou likvidaci při denním uzavření. Hotovost má stálou hodnotu. Před vyhodnocením úspěšnosti bude ještě nutné zopakovat simulaci bez tří nejlepších dní a zhodnotit úplnost pozorování.
- [Plánovač úloh Windows](forward86_task.ps1) spouští [sledování](forward86.py) po přihlášení a kontroluje běh každých pět minut. Počítač musí běžet s přihlášeným uživatelem a přístupem k internetu. Při uspání se zmeškané časy zapíší jako mezery. Veřejný denní archiv tohoto účtu má strop 2 GB v rámci projektové rezervy a kontrolu volného místa. Stav je v souboru `reports/forward86/status.json`, rozhodnutí v `data/forward86/decisions.sqlite3` a jednotlivé výsledky v `data/forward86/days`.

### Ověření před startem

V oddělené simulaci 15. a 21. listopadu odpovídalo všech 188 okamžiků i šest provedených obchodů ve třech scénářích výsledkům 81, včetně částečného nákupu BNB. Samostatná kontrola 19. prosince ověřila 16 denních souborů svíček, 94 rozhodnutí bez rozdílu, 11 889 transakcí ADA a opakované spuštění bez dvojího zaúčtování. Tyto dny se do nového účtu nezapočítávají.

```powershell
.\forward86_task.ps1 status
.\.venv\Scripts\python.exe -E -s -m unittest test_forward86
.\.venv\Scripts\python.exe -E -s verify86.py
```

Poslední příkaz používá veřejné denní soubory v dočasné složce. Sledování lze pozastavit přes `.\forward86_task.ps1 pause` a obnovit přes `.\forward86_task.ps1 resume`.

## Opakování s již staženými daty

```powershell
python assets83.py
python audit83.py
python depth84.py
python filter85.py
python audit85.py
.\.venv\Scripts\python.exe freeze86.py
python -m unittest test_assets83
```
