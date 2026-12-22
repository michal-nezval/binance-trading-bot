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

Přehrání účtu po hodinách se zrušenými kontrakty, nejmenším pokynem 10 USDT, poplatkem 0,05 % a skutečným financováním. Pravidla verze 94 se vybrala jen podle let 2021 až 2024. Stromy i tam předpovídaly pouze data, která při učení neviděly.

| Skluz na každé straně | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 do 30. 11. |
|---|---:|---:|---:|---:|---:|---:|
| 0,05 % | +74,7 % | +6,9 % | +6,2 % | +26,3 % | +25,4 % | +5,9 % |
| 0,15 % | +68,3 % | +3,2 % | +2,8 % | +21,8 % | +20,8 % | +2,7 % |
| 0,20 % | +65,1 % | +1,4 % | +1,0 % | +19,6 % | +18,6 % | +1,2 % |

Z 71 měsíců skončilo 20 ztrátou, nejhorší −4,4 %. Nejdelší čekání na nové maximum trvalo 232 dní.

### Jak pevný ten výsledek je

| Zkouška na letech 2025 a 2026, denní výpočet | Ročně | 2025 | 2026 |
|---|---:|---:|---:|
| Základ | +15,7 % | +23,3 % | +5,4 % |
| Bez nejvýnosnější mince (WLFI) | +12,9 % | +22,9 % | +1,0 % |
| Bez deseti nejvýnosnějších mincí | +5,1 % | +11,5 % | −1,2 % |
| Čtyři náhodné poloviny koše | +4,6 až +11,4 % | +10,5 až +18,7 % | −5,1 až +9,5 % |
| Náhodné pořadí měn | −2,9 % | −2,3 % | −3,3 % |
| Obrácené pořadí | −20,8 % | −31,6 % | −12,2 % |

Signál existuje, protože náhodné pořadí prodělává náklady a obrácené pořadí mnohem víc. Rok 2026 je ale slabý a stojí na několika mincích. Po odečtení zbytkového pohybu trhu vychází za oba roky asi 10 % ročně, statisticky na hraně (t = 1,7). **Střízlivé očekávání do budoucna je proto spíš kolem 10 % ročně než 16 %, se ztrátovými měsíci i celými pololetími.**

### Prosinec 2026

Prosincové ceny perpetualů se k návrhu ani učení nepoužily. Archivní účet od 1. do 21. prosince skončil u verze 94 na 10 258,69 USDT (+2,6 %, propad 1,4 %, 1 040 obchodů) a u verze 93 na 10 311,01 USDT (+3,1 %). BTC mezitím ztratil 24 %. Bez tří nejlepších dní by byla verze 94 na −0,1 %. Tři týdny nic nedokazují a verze 94 vznikla až po prvním pohledu na prosinec s verzí 93.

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

Zmrazená verze 93 je jediná, která na tato léta šla bez jakékoli předchozí znalosti výsledku, a své podmínky nesplnila. Každý další pohled na stejné období zvyšuje šanci na náhodný úspěch. Verze 94 je sedmá.

**Oprava koše.** V roce 2026 se do výběru dostaly perpetualy na akcie, indexy a komodity. Pravidlo spotového páru je vyřadilo, zároveň ale vyřadilo i velké kryptoměny bez spotového páru v daném období, například HYPE, FARTCOIN nebo XMR. Kdyby se odstranily jen akcie a komodity, vydělala by verze 93 asi 13 % ročně a rok 2026 by skončil přibližně na nule. Výhoda spotového pravidla tedy není samozřejmá.

**Proč nezůstala verze 93.** Nezávislá kontrola zjistila, že asi polovina jejího zisku v letech 2025 a 2026 pochází z pádu trhu a že se 40 měnami by byl rok 2026 ztrátový. Verze 94 obojí omezuje. Citlivost na trh klesla z −0,115 na −0,059, propad z 11,4 na 6,2 %. Cenou je nižší výnos.

## Nezávislá kontrola

Čtyři recenzenti prošli výpočty, data, časování a živý kód a další čtyři se jejich nálezy pokusili vyvrátit. Kontrola se týkala verze 93, ze které 94 přebírá data, příznaky, učení i živý kód.

- **Nahlížení do budoucnosti se nenašlo.** Po odříznutí nebo znehodnocení všech pozdějších dat zůstaly dřívější váhy beze změny.
- **Zisk je skutečná aritmetika.** Účet napsaný od nuly vyšel na +47,19 % proti +47,2 % u verze 93.
- **Živý kód odpovídá výzkumu.** Po opravě stáří mincí mají váhy verze 94 s výzkumem korelaci 0,9996.
- **Opravené chyby bota:** načtení nového modelu bez restartu, zákaz použít model na dny, ze kterých se učil, zrušené kontrakty, poškozený stav, zamčené tabulky, výpadky cen a platby na začátku hodiny.

## Spuštění

### V cloudu, bez vlastního počítače

