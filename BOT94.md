# Bot 94 · Portfolio longů a shortů zajištěné proti pohybu trhu

22. prosince 2026 · Binance USDT-M perpetualy · virtuální účet 10 000 USDT · veřejná data bez klíčů

**V přehrání let 2025 a 2026 vydělal účet po nákladech 32,7 % (16,0 % ročně) s největším propadem 6,2 %. Obchodoval každý den, průměrně 45krát.** Rok 2025 skončil na +25,4 %, rok 2026 na +5,9 %. Jde o přehrání historie, ne o živý výsledek. Na stejných letech jsme už dříve zkoušeli jiné verze, a proto o ziskovosti rozhodne až virtuální účet na nových datech od 23. prosince 2026.

## Co bot dělá

Jednou denně po půlnoci UTC seřadí nejobchodovanější kryptoměny, které mají na Binance perpetual i spotový pár. Nejsilnější koupí, nejslabší prodá nakrátko. Vydělávat mají rozdíly mezi měnami.

- **Pořadí** je průměr dvou pohledů. První je pevná kombinace sazby financování za 3 a 14 dní a síly měny za 7, 14 a 30 dní. Druhý jsou rozhodovací stromy LightGBM, které se každé čtvrtletí učí z celé minulosti.
- **Čtyři koše:** pořadí se počítá zvlášť pro 40, 60, 80 a 100 měn a portfolia se zprůměrují. Výsledek tak nestojí na jedné zvolené velikosti.
- **Zajištění proti trhu:** váhy se posunou tak, aby se longy a shorty vyrovnaly nejen částkou, ale i citlivostí na pohyb trhu.
- **Velikost:** součet absolutních hodnot pozic odpovídá nejvýše hodnotě účtu, cíl pro jednu měnu je nejvýše 5 %.
- **Klidné změny:** každý den se portfolio posune o pětinu k novému cíli. Nižší obrat šetří poplatky.
- **Ochrana:** při propadu účtu o 20 % bot vše uzavře a čeká na člověka.

Bot neumí odeslat pokyn na burzu a nezná žádný klíč.

## Výsledky verze 94

Přehrání účtu po hodinách se zrušenými kontrakty, nejmenším pokynem 10 USDT, poplatkem 0,05 % a skutečným financováním. Nápad na obě změny verze 94 vzešel z nálezů na letech 2025 a 2026, o jejím přijetí rozhodly jen roky 2021 až 2024. Stromy ve všech letech předpovídaly pouze data, která při učení neviděly.

| Skluz na každé straně | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 do 30. 11. |
|---|---:|---:|---:|---:|---:|---:|
| 0,05 % | +74,7 % | +6,9 % | +6,2 % | +26,3 % | +25,4 % | +5,9 % |
| 0,15 % | +68,3 % | +3,2 % | +2,8 % | +21,8 % | +20,8 % | +2,7 % |
| 0,20 % | +65,1 % | +1,4 % | +1,0 % | +19,6 % | +18,6 % | +1,2 % |

Z 71 měsíců skončilo 20 ztrátou, nejhorší −4,4 %. Nejdelší čekání na nové maximum trvalo 232 dní.

### Jak pevný ten výsledek je

| Zkouška na letech 2025 a 2026, denní výpočet | Ročně | 2025 | 2026 |
|---|---:|---:|---:|
| Základ | +15,7 % | +25,6 % | +5,3 % |
| Bez nejvýnosnější mince (WLFI) | +12,9 % | +25,1 % | +0,7 % |
| Bez deseti nejvýnosnějších mincí | +5,1 % | +11,7 % | −1,5 % |
| Čtyři náhodné poloviny koše | +4,6 až +11,4 % | +10,4 až +20,0 % | −5,2 až +9,6 % |
| Obrácené pořadí | −20,8 % | −27,5 % | −11,7 % |

Pořadí měn nese informaci. Ze 150 náhodných portfolií se stejnou expozicí a obratem žádné nepřekonalo bota za oba roky dohromady, nejlepší mělo +8,3 % ročně a průměr byl −4,2 %. Samotný rok 2026 je slabší: lepší výsledek než bot mělo 6 % náhodných portfolií.

