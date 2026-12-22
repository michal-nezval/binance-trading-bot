# Bot 93 · Portfolio longů a shortů, které nesází na směr trhu

22. prosince 2026 · Binance USDT-M perpetualy · virtuální účet 10 000 USDT · veřejná data bez klíčů

**Po opravě koše vydělal účet v letech 2025 a 2026 po nákladech 47,2 % (22,4 % ročně) s největším propadem 11,4 %. Obchodoval každý den, průměrně čtyřicetkrát.** Oprava ale vznikla až po otevření kontrolního období. Předem zmrazená verze vydělala jen 8,6 % ročně, v roce 2026 prodělala 7,4 % a podmínky nesplnila. Ziskovost proto může potvrdit až virtuální účet na nových datech.

## Co bot dělá

Jednou denně po půlnoci UTC seřadí 60 nejobchodovanějších kryptoměn. Nejsilnější koupí, nejslabší prodá nakrátko. Obě strany mají podobnou velikost, takže pohyb celého trhu se z větší části vyruší. Vydělávají jen rozdíly mezi měnami.

- **Pořadí** je průměr dvou pohledů. První je pevná kombinace sazby financování za 3 a 14 dní a síly měny za 7, 14 a 30 dní. Druhý jsou rozhodovací stromy LightGBM, které se každé čtvrtletí učí z celé minulosti.
- **Velikost:** součet absolutních hodnot pozic odpovídá nejvýše hodnotě účtu, jedna měna má nejvýše 5 %. Páka nad 1 se nepoužívá.
- **Klidné změny:** každý den se portfolio posune o pětinu k novému cíli. Nižší obrat šetří poplatky.
- **Ochrana:** při propadu účtu o 20 % bot vše uzavře a čeká na člověka.
- **Plnění:** virtuální pokyn projde skutečnou veřejnou knihou objednávek, zaplatí 0,05 % a skutečné sazby financování. Co kniha nevyplní, to bot nekoupí.

Cestu k penězům na burze bot nemá. Neumí odeslat pokyn a nezná žádný klíč.

## Výsledky

Přehrání účtu po hodinách se zrušenými kontrakty, minimálním pokynem a skutečným financováním. Vývojové období znamená, že se na něm pravidla vybírala. Stromy i tam předpovídaly jen data, která při učení neviděly.

| Účet 10 000 USDT po opravě koše | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 do 29. 11. |
|---|---:|---:|---:|---:|---:|---:|
| Skluz 0,05 % | +80,2 % | +14,7 % | +8,3 % | +26,2 % | +27,0 % | +15,9 % |
| Skluz 0,20 % | +68,7 % | +7,7 % | +2,2 % | +18,5 % | +19,2 % | +10,0 % |

V letech 2025 a 2026 bylo ziskových 74 % měsíců a 63 % týdnů. Nejhorší měsíc skončil −2,1 %. Nejdelší čekání na nové maximum trvalo 175 dní, ve vývojovém období 277 dní.

### Zmrazená verze a verze po opravě

| Denní výpočet, leden 2025 až listopad 2026 | Ročně | Horší skluz | O dvě hodiny později | Propad | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|
| Zmrazená před otevřením | +8,6 % | +4,0 % | +6,4 % | 13,0 % | +25,5 % | **−7,4 %** |
| Po opravě koše | +21,6 % | +16,6 % | +20,8 % | 10,8 % | +24,9 % | +14,0 % |

Binance v roce 2026 přidala perpetualy na akcie, indexy a komodity (GOOGL, SPY, NVDA, stříbro, ropa). Podle obratu se dostaly do koše, přestože se pravidla učila na kryptoměnách. Oprava pouští do koše jen mince, které mají v daný den spotový pár s USDT nebo USDC. Pravidlo dává smysl i bez znalosti výsledku, chybu jsme ale našli až po něm.

### Zkoušky odolnosti na letech 2025 a 2026 po opravě

| Zkouška | Ročně |
|---|---:|
| Bez deseti nejvýnosnějších mincí | +7,9 % |
| Čtyři náhodné poloviny koše | +6,4 až +19,1 % |
| Jen 30 nejobchodovanějších měn | +13,4 % (rok 2026 −5,5 %) |
| Náhodné pořadí měn | přibližně −8 % |
| Obrácené pořadí | −25,6 % |

Živý kód jsme spustili den po dni nad archivem za 42 dní od 10. října 2026. Skončil na 10 146,70 USDT, výzkumný výpočet na 10 134,56. Váhy portfolia měly korelaci 0,996.

### První data, která nikdo neviděl

Prosinec 2026 nepoužil výzkum ani oprava koše. Zmrazeného bota jsme na něj pustili až po uložení pravidel do Gitu, od 1. do 20. prosince.

| Účet 10 000 USDT | Výsledek | Propad | Bez tří nejlepších dní | Obchody | BTC |
|---|---:|---:|---:|---:|---:|
| Skluz 0,05 % | +2,6 % | 1,8 % | +0,1 % | 860 za 20 dní | −22,1 % |
| Skluz 0,15 % | +2,3 % | 2,0 % | −0,1 % | 863 za 20 dní | −22,1 % |

Dvacet dní je málo. V letech 2025 a 2026 skončilo v zisku 66 % podobně dlouhých období a trh navíc klesal, což botovi vyhovuje. Sazby financování za prosinec ještě nejsou v archivu, `december93.py` je počítá z prémiového indexu. Na listopadu měl tento odhad se skutečností korelaci 0,89. První běh skončil neplatnou hodnotou, protože v archivu za 21. prosince chybělo 11 kontraktů. Období jsme proto zkrátili o tento den, pravidla zůstala.