`forward94.py` vede účet verze 94 a kontrolní účet verze 93 podle denního archivu Binance. Má asi den zpoždění, jinak používá stejný kód. Soubor `.github/workflows/ucet94.yml` ho spouští dvakrát denně v GitHub Actions. Začne fungovat po sloučení do hlavní větve `main`. Výsledky se ukládají do větve `ucet94`, jejíž úvodní stránka ukazuje stav účtu. Repozitář je veřejný, výsledky proto uvidí každý.

### Ve Windows na živých cenách

Bot potřebuje Python 3.11 až 3.13 a vlastní prostředí. Místní archiv k provozu nepotřebuje.

```powershell
py -3.13 -m venv .venv94
.\.venv94\Scripts\python.exe -m pip install -r requirements94.txt
.\.venv94\Scripts\python.exe -m unittest test_bot94
.\.venv94\Scripts\python.exe bot94.py --once
```

První průchod hned otevře portfolio. Stálý provoz zařídí Plánovač Windows.

```powershell
.\bot94_task.ps1 install
```

| Příkaz | Účinek |
|---|---|
| `.\bot94_task.ps1 status` | Stav úlohy |
| `.\bot94_task.ps1 pause` | Zastaví bota po aktuálním cyklu |
| `.\bot94_task.ps1 resume` | Znovu ho spustí |
| `.\.venv94\Scripts\python.exe bot94.py --status` | Hodnota účtu, pozice, poslední dny a případná chyba |

Přehled je v `reports/bot94/stav.md`, obchody, financování a denní rozhodnutí v `data/bot94`. Po výpadku bot doplní zmeškané platby financování a pokračuje dalším rozhodnutím. Počítač nemusí běžet nepřetržitě, uživatel ale musí být přihlášený. Pozdější obměna během dne výsledek v přehrání verze 93 výrazně nezhoršila.

**Živé rozhraní futures zatím neběželo.** Cloudové prostředí, kde bot vznikl, dostává od `fapi.binance.com` chybu 451 kvůli umístění. Pokud ji uvidíte i doma, zůstává archivní účet v cloudu.

## Čtvrtletní doučení

Model platí pro čtvrtletí od 1. října 2026. Další je potřeba k 1. lednu 2027. Binance zveřejňuje měsíční archivy až několik dní po konci měsíce, proto příkaz spusťte zhruba 5. ledna. Do té doby bot pokračuje se starým modelem, podle zkoušek na tom záleží málo.

```powershell
.\.venv94\Scripts\python.exe train94.py --quarter 2027-01-01 --update
```

Poprvé stáhne přibližně 2 GB veřejných archivů do `data/trend91`. S tabulkami počítejte asi s 10 GB na disku a 16 GB operační paměti. Běžící bot si nový model načte sám. Pro účet v cloudu je potřeba nové soubory z `models94` a `models93` uložit do Gitu.

## Kdy výsledku věřit

Podmínky jsou zapsané v [plan94b.json](plan94b.json). První vyhodnocení proběhne 23. června 2027, druhé 23. prosince 2027. Účet musí být v zisku po nákladech i po odečtení pohybu trhu, s propadem do 15 % a s obchody aspoň v 90 % týdnů. Změna pravidel zakládá nový účet.

## Omezení

- Shorty v malých mincích mohou při prudkém růstu prodělat víc než vložený díl. Limit na měnu a rozložení do desítek pozic riziko snižují, neruší.
- Přehrání nezná nucené snižování pozic burzou (ADL) ani likvidaci.
- Zajištění proti trhu je odhad z posledních 60 dní. V prudkém obratu může selhat.
- **Skutečné peníze:** podle sekundárních zdrojů Binance od 1. července 2026 omezila služby pro obyvatele EHP a perpetualy podléhají zvláštní regulaci. Oficiální oznámení jsme neověřili. Před úvahou o skutečném účtu je nutné zjistit, kde lze takové kontrakty z Česka legálně obchodovat. Virtuálního provozu se to netýká.

## Zopakování výzkumu

| Soubor | Účel |
|---|---|
| `data91.py`, `data92.py`, `panel91.py`, `panel92.py` | Archivy včetně zrušených párů s kontrolou SHA-256 a sestavení tabulek |
| `cross93.py`, `model93.py`, `develop93.py`, `holdout93.py` | Příznaky, stromy, vývoj a jednorázová kontrola verze 93 |
| `combine93.py`, `crypto93.py`, `robust93.py` | Složení s trendem, oprava koše, zkoušky odolnosti verze 93 |
| `neutral94.py` | Vývoj verze 94, s `--open` roky 2025 a 2026 |
| `robust94.py` | Zkoušky odolnosti verze 94 |
| `replay93.py --94` | Přehrání účtu verze 94 po hodinách |
| `verify94.py` | Živý kód nad archivem proti výzkumu |
| `forward94.py --begin 2026-12-01 --box data/forward94/prosinec` | Prosincové přehrání |