Část zisku stále pochází z pádu trhu. Citlivost na průměrný pohyb koše byla při vývoji −0,020, v letech 2025 a 2026 vzrostla na −0,059. Vysvětluje asi třetinu zisku. Po jejím odečtení zbývá 9,8 % ročně, z toho za rok 2025 16,8 % a za rok 2026 jen 2,5 %, což se statisticky neliší od nuly.

**Střízlivé očekávání je proto několik procent až zhruba 10 % ročně, se ztrátovými měsíci a možná i roky.**

### Starší nezávislé období

Sílu měn, tedy polovinu pevné kombinace, jsme navíc změřili na spotu z let 2018 až 2020. Stejná pravidla bez financování vyšla před náklady kladně v každém roce: 2018 +5,8 %, 2019 +3,4 až +8,3 %, 2020 +25 až +57 % podle velikosti koše. Rok 2020 se kryje s obdobím, na kterém se příznaky měřily. Nezávislé jsou tedy jen roky 2018 a 2019 s malým ziskem a jen s 11 až 23 měnami v koši. Zkoušku opakuje `spot95.py`.

### Prosinec 2026

Prosincové ceny perpetualů se k návrhu ani učení nepoužily. Archivní účet od 1. do 21. prosince skončil u verze 94 na 10 255,99 USDT (+2,6 %, propad 1,5 %, 1 052 obchodů) a u verze 93 na 10 286,74 USDT (+2,9 %). BTC mezitím ztratil 24 %. Bez tří nejlepších dní by byla verze 94 na −0,1 %. Tři týdny nic nedokazují a verze 94 vznikla až po prvním pohledu na prosinec s verzí 93.

## Jak se k tomu došlo

| Pokus | Myšlenka | Vývoj | Leden 2025 až listopad 2026 |
|---|---|---|---|
| [91](PLAN91.md) | Nákup rostoucích měn na spotu | 28 % ročně | −9,7 % na USDT, −11,8 % na USDC (do 20. 12.) |
| [92 A](PLAN92.md) | Trend na obě strany s perpetualy | kladný | −2,2 % |
| [92 B](PLAN92.md) | Inkaso financování se zajištěním na spotu | 10 až 11 % ročně | −1,6 % na USDT, +0,2 % na USDC |
| [93](PLAN93.md) zmrazená | Rozdíly mezi měnami, 60 kontraktů | kladný každý rok | +7,8 % ročně, rok 2026 −8,8 % |
| 93 a polovina 92 A | Složení obou | kladný | +8,2 % ročně, rok 2026 kolem nuly |
| 93 po opravě koše | Jen mince se spotovým párem | kladný každý rok | +22,4 % ročně, rok 2026 +15,9 % |
| [94](PLAN94.md) | Čtyři koše a zajištění proti trhu | kladný každý rok | +16,0 % ročně, rok 2026 +5,9 % |

Zmrazená verze 93 vznikla dřív, než kdokoli viděl na těchto letech výsledky rozdílů mezi měnami, a své podmínky nesplnila. I ona ale přišla až po neúspěchu pokusů 91 a 92 a starší pokusy projektu tato léta používaly také. Každý další pohled na stejné období zvyšuje šanci na náhodný úspěch. Verze 94 je v této řadě sedmá.

**Oprava koše.** V roce 2026 se do výběru dostaly perpetualy na akcie, indexy a komodity. Pravidlo spotového páru je vyřadilo, zároveň ale vyřadilo i velké kryptoměny bez spotového páru v daném období, například HYPE, FARTCOIN nebo XMR. Kdyby se odstranily jen akcie a komodity, vydělala by verze 93 asi 13 % ročně a rok 2026 by skončil přibližně na nule. Výhoda spotového pravidla tedy není samozřejmá.

**Proč nezůstala verze 93.** Nezávislá kontrola zjistila, že asi polovina jejího zisku v letech 2025 a 2026 pochází z pádu trhu a že se 40 měnami by byl rok 2026 ztrátový. Verze 94 obojí omezuje. Citlivost na trh klesla z −0,115 na −0,059, propad z 11,4 na 6,2 %. Cenou je nižší výnos.

### Vztah ke studiím 91 až 164

Pokusy 91 až 94 v této tabulce vznikly odděleně od starších studií se stejnými čísly (například `plan91.json` nebo `book94.py`) a nemají s nimi společný kód ani účet. Plán trendového pokusu 91 je v `plan91-trend.json`.