## Co nevyšlo

| Pokus | Myšlenka | Vývoj | Kontrola 2025 a 2026 |
|---|---|---|---|
| [91](PLAN91.md) | Nákup rostoucích měn na spotu | 28 % ročně | −9,7 % na USDT, −11,8 % na USDC |
| [92 A](PLAN92.md) | Trend na obě strany s perpetualy | kladný | −2,2 % |
| [92 B](PLAN92.md) | Inkaso financování se zajištěním na spotu | 10 až 11 % ročně | −1,6 % na USDT, +0,2 % na USDC |
| [93](PLAN93.md) | Rozdíly mezi měnami, zmrazená verze | kladný každý rok | +8,6 % ročně, rok 2026 záporný |

Kontrolní období sloužilo čtyřem hypotézám. S každou další roste šance na náhodný úspěch.

## Spuštění ve Windows

Bot potřebuje Python 3.11 až 3.13 a vlastní prostředí. Místní archiv k provozu nepotřebuje, historii si načte z veřejného rozhraní Binance.

```powershell
py -3.13 -m venv .venv93
.\.venv93\Scripts\python.exe -m pip install -r requirements93.txt
.\.venv93\Scripts\python.exe -m unittest test_bot93
.\.venv93\Scripts\python.exe bot93.py --once
```

První průchod hned otevře portfolio. Stálý provoz zařídí Plánovač Windows.

```powershell
.\bot93_task.ps1 install
```

| Příkaz | Účinek |
|---|---|
| `.\bot93_task.ps1 status` | Stav úlohy |
| `.\bot93_task.ps1 pause` | Zastaví bota po aktuálním cyklu |
| `.\bot93_task.ps1 resume` | Znovu ho spustí |
| `.\.venv93\Scripts\python.exe bot93.py --status` | Hodnota účtu, pozice a poslední dny |

Přehled je v `reports/bot93/stav.md`, obchody, financování a denní rozhodnutí v `data/bot93`. Rozhodnutí se ukládá před plněním. Po výpadku bot doplní zmeškané platby financování a pokračuje dalším rozhodnutím. Počítač nemusí běžet nepřetržitě, stačí po půlnoci UTC (1.00 v zimě, 2.00 v létě). Při pozdějším zapnutí proběhne obměna hned po startu, za horší nebo lepší ceny.

## Čtvrtletní doučení

Model platí pro čtvrtletí od 1. října 2026. Další je potřeba **k 1. lednu 2027**. Binance zveřejňuje měsíční archivy až několik dní po konci měsíce, proto příkaz spusťte zhruba 5. ledna. Do té doby bot pokračuje se starým modelem a v přehledu na to upozorní.

```powershell
.\.venv93\Scripts\python.exe train93.py --quarter 2027-01-01 --update
```

Poprvé stáhne přibližně 2 GB veřejných archivů do `data/trend91`, později jen nové soubory. S tabulkami počítejte asi s 10 GB na disku a 16 GB operační paměti. Po doučení bota restartujte příkazy `pause` a `resume`.

Celý postup jsme vyzkoušeli znovu pro říjen 2026. Kvůli zaokrouhlování nevznikne bajt po bajtu stejný soubor, předpovědi obou modelů ale řadily měny s korelací 0,997.

## Kdy výsledku věřit

Podmínky jsou zapsané v [plan93b.json](plan93b.json) před prvním spuštěním. První vyhodnocení proběhne po šesti měsících, druhé po dvanácti. Účet musí být v zisku po nákladech, s propadem do 20 %, obchodovat aspoň v 90 % týdnů, mít průměrný skluz nejvýše 0,15 % a zůstat v zisku i bez tří nejlepších dní. Změna pravidel zakládá nový účet.

Jeden dobrý ani špatný měsíc nic nedokazuje. Historicky skončil ztrátou zhruba každý čtvrtý měsíc.

## Omezení

- Shorty v malých mincích mohou při prudkém růstu prodělat víc než vložený díl. Limit 5 % na měnu a rozložení do desítek pozic riziko snižují, neruší.
- Přehrání nezná nucené snižování pozic burzou (ADL) ani likvidaci. Při páce do 1 je likvidace celého účtu nepravděpodobná.
- Bot vydělává hlavně při poklesu trhu. Od roku 2021 dosáhl před náklady průměrně 2,8 % v měsících, kdy držené měny klesaly, a 0,7 % v měsících růstu. Dlouhý růst altcoinů může výnos téměř vymazat.
- **Skutečné peníze:** podle sekundárních zdrojů Binance od 1. července 2026 omezila služby pro obyvatele EHP a perpetualy podléhají zvláštní regulaci. Oficiální oznámení jsme neověřili. Před úvahou o skutečném účtu je nutné zjistit, kde lze takové kontrakty z Česka legálně obchodovat. Virtuálního provozu se to netýká.

## Zopakování výzkumu

| Soubor | Účel |
|---|---|
| `data91.py`, `data92.py` | Stažení archivů včetně zrušených párů, kontrola SHA-256 |
| `panel91.py`, `panel92.py` | Sestavení tabulek |
| `cross93.py`, `model93.py`, `develop93.py` | Příznaky, stromy, vývoj |
| `holdout93.py` | Jednorázová kontrola zmrazené verze |
| `crypto93.py`, `robust93.py` | Verze po opravě koše a zkoušky odolnosti |
| `replay93.py --crypto` | Přehrání účtu po hodinách |
| `verify93.py` | Živý kód nad archivem proti výzkumu |
| `december93.py` | Zmrazený bot na prosinci 2026 |