Souběžná řada studií až po číslo 164 obchoduje odrazy po prudkých propadech na spotu USDC. Její nejlepší pravidlo dosáhlo ve vývoji přibližně 4,2 % ročně a za 993 dní nakoupilo 36krát. Bot 94 obchoduje denně, proto na [návrh dalšího postupu](DALSI_POSTUP.md) nenavazuje. Virtuální účty 105, 139 a 160 běží dál beze změny.

### Co bylo dál

Pokusy 95 až 110 zkusily přes 120 variant: nové údaje, data z jiných burz, příspěvky Trumpa a Muska, neuronové sítě, levnější provedení, jiné učení, jiné portfolio, častější obchodování a devět samostatných zdrojů zisku. Verzi 94 prokazatelně nepřekonala žádná. Vyzyvatelé 97 a 99 mají vlastní virtuální účty. Podrobnosti jsou v [POKUS95.md](POKUS95.md), [POKUS99.md](POKUS99.md), [POKUS108.md](POKUS108.md), [POKUS109.md](POKUS109.md) a [POKUS110.md](POKUS110.md). Ani dalších 36 pokusů, 111 až 146, nenašlo vyšší zisk. Nejlepší kandidát z vývoje na letech 2025 a 2026 dokonce prodělal proti dnešní verzi ([POKUS111.md](POKUS111.md), [POKUS112.md](POKUS112.md), [POKUS137.md](POKUS137.md), [POKUS138.md](POKUS138.md) a [POKUS146.md](POKUS146.md)). Cestu ke skutečným penězům v EU popisují [POKUS102.md](POKUS102.md), [POKUS104.md](POKUS104.md) a [PLAN105.md](PLAN105.md).

### Vyšší výnos za vyšší riziko

Větší pozice bota nezlepší, jen zesílí zisky i ztráty. Přehrání po hodinách, skluz 0,05 %, v závorce skluz 0,15 %:

| Násobek pozic | 2025 a 2026 ročně | Propad 2025 a 2026 | Propad 2021 až 2024 | Nejhorší měsíc od roku 2021 |
|---|---:|---:|---:|---:|
| 1× (verze 94) | 16,0 % (11,9 %) | 6,2 % (8,2 %) | 9,6 % (10,7 %) | −5,6 % |
| 1,5× | 24,5 % (17,7 %) | 9,4 % (12,4 %) | 14,1 % (15,8 %) | −8,1 % |
| 2× (účet 94x2) | 33,1 % (23,4 %) | 12,6 % (16,8 %) | 18,1 % (20,4 %) | −10,7 % |
| 3× | 52,0 % (35,1 %) | 17,8 % (24,3 %) | 26,3 % (29,9 %) | −15,9 % |

Ochrana účtu se u dvojnásobných pozic posouvá z 20 na 40 %, jinak by ji spustil i výkyv, který se v minulosti stal. Přehrání nezná likvidaci ani nucené snižování pozic burzou. Pravidla účtu 94x2 jsou v [plan94x2.json](plan94x2.json), tabulku počítá `riziko94.py`.

## Nezávislá kontrola

Kontrola proběhla dvakrát, nejdřív u verze 93 a potom u verze 94. Recenzenti pracovali odděleně a každý nález se další snažil vyvrátit.

- **Nahlížení do budoucnosti se nenašlo.** Po odříznutí nebo znehodnocení všech pozdějších dat zůstaly dřívější váhy beze změny.
- **Zisk je skutečná aritmetika.** Simulace napsaná od nuly vyšla pro verzi 94 na +32,77 % proti +32,75 %.
- **Jednorázové výpočty.** Tato simulace a varianta verze 93 bez akcií a komodit vznikly jen pro kontrolu, jejich kód v repozitáři není.
- **Živý kód odpovídá výzkumu.** Váhy mají korelaci 0,9996.
- **Opravené chyby bota:** načtení nového modelu bez restartu, zákaz použít model na dny, ze kterých se učil, zrušené kontrakty, poškozený stav, zamčené tabulky, výpadky cen, knih a spojení, platby na začátku hodiny.
- **Opravené chyby archivního účtu:** sazba financování BNB, která se odhadovala s opačným účinkem, zbytečný prodej celého portfolia při opožděném spotovém archivu a ztracené platby při chybějícím prémiovém indexu.

## Spuštění

### V cloudu, bez vlastního počítače

`forward94.py` vede podle denního archivu Binance účet verze 94, kontrolní účet verze 93, účty vyzyvatelů 97 a 99, účet 94x2 s dvojnásobnými pozicemi pozorovací účty 97EU a 97EU100 na cenách Krakenu ([pravidla](PLAN105.md)) a účty 94C a 97EU100C se signálem z Coinbase ([výsledek](POKUS109.md), [pravidla](plan109b.json)). Účet 97EU100 začíná se 100 USD a jeho portfolio je vidět přímo na úvodní stránce větve. Chyba vedlejšího účtu hlavní nezastaví. Má asi den zpoždění, jinak používá stejný kód. Sazby financování běžného měsíce odhaduje, dokud Binance nezveřejní skutečné. Když se archiv opozdí, účet počká a dny doplní. Soubor `.github/workflows/ucet94.yml` ho spouští dvakrát denně v GitHub Actions. Začne fungovat po sloučení do hlavní větve `main`. Výsledky se ukládají do větve `ucet94`. Její úvodní stránka ukazuje tabulku a graf všech účtů (`prehled94.py`). Repozitář je veřejný, výsledky proto uvidí každý. Workflow samo obnovuje plánované spouštění, které GitHub u nečinných veřejných repozitářů po 60 dnech vypíná. Na GitHubu jsme ho zatím nespustili, jednou měsíčně proto zkontrolujte datum posledního stavu.

### Ve Windows na živých cenách

Bot potřebuje Python 3.12 nebo 3.13 a vlastní prostředí s přesně danými verzemi knihoven. Místní archiv k provozu nepotřebuje.

```powershell
py -3.13 -m venv .venv94
.\.venv94\Scripts\python.exe -m pip install -r requirements94.txt
.\.venv94\Scripts\python.exe -m unittest test_bot94 test_forward94 test_trend91 test_carry92
.\.venv94\Scripts\python.exe bot94.py --once
```

První průchod hned otevře portfolio. Stálý provoz zařídí Plánovač Windows.

```powershell
powershell -ExecutionPolicy Bypass -File .\bot94_task.ps1 install
```

Windows ve výchozím nastavení spouštění skriptů blokuje. Část `-ExecutionPolicy Bypass` to povolí jen pro tento jeden příkaz. Stejně se spouštějí i příkazy v tabulce.

| Příkaz | Účinek |
|---|---|
| `powershell -ExecutionPolicy Bypass -File .\bot94_task.ps1 status` | Stav úlohy |
| `powershell -ExecutionPolicy Bypass -File .\aktualizace.ps1` | Stáhne novou verzi a restartuje oba boty |
| `powershell -ExecutionPolicy Bypass -File .\bot94_task.ps1 pause` | Zastaví bota po aktuálním cyklu |
| `powershell -ExecutionPolicy Bypass -File .\bot94_task.ps1 resume` | Znovu ho spustí |
| `.\.venv94\Scripts\python.exe bot94.py --status` | Hodnota účtu, pozice, poslední dny a případná chyba |
| `.\.venv94\Scripts\python.exe bot94.py --resume` | Obnoví bota zastaveného ochranou účtu. Nejdřív použijte `pause`, potom `resume`. |

Portfolio pro prohlížeč je v `reports/bot94/portfolio.html` a samo se obnovuje. Stránka ukazuje i denní kontrolu: bot své cíle a skluz porovná se stejnou verzí v cloudu, která tentýž den počítá z archivů. Textový přehled je v `reports/bot94/stav.md`, obchody, financování a denní rozhodnutí v `data/bot94`. Po výpadku bot doplní zmeškané platby financování a pokračuje dalším rozhodnutím. Počítač nemusí běžet nepřetržitě, uživatel ale musí být přihlášený. Pozdější obměna během dne výsledek v přehrání verze 93 výrazně nezhoršila.

**První živý průchod proběhl 22. prosince 2026 ve Windows.** Otevřel 89 pozic s průměrným skluzem 1,6 bazického bodu proti středu knihy, výzkum počítá s 5. Váhy mají se stejným rozhodnutím dopočteným z archivu korelaci 0,9985. Jeden průchod o budoucím skluzu mnoho neříká. Z některých míst, například z cloudových serverů, vrací `fapi.binance.com` chybu 451 a bot tam běžet nemůže.

## Čtvrtletní doučení

Model platí pro čtvrtletí od 1. října 2026. Další modely vznikají samy: workflow `.github/workflows/uceni94.yml` se spouští 5. ledna, dubna, července a října, kdy už Binance zveřejnila celý předchozí měsíc. Stáhne archiv, naučí modely verzí 94 a 97, spustí testy a uloží je do hlavní větve. Do té doby bot pokračuje se starým modelem, podle zkoušek na tom záleží málo.

- **Pojistka:** nový model se musí s předchozím shodnout v pořadí měn aspoň z 80 %, běžně je to kolem 95 %. Jinak se učení zastaví. Už existující modely se nikdy nepřepíšou.
- **Účty v cloudu** si nové modely načtou při dalším spuštění.
- **Bot ve Windows** je dostane příkazem `git pull origin main`, restart nepotřebuje.

Celý postup jsme 22. prosince 2026 vyzkoušeli na čistém klonu mimo GitHub: 17,5 minuty, 5,6 GB paměti a 6 GB na disku. Modely se od používaných lišily jen zaokrouhlením, pořadí měn měly shodné z 99,5 %. Na GitHubu poběží poprvé 5. ledna 2027.

Ručně jde učení spustit na GitHubu v záložce Actions, nebo doma:

```powershell
.\.venv94\Scripts\python.exe train94.py --quarter 2027-01-01 --update
```

Bez proměnné `ONLY_FULL=1` vzniknou i tabulky pro výzkum, počítejte pak asi s 10 GB na disku a 16 GB operační paměti.

## Kdy výsledku věřit

Podmínky jsou zapsané v [plan94b.json](plan94b.json). První vyhodnocení proběhne 23. června 2027, druhé 23. prosince 2027. Účet musí být v zisku po nákladech i po odečtení pohybu trhu, s propadem do 15 % a s obchody aspoň v 90 % týdnů. Změna pravidel zakládá nový účet.

Podmínky počítá `hodnoceni94.py`, napsaný před prvním dnem zkoušky. Průběžný stav živého účtu:

```powershell
.\.venv94\Scripts\python.exe hodnoceni94.py data\bot94
```

## Omezení

- Shorty v malých mincích mohou při prudkém růstu prodělat víc než vložený díl. Limit na měnu a rozložení do desítek pozic riziko snižují, neruší.
- Přehrání nezná nucené snižování pozic burzou (ADL) ani likvidaci.
- Zajištění proti trhu je odhad z posledních 60 dní. V prudkém obratu může selhat.
- **Skutečné peníze:** perpetualy na Binance z Česka obchodovat nejdou, aplikace je 22. prosince 2026 odmítla aktivovat. Účet by navíc potřeboval aspoň 1 000 USDT, protože s menším se drobné pozice nevejdou do nejmenšího pokynu 5 USDT. Na Krakenu, který perpetualy v EHP nabízí, by verze 94 rok 2026 prodělala, protože má na výběr méně mincí ([pokus 102](POKUS102.md)). Virtuálního provozu se to netýká.

## Zopakování výzkumu

| Soubor | Účel |
|---|---|
| `data91.py`, `data92.py`, `panel91.py`, `panel92.py` | Archivy včetně zrušených párů s kontrolou SHA-256 a sestavení tabulek |
| `cross93.py`, `model93.py`, `develop93.py`, `holdout93.py` | Příznaky, stromy, vývoj a jednorázová kontrola verze 93 |
| `trend91.py`, `hourly91.py`, `develop91.py`, `develop91b.py`, `dips91.py`, `holdout91.py` | Pokus 91, společné přehrání po hodinách |
| `trend92.py`, `carry92.py`, `develop92.py`, `holdout92.py` | Pokus 92 |
| `combine93.py`, `crypto93.py`, `robust93.py` | Složení s trendem, oprava koše, zkoušky odolnosti verze 93 |
| `neutral94.py` | Vývoj verze 94, s `--open` roky 2025 a 2026 |
| `robust94.py` | Zkoušky odolnosti verze 94 |
| `replay93.py --94` | Přehrání účtu verze 94 po hodinách |
| `train94.py` | Čtvrtletní učení modelů |
| `verify94.py`, `archive_api94.py` | Živý kód nad archivem proti výzkumu |
| `forward94.py --begin 2026-12-01 --box data/forward94/prosinec` | Prosincové přehrání |
