# Intradenní obchody na Binance nanečisto

Projekt simuluje obchodování na Binance Spot z veřejných dat. Žádné objednávky na burzu neposílá. Dosavadní testy neprokázaly dlouhodobou ziskovost.

## Bot 94 · hlavní kandidát

[Bot 94](BOT94.md) drží portfolio longů a shortů na perpetualech, zajištěné proti pohybu trhu, a každý den ho obměňuje. V přehrání let 2025 a 2026 vydělal po nákladech 16 % ročně. Rozhodne virtuální účet na nových datech od 23. prosince 2026. Spuštění v cloudu i ve Windows popisuje stejný dokument.

## Aktuální vývoj na USDC

- [Archiv 32](USDC32.md) sbírá obchody a knihy objednávek pro osm párů. Průběh je v `data/history32/status.json`. Počet stažených dní nezaručuje úplnost knih po kontrole kvality.
- [Virtuální účet 86](USDC86.md) zaznamenává předpovědi před zveřejněním výsledků. Spuštění na novém počítači vyžaduje místní model a kontrolní soubory.
- [Pokusy 89 a 90](USDC90.md) vyhodnocují objem obchodů a velikost pozice. Starší simulace níže používají USDT.

## Příprava a kontrola ve Windows

Pro základní testy stačí Python 3.10, knihovny z `requirements.txt` a pro testy WebSocketu také Node.js. V PowerShellu v kořeni projektu spusťte

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest test_history24 test_history24_pair test_forward86
node --test test_ws_flow.cjs test_ws_refresh.cjs test_regime25_view.cjs
```

Tyto testy nespouštějí plánované úlohy ani stahování archivu. Část integračních testů se bez místních podkladů přeskočí. Složky `data/` a `reports/` obsahují místní archivy, modely, stav účtů a vygenerované přehledy. Git je neukládá, takže odkazy do nich fungují až po vytvoření výstupů.

Volitelný mobilní přehled má vlastní nasazení mimo repozitář. Adresu serveru čte z `data/history24/mobile-site.txt` ve tvaru `demo.example.chatgpt.site`. Přihlašovací údaje do tohoto souboru nepatří. Sběr veřejných dat funguje i bez něj.

## Původní simulace na USDT

[Osm směrů vývoje a jejich stav](VYLEPSENI.md) · [Test časů prodeje](reports/flow25/exit-check/index.html) · [Hodinový směr trhu](reports/flow25/regime/index.html) · [Reakce altcoinů na BTC](reports/flow25/lead/index.html)

Projekt má pět procesů pro simulace a šestý proces pro porovnání modelů účtu 24. Používají veřejná data Binance Spot, nepoužívají klíče a nemají funkci k podání objednávky. Každý účet začíná s 10 000 virtuálními USDT. Výsledky účtů se nesčítají.

## Dlouhodobý provoz ve Windows

V PowerShellu v kořeni projektu použijte `.\paper_tasks.ps1 status`. Stav ukazuje úlohy v Plánovači Windows, čas příští kontroly a poslední dva řádky z každého provozního záznamu. Zkontrolujte i čas pozorování v [přehledu BTC](reports/day/paper.html), [přehledu osmi měn](reports/reversal/paper.html), [přehledu účtu 23](reports/websocket/paper.html), [přehledu účtu 24](reports/learning24/paper.html) a [přehledu účtu 25](reports/flow25/paper.html). Samotný stav Running nepotvrzuje dostupnost cen.

| Příkaz | Účinek |
| --- | --- |
| `.\paper_tasks.ps1 install` | Zaregistruje chybějící úlohy pro přihlášeného uživatele a spustí všech šest procesů. |
| `.\paper_tasks.ps1 stop` | Zakáže obnovu úloh a požádá běžící simulace o ukončení po aktuálním cyklu. |
| `.\paper_tasks.ps1 start` | Obnoví automatické spouštění všech šesti procesů. |
| `.\paper_tasks.ps1 remove` | Zastaví automatický provoz a odebere úlohy z Plánovače. Historie zůstane zachovaná. |

Úlohy `BinancePaper-<uživatel>-*` pro `bot`, `basket`, `ws_paper`, `paper24` a `paper25` běží skrytě přes `pythonw.exe` s běžnými uživatelskými právy. Spouštějí se při přihlášení a každých pět minut se Plánovač pokusí spustit chybějící proces. Současné kopie blokuje nastavení úloh a zámek souboru. Po chybovém ukončení má Plánovač ještě tři pokusy s minutovým odstupem. Záznamy v `data/paper-runtime` se po 2 MB střídají, pro každou simulaci zůstávají tři předchozí soubory.

Terminál ani Codex není potřeba nechávat otevřený. Windows musí běžet s přihlášeným uživatelem a přístupem k internetu. Zamknutí obrazovky nevadí. Během spánku nebo vypnutí nejsou dostupné nové snímky knihy. Úlohy nemění nastavení napájení. Před přesunutím projektu nebo Pythonu použijte `remove` a po přesunu `install`. Úlohy používají absolutní cesty. 

## Účet 25 · tok obchodů a směr trhu

[Test nákupní podpory](reports/flow25/support/index.html) porovná úbytek nákupních objednávek s prodeji na stejných cenách a ukáže dopad dvou filtrů na celé virtuální účty.

[Test velikosti pozice](reports/flow25/sizing/index.html) porovnává dva pevné limity a snížení rozpočtu podle volatility. [Metodika](UCET_25.md#velikost-pozice-podle-volatility) odděluje simulaci s knihou objednávek od delší kontroly na minutových datech.

[Přehled účtu 25](reports/flow25/paper.html) ukazuje experiment i kontrolu se stejnými vstupními daty. [Metodika účtu 25](UCET_25.md) popisuje filtry pro vstup a model pro dřívější prodej. Jeho doporučení zatím do obchodů nezasahují.

## Účet 24 · průběžné učení

Proces `contest24_live` samostatně [sleduje tři různé modely](reports/learning24/contest/live.html) bez práva zasahovat do obchodů. [Historické porovnání](reports/learning24/contest/index.html) hodnotí 17 testovacích dní po jednom úvodním dni pro trénink.

[Přehled účtu 24](reports/learning24/paper.html) odděluje virtuální obchody, hypotetické příležitosti a noční verze modelu. [Popis učení a testů](UCET_24.md) vysvětluje podmínky nasazení nové verze. Účet používá vlastní WebSocket a čte uzavřené objemy od procesu `basket`.

## Účet 23 · krátkodobý odraz přes WebSocket

[Historický test účtu 23 a kontrolní varianty](UCET_23_TEST.md) popisuje přehrání knihy objednávek, kontrolu plnění a omezení dostupných dat. Živý virtuální účet má [vlastní přehled](reports/websocket/paper.html).

Od 19. prosince 2026 ve 14.58.57 UTC dostává každý zpracovaný snímek také kontrolní varianta. Při spuštění srovnání měly obě varianty po 10 000 virtuálních USDT a nulový počet obchodů. Kontrola pouze vynechává podmínku převahy nákupních objednávek. Má vlastní pozice, denní limit a [deník](reports/websocket/control.csv). Společné spojení posílá oběma tentýž snímek se stejným časem zpracování. Změny obou účtů se zapisují společně v jedné transakci. Kontrolní varianta běží v procesu účtu 23.

V databázi zůstávají tabulky `account` a `journal` pro hlavní variantu. Kontrola používá `control_account` a `control_journal`. Záznam SIGNAL v obou denících od začátku srovnání obsahuje také časovou řadu pro výpočet vstupních podmínek. Každý bod uvádí čas burzy v milisekundách, nejlepší nákupní cenu a podíl nákupní strany. Přesná historie se ukládá při signálu, takže ji lze prověřit i po smazání starších pětisekundových souhrnů.

Úloha `BinancePaper-<uživatel>-ws_paper` používá navíc Node.js 22.4 nebo novější. Proces Pythonu spouští `ws_feed.cjs` se skrytým oknem. Přes [veřejný WebSocket Binance](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly) odebírá změny knihy pro osm párů. Každou knihu sestavuje ze snímku 500 úrovní a navazujících změn. Při mezeře v pořadí vyžádá nový snímek. `node ws_feed.cjs --probe` provede krátkou zkoušku spojení bez zápisu do účtu.

Jakmile na jedné straně zbývá méně než 220 spolehlivě známých cenových úrovní nebo kniha celkem přesáhne 6 000 úrovní, bot připraví na pozadí nový snímek. Přepne se až při stejném čísle aktualizace a přesné shodě cen i množství na nejlepších 100 úrovních každé strany. Ověřená výměna zachová patnáctiminutovou historii strategie. Při skutečné mezeře, ztrátě pokrytí 100 úrovní nebo neshodě se historie daného páru začne sbírat znovu. Přehled počítá výměny od spuštění zdroje dat.

Lokální testy spustí `node --test test_ws_refresh.cjs`. Příkaz `node ws_feed.cjs --probe-refresh` na samostatném veřejném spojení během 25 sekund vyzkouší výměnu u každého páru bez zápisu do účtů. Výsledek uvádí počty přijatých snímků (`counts`), výměn (`refreshes`), neúspěšných pokusů (`failures`) a přerušení (`gaps`).

Účet vyhodnocuje nejvýše jeden čerstvý snímek za sekundu na pár. Archiv `data/ws-paper.sqlite3` drží za posledních sedm dní první dostupný souhrn v každém pětisekundovém intervalu. Surové změny se průběžně zpracovávají v paměti. Deník rozhodnutí a plnění zůstává v databázi, včetně pěti nejlepších úrovní každé strany při signálu a plnění. [Deník ke stažení](reports/websocket/trades.csv) obsahuje jen obchodní rozhodnutí. Výpadky najdete v tabulce `journal` pod označením GAP.

Za posledních 15 minut porovnáváme maximum nejlepší nákupní ceny v prvních 12 minutách s minimem v posledních třech. Po poklesu alespoň o 0,8 % hledáme odraz o 0,15 až 0,60 % a kladnou změnu za 30 sekund. V alespoň 60 % snímků poslední minuty musí kupující tvořit alespoň 55 % viditelného objemu v USDT do 0,10 % od středové ceny. Jde o nejvýše 100 úrovní každé strany. Na začátku a po výpadku sbíráme nové pozorování po dobu přibližně 15 minut. Nutných je alespoň 450 snímků, z toho alespoň 30 v poslední minutě.

První pár splňující podmínky dostane přednost. Nákup se zkusí na novější knize za jednu až pět sekund. Při výpadku se zruší. Účet drží nejvýše jednu pozici do 1,25 % hotovosti. Nákup nesmí přesáhnout desetinu hloubky slabší strany knihy a rozpětí musí být do 0,08 %. Vstup i výstup zahrnují poplatek 0,10 % a rezervu na skluz 0,05 % na každé straně. Při poklesu nejlepší nákupní ceny o 0,8 % proti průměrné ceně nákupu před náklady, čistém zisku alespoň 1,5 % nebo po 60 minutách vznikne rozhodnutí prodat. Od dalšího snímku s odstupem alespoň sekundy se čerpají viditelné nabídky. Výpadek nebo nedostatečná likvidita mohou prodej zpozdit. Nové vstupy jsou možné do 22.55 UTC, nejvýše třikrát za den, s odstupem alespoň 30 minut od uzavření pozice. Tyto parametry jsou experimentální.

## Ruční spuštění bez Plánovače

| Účet | Přehled | Spustit | Zastavit |
| --- | --- | --- | --- |
| Odrazy na osmi párech, verze 2 | [Stav účtu](reports/reversal/paper.html) | `python basket.py run` | `python basket.py stop` |
| Původní BTC a Vlnky | [Stav účtu](reports/day/paper.html) | `python bot.py run` | `python bot.py stop` |

Ruční spuštění používejte jen s vypnutými automatickými úlohami. Příkazy spouštějte z kořene projektu v samostatných terminálech s Pythonem 3.10 nebo novějším. Pro jednorázovou aktualizaci nahraďte `run` za `once`.

## Indikátory v přehledu

V [grafu](reports/reversal/paper.html) lze vybrat jeden z osmi párů, skrýt průměry a pásma nebo se šipkami pohybovat mezi 96 uzavřenými čtvrthodinami. Každý bod vychází z posledních 240 uzavřených svíček. Čas udává konec čtvrthodiny v UTC. Aktuální rozpracovaná svíčka do výpočtu nevstupuje. Účet Velikost podle RSI používá RSI pro omezení velikosti pozice. Ostatní indikátory v grafu jsou informativní.

V [minutovém testu](reports/universe/main/minute.csv) jsme ke strategii Růst a odrazy přidali vždy jeden filtr. Rozhodnutí vychází ze závěru před patnáctiminutovým čekáním na nákup. Po zamítnutí kandidáta se jeho kapitál nepřiděluje jiné měně. Od ledna 2022 do konce listopadu 2026 vyšly při běžných nákladech tyto výsledky.

| Pravidlo | Nákupy | Výnos ročně | Max. propad |
| --- | ---: | ---: | ---: |
| Původní strategie | 455 | +13,60 % | 16,82 % |
| EMA 20 nad EMA 50 | 248 | +6,94 % | 10,26 % |
| RSI 14 pod 30 při odrazu, nad 50 při růstu | 307 | +13,23 % | 8,64 % |
| MACD (12, 26) nad signální EMA 9 | 198 | +5,49 % | 12,80 % |
| Závěr pod dolním pásmem při odrazu, nad horním při růstu | 106 | +6,35 % | 9,28 % |

První EMA začíná prostým průměrem, RSI používá Wilderovo vyhlazení. Pásma vycházejí z průměru 20 závěrů a dvou populačních směrodatných odchylek. Popis indikátorů nabízí Fidelity pro [EMA](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/ema), [RSI](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI), [MACD](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/macd) a [Bollingerova pásma](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/bollinger-bands). Konkrétní vstupní podmínky jsou naše výzkumné volby.

V [letech 2019 a 2020](reports/universe/early/minute.csv) chyběla pro 19 vstupů souvislá historie. Na zbývajících příležitostech dosáhla varianta bez filtru (`available`) 7,52 % ročně při propadu 15,05 %. S RSI to bylo 5,55 % při propadu 10,84 %.

Pro [měsíčně obměňovaný koš](reports/universe/top/selection.csv) se 24 předem vybraných párů řadí podle mediánu denního obratu v USDT za předchozích 30 dní. Používáme jen dny kompletní pro všechny páry, nejméně 27 dní. Každý titul si při zařazení zachovává vlastní historii. V [první osmičce](reports/universe/top/minute.csv) přinesla původní strategie 11,73 % ročně při propadu 12,20 %, s RSI 10,05 % při propadu 10,92 %. [Ostatní skupiny](reports/universe/technical.csv) mají pouze čtvrthodinovou simulaci. Výběr 24 dnes známých měn i předchozí znalost období omezují vypovídací hodnotu výsledků.

Po přípravě archivů a výstupů kapitol o růstu a starším období lze test zopakovat. Příkaz s `--download` doplní scházející minutové ceny první osmičky z veřejného rozhraní Binance.

```powershell
python universe.py
python universe.py --download
python technical_test.py
python technical_test.py --minutes main
python technical_test.py --minutes top
python technical_test.py --minutes early
```

## Velikost podle RSI

Sedmý virtuální účet ukládá hodnotu RSI 14 při vzniku signálu. U odrazu s RSI pod 30 dovolí nejvýše 35 % kapitálu, u růstu s RSI nad 50 nejvýše 20 %. Jinak je limit 10 %. Každý současný kandidát smí použít nejvýše svůj rovný díl z 60 % účtu. Velikost nad 20 % je navíc omezena šestinou kapacity podle historického obratu. Odpovídá to nejvýše 0,5 % odhadovaného pětiminutového objemu při rovnoměrném obchodování. Hloubka knihy a spread dále omezují simulované nákupy.

V [minutovém testu hlavního koše](reports/rsi/main/sizes.csv) od ledna 2022 do listopadu 2026 dosáhla varianta `guarded` výnosu 14,14 % ročně při maximálním propadu 11,88 %. [Propad](reports/rsi/main/drawdown.csv) měří pokles celkové hodnoty účtu včetně otevřených pozic z předchozího maxima. V tomto testu hodnota klesla ze 17 398,82 USDT dne 23. listopadu 2024 na 15 332,12 USDT dne 19. prosince 2024. Předchozí maximum účet znovu překonal až 10. října 2025. Minutové ocenění nezachytí každý pohyb uvnitř minuty.

Při horším plnění klesl roční výnos na 8,32 %. Na [obměňovaném koši](reports/rsi/top/sizes.csv) vyšlo 11,53 % ročně. Ve [starším období](reports/rsi/early/sizes.csv) vyšlo 6,93 % ročně, při horším plnění −2,20 %. Pro [únor až prosinec 2021](reports/rsi/2021/sizes.csv) činil výnos za těchto jedenáct měsíců 41,90 %. Zde chyběla pro 18 vstupů souvislá historie RSI. Srovnávací řádek `available` používá stejnou dostupnost dat. Historii jsme používali při vývoji a výnosy nezaručují budoucí zisk.

Po testech indikátorů spusťte následující příkazy. Druhý doplní veřejné minutové archivy pro rok 2021. Pro další přepočty lze vynechat `--download`.

```powershell
python rsi_split.py all
python rsi_2021.py --download
python rsi_size.py early 2021 main top
```

## Jak záleží na rychlosti nákupu

Po úspěšném načtení plánuje `basket.py` další kontrolu na první sekundu po hranici minuty podle času Binance. Načtení cen a knihy poté trvá další čas. Chyby API zachovávají pauzu pro opakování. Čas posledního snímku nepředstavuje příslib, kdy by se podařilo nakoupit.

V [samostatném historickém testu](reports/seconds/summary.csv) jsme pro 455 příležitostí účtu Velikost podle RSI z ledna 2022 až listopadu 2026 doplnili první tři minuty od plánovaného vstupu v sekundovém rozlišení. Ceny a součty objemu se kontrolují proti minutovým datům. Po zpoždění 10, 40, 70 nebo 120 sekund se během 10 nebo 60 sekund postupně nakupuje za průměrnou cenu váženou objemem dané sekundy s modelovanými náklady. Každá nákupní část musí dosáhnout alespoň 10 USDT. Zbytek zůstává v hotovosti. Po třetí minutě pokračuje simulace po minutách. Zásah stopu má vliv nejdříve na další interval.

Při čekání 10 sekund a minutě na nákup vychází tento [přepočet účtu od začátku](reports/seconds/concentration.csv). Poslední sloupec vynechává tři nejlepší obchodní dny daného scénáře a znovu počítá velikosti dalších pozic.

| Model plnění | Využito z plánované částky | Ročně | Max. propad | Ročně bez tří dnů |
| --- | ---: | ---: | ---: | ---: |
| Běžný | 94,8 % | +14,51 % | 11,25 % | +9,23 % |
| Pouze objem ve směru obchodu | 85,0 % | +13,49 % | 11,12 % | +8,02 % |
| Horší plnění | 75,8 % | +8,20 % | 13,79 % | +3,21 % |
| Horší plnění a objem jen ve směru obchodu | 60,2 % | +6,09 % | 12,59 % | +2,27 % |

Běžný model používá limit 2 % objemu a skluz 0,05 % na každé straně, horší model 0,5 % objemu a skluz 0,20 %. Poplatek je vždy 0,10 % na každé straně. Směrový limit používá obrat agresivních nákupů při nákupu a agresivních prodejů při prodeji. Cena je stále průměrem všech obchodů v intervalu. Sekundové ceny neobsahují historickou hloubku knihy. Živé virtuální účty používají snímky knihy a signály zachycené za běhu. Výsledky tohoto experimentu jim nelze připsat.

Po přípravě historie pro RSI a měsíční koše spusťte následující příkazy. První stáhne jen krátké úseky kolem plánovaných nákupů přes veřejnou službu Binance.

```powershell
python seconds.py --download
python second_replay.py
```

## Načasování nákupu po propadu

[Pokus s minutovými cenami](reports/reversal_timing/main/summary.csv) mění pouze odrazovou část účtu Velikost podle RSI. Signál vzniká po uzavření čtvrthodiny. Nákup se simuluje v minutě začínající jednu minutu po rozhodnutí, při zkoušce zpoždění po třech. Urychlené nákupy používají obrat známý při vzniku signálu. U každé varianty má účet stejný počáteční zůstatek a vynechaný nákup neuvolní prostředky k navýšení ostatních současných nákupů.

| Rozhodnutí po signálu | Hlavní koš ročně | Obměňovaný koš ročně |
| --- | ---: | ---: |
| Po 15 minutách, původní pravidla | 14,14 % | 11,53 % |
| Okamžité rozhodnutí | 9,61 % | 9,78 % |
| První růstová minuta | 13,78 % | 10,95 % |
| První minuta s převahou agresivních nákupů | 15,58 % | 9,61 % |
| Obě podmínky ve stejné minutě | 14,25 % | 11,59 % |
| Obě podmínky, jinak nákup po 15 minutách | 14,97 % | 12,39 % |
| Výběr pravidla podle předchozích výsledků | 13,48 % | 10,38 % |

Tabulka uvádí složené roční výnosy od ledna 2022 do listopadu 2026 při běžných nákladech. Růstová minuta má závěr nad otevřením, převaha nákupů znamená přes polovinu zobchodované hodnoty v USDT. Čekání na potvrzení končí po patnácti minutách. [Kontrolní test](reports/reversal_timing/main/controls_summary.csv) při stejném předem známém limitu velikosti a čekání 15 minut vyšel na 14,22 % ročně, při čekání 30 minut na 9,40 %. Půlhodinová varianta vynechala dva příliš pozdní vstupy.

[Měsíční výběr](reports/reversal_timing/main/selection.csv) hodnotí posledních 12 signálních dnů před začátkem měsíce. Pro každý den přehraje alternativy se stejnou částkou a srovná je s původním pravidlem při běžných i vyšších nákladech. Vynechá den s největší výhodou dané varianty a zvolí ji pouze při kladném průměrném rozdílu v obou scénářích. Jinak zůstane u původního pravidla. Výběr pro aktuální měsíc se nemění.

V [párovém testu](reports/reversal_timing/main/paired.csv) změnilo vynechání tří dnů nejvíce zvýhodňujících převahu nákupů její náskok 1,44 procentního bodu na ztrátu 0,90 bodu ročně. Výsledek se nepotvrdil ani na [obměňovaném koši](reports/reversal_timing/top/summary.csv). Všechny pokusy z této části běží pouze v historické simulaci.

Po přípravě předchozích dat lze získat chybějící minutové úseky a přepočítat porovnání.

```powershell
python reversal_timing.py --download
python reversal_timing.py main top early 2021
python reversal_timing.py --controls main top early 2021
python timing_learn.py main top early 2021
python timing_check.py
```

## Rok od spuštění a doba pod maximem

Roční výnos porovnává hodnotu účtu na konci roku s hodnotou na začátku. Maximální propad měří největší procentní pokles od předchozího maxima účtu k pozdějšímu minimu. Do hodnoty účtu se započítává hotovost i průběžná hodnota otevřených pozic po modelových nákladech na prodej. Propad se může rozložit i přes hranici roku.

V [minutové simulaci účtu Velikost podle RSI](reports/recovery/main/daily.csv) vyšel kalendářní rok 2024 na +34,65 %. Přesto účet mezi 23. listopadem a 19. prosincem 2024 klesl ze 17 398,82 na 15 332,12 USDT, tedy o 11,88 %. [Předchozí maximum překonal 10. října 2025](reports/recovery/main/drawdowns.csv). Jde o výpočet ze starších cen při běžných nákladech. Skutečný pokles uvnitř minuty mohl být hlubší.

[Interaktivní srovnání](reports/recovery/index.html) simuluje samostatný start s 10 000 USDT vždy první den měsíce. Za rok se přepočítávají obchody včetně velikostí a dostupných objemů. Před startem se používají pouze informace nutné pro výpočet tržních signálů. Roční období se překrývají a sloužila k vývoji. Podíl úspěšných období nelze vykládat jako pravděpodobnost budoucího zisku.

Na hlavním koši od ledna 2022 do konce listopadu 2026 vyšlo pro účet Velikost podle RSI 47 ziskových období ze 48. Medián byl 12,96 %, nejhorší rok od února 2023 ztratil 0,15 %. V horším scénáři bylo ziskových 33 období, medián klesl na 5,92 %. Nejdelší období pod maximem v souvislém testu trvalo 322 dní, při horším plnění 914 dní. Pro období bez návratu k maximu je uvedena délka do konce testu.

Dvě výzkumné varianty zahájí prodej růstové pozice po dosažení 8% růstu, pokud se následná minutová závěrečná cena vrátí ke vstupní ceně nebo pokud zmizí alespoň polovina růstu. Prodej začíná nejdříve následující minutu. Další dvě varianty půlí první růstovou pozici a při opakovaném signálu na stejném páru další den buď použijí základní velikost, nebo její 1,5násobek. První den každého testu se všechny signály počítají jako nové. Všechny varianty respektují původní limity likvidity a celkový strop 60 %. Žádná z těchto změn nezasahuje do běžících účtů.

Výstup lze obnovit z dat připravených pro účet podle RSI. Rok 2021 má samostatný test od února do prosince a kvůli kratšímu období se do grafu nezapočítává.

```powershell
python recovery.py main top early 2021 --rolling
python recovery.py main top early 2021 --rolling --repeat
python rolling_report.py
```

## Menší nákup po stop-lossu

Osmý účet začal 18. 12. 2026 ve 22.08 UTC s vlastními 10 000 virtuálními USDT. Po uskutečněném virtuálním prodeji na stop-lossu půlí pro daný pár limit podle RSI na následujících sedm kalendářních dnů UTC. Další stop-loss zahájí nové sedmidenní období. Ostatní páry nepřebírají uvolněnou částku. Přísnější omezení podle obratu či knihy objednávek mohou výsledný nákup ještě snížit. Původní účet podle RSI běží souběžně.

| Minutová simulace | Výnos původní | Výnos po změně | Max. propad původní | Max. propad po změně |
| --- | ---: | ---: | ---: | ---: |
| [Hlavní koš 2022 až listopad 2026](reports/risk/main/summary.csv) | 14,14 % | 14,32 % | 11,88 % | 9,62 % |
| Stejný koš při horším plnění | 8,32 % | 8,67 % | 12,81 % | 11,99 % |
| [Měsíčně obměňovaný koš 2022 až listopad 2026](reports/risk/top/summary.csv) | 11,53 % | 11,56 % | 10,56 % | 9,80 % |
| [Starší koš 2019 a 2020](reports/risk/early/summary.csv) | 6,93 % | 6,22 % | 12,06 % | 10,09 % |
| [Únor až prosinec 2021](reports/risk/2021/summary.csv), celkem | 41,90 % | 36,20 % | 13,98 % | 12,56 % |

Výnos je roční složený kromě neúplného roku 2021. Horší plnění znamená nejvýše 0,5 % minutového objemu místo 2 % a skluz 0,2 % místo 0,05 % na každé straně. Na hlavním koši se při běžných nákladech snížil limit u 36 ze 455 nákupů. Po [vynechání tří nejpříznivějších dnů pro změnu](reports/risk/main/paired.csv) klesl rozdíl výnosů na −0,47 procentního bodu ročně. Výhoda ve výnosu je nejistá.

Při [48 samostatných ročních startech](reports/risk/main/stopped_windows.csv) na hlavním koši vyšlo při běžném plnění 48 ziskových období oproti [původním 47](reports/risk/main/windows.csv). V 29 obdobích byl propad menší a v 19 stejný. Při horším plnění měly obě varianty 33 ziskových období. Okna se překrývají, pravidla jsme vybrali po kontrole historie a výsledky nelze přenést přímo na budoucí obchodování.

Ve výstupech je výchozí účet označen `unchanged`, osmý účet `stopped`. Pouze v historické simulaci jsme zkoušeli půlení po dvou ztrátových seancích za týden (`losses`), spojení obou omezení (`brake`), navýšení růstových pozic po ziskovém včerejšku (`boost`), spojení navýšení s oběma omezeními (`adaptive`) a trvalé navýšení růstových pozic (`larger`). Navýšení je o polovinu a zachovává limity podle likvidity i celkový strop 60 %.

```powershell
python risk_replay.py main top --rolling
python risk_replay.py early 2021
python risk_replay.py main top --stops
```

## Úprava růstové pozice během dne

Tento minutový test vychází z osmého účtu a zachovává odrazy, stop-loss i konečný termín prodeje. Pouze u růstových pozic dovolí jednou denně na pár [částečný prodej](reports/trim/main/summary.csv), [přikoupení](reports/trim/add/main/summary.csv) nebo [větší vstup s částečným prodejem](reports/trim/scaled/main/summary.csv). V tabulce je hlavní koš od ledna 2022 do konce listopadu 2026. Poslední sloupec zohledňuje vyšší skluz a menší dostupný objem.

| Změna u růstových pozic | Roční výnos | Max. propad | Roční výnos při horším plnění |
| --- | ---: | ---: | ---: |
| Beze změny | 14,32 % | 9,62 % | 8,67 % |
| Prodej poloviny po čtyřech hodinách | 10,77 % | 8,50 % | 5,76 % |
| Prodej poloviny po růstu o 8 % | 13,48 % | 8,51 % | 7,94 % |
| Přikoupení po poklesu o 2 % pod vstup a pod VWAP | 14,79 % | 10,42 % | 8,72 % |
| Větší vstup rovnou | 15,06 % | 12,31 % | 8,72 % |
| Větší vstup a prodej poloviny po růstu o 8 % | 14,10 % | 10,76 % | 7,88 % |

Každou čtvrthodinu se vyhodnotí právě uzavřená svíčka. Průměrná cena vážená objemem (VWAP) se počítá od plánovaného vstupu v 00.15 UTC. Varianta `fixed` upravuje pozici po čtyřech hodinách. Po první hodině může rozhodnout cena pod vstupem a pod VWAP (`weak`), pokles alespoň 2 % pod vstup při ceně pod VWAP (`dip`) nebo cena pod VWAP s podílem agresivních nákupů na obratu poslední čtvrthodiny pod 40 % (`selling`). Prodej může spustit i samotný růst alespoň o 8 % (`profit`) nebo růst alespoň o 4 % při podílu agresivních nákupů pod 40 % (`fade`).

Prodej poloviny začíná až v další minutě a rozkládá se do pěti dílů podle dostupného objemu. Stop-loss i konečný prodej mají přednost. Větší vstup (`immediate`) zvyšuje cílovou váhu na 1,5násobek. Přikoupení využívá nanejvýš stejný dodatečný rozpočet, polovinu skutečně zaplaceného vstupu a 2 % průměrného minutového obratu z poslední čtvrthodiny. Počítá se s jediným pokusem před 22.45 UTC a stejným limitem účasti na objemu realizační minuty jako při vstupu. Souhrnný limit činí 60 % kapitálu bez páky. Každý nákup i prodej zahrnuje poplatek a skluz. Deník `partial.csv` uvádí skutečně simulované změny uvnitř dne, u většího vstupu rovnou se mění pouze počáteční částka.

Po [vynechání tří dnů s největším přínosem](reports/trim/add/main/paired.csv) zaostal větší vstup o 0,58 procentního bodu ročně a přikoupení po poklesu o 0,39 bodu. V [letech 2019 a 2020](reports/trim/add/early/summary.csv) přikoupení po poklesu snížilo běžný výnos z 6,22 % na 5,75 % ročně. Všechny tyto varianty zůstávají mimo běžící simulaci.

```powershell
python trim_replay.py main top early 2021
python trim_replay.py main top early 2021 --add
python trim_replay.py main top early 2021 --scaled
```

## Shoda 2 a 7 dní

Devátý účet od 18. 12. 2026 ve 22.30 UTC používá stejné signály, RSI, sedmidenní omezení po stop-lossu a limity likvidity jako osmý účet. Mění jen rozdělení kapitálu mezi dvě růstové pozice. O půlnoci UTC se ze všech měn s kladným sedmidenním výnosem vyberou dvě nejlepší podle sedmi dnů a dvě nejlepší podle dvou dnů. Pokud mají obě dvojice společnou právě jednu měnu, zvýší se její limit o polovinu menšího z původních dvou limitů. Druhé týdenní měně se limit o stejnou částku sníží. Z 20 % a 20 % tak vznikne 30 % a 10 %. Dále se zohlední stop-loss, obrat a viditelná kniha. Nové pravidlo neotevírá další pozice.

| Minutová simulace | Osmý účet | Devátý účet | Max. propad osmého | Max. propad devátého |
| --- | ---: | ---: | ---: | ---: |
| [Hlavní koš, leden 2022 až listopad 2026](reports/shape/main/focus/minute.csv) | 14,32 % | 14,62 % | 9,62 % | 9,13 % |
| Hlavní koš, horší plnění | 8,67 % | 9,44 % | 11,99 % | 9,95 % |
| [Měsíčně obměňovaný koš za stejné období](reports/shape/top/focus/minute.csv) | 11,56 % | 12,85 % | 9,80 % | 8,89 % |
| [Starší koš, roky 2019 a 2020](reports/shape/early/focus/minute.csv) | 6,22 % | 5,37 % | 10,09 % | 10,01 % |
| [Únor až prosinec 2021](reports/shape/2021/focus/minute.csv), celkem | 36,20 % | 40,17 % | 12,56 % | 14,87 % |

Výnosy v tabulce jsou složené roční kromě neúplného roku 2021. Ve výstupech označuje `weekly` osmý účet a `favor` devátý. Přísnější varianta `only_shared` vynechává měny bez shody. Na hlavním koši se při [vynechání tří dnů nejvíce zvýhodňujících změnu](reports/shape/main/focus/paired.csv) změnil náskok devátého účtu na ztrátu 0,15 procentního bodu ročně. Při [nákupu po sekundách](reports/shape/main/focus/seconds.csv) s desetisekundovým zpožděním po dobu minuty vyšel výnos osmého účtu 14,72 % a devátého 14,91 % ročně. Při vyšším skluzu a omezení na 0,5 % objemu ve směru obchodu klesly výsledky na 6,00 % a 6,08 %. Všechny uvedené výsledky jsou vývojové simulace.

Další pokusy měnily [výběr celé dvojice](reports/shape/main/screen.csv) nebo [rozdělení původního rozpočtu](reports/shape/main/tilt.csv) podle průběhu týdenního růstu. Používají týdenní změnu, růst bez nejlepšího dne, podíl čistého pohybu na součtu absolutních pohybů, medián změn, největší skok nebo dvoudenní růst. [Samotný dvoudenní výběr](reports/shape/main/minute.csv) na hlavním koši dosáhl 15,07 % ročně, na [obměňovaném koši](reports/shape/top/minute.csv) klesl na 10,30 %. Při chybějících denních závěrech zůstává původní výběr. Oba způsoby výběru používají pouze uzavřené dny.

Po přípravě původních testů RSI, osmého účtu a sekundových dat lze srovnání obnovit následujícími příkazy. Přepínač `--download` doplní scházející minutové úseky z veřejných denních archivů Binance. Výstupy s přepínačem `--focus` jsou ve složce `focus` každého koše.

```powershell
python shape_screen.py
python shape_minute.py --download
python shape_past.py --download
python shape_tilt.py main top early 2021
python shape_minute.py --focus
python shape_past.py --focus
python shape_seconds.py
```

## Kontrola na osmi dalších měnách

Před stažením cen byly vybrány HBAR, ICP, GRT, SAND, MANA, XTZ, CHZ a ZEC proti USDT. Tyto měny nebyly v předchozích třech koších. Pravidla osmého a devátého účtu zůstala stejná, včetně režimu podle BTC. Všechny výsledky pocházejí ze stejného období od ledna 2022 do konce listopadu 2026. Tento test prověřuje přenos na jiné měny. Neslouží jako ověření v novém čase. Výběr měn se souvislou historií může zvýhodňovat ty, které zůstaly obchodovatelné.

| Koš a účet | Složený roční výnos | Max. propad | Výnos ročně při horším plnění |
| --- | ---: | ---: | ---: |
| Hlavní, Menší nákup po stop-lossu | 14,32 % | 9,62 % | 8,67 % |
| Hlavní, Shoda 2 a 7 dní | 14,62 % | 9,13 % | 9,44 % |
| Další měny, Menší nákup po stop-lossu | 0,16 % | 14,50 % | −1,80 % |
| Další měny, Shoda 2 a 7 dní | 0,06 % | 15,46 % | −1,81 % |

Na [nové osmičce](reports/blind/summary.csv) skončilo 501 nákupů devátého účtu při běžných nákladech celkovým ziskem 29,05 USDT z počátečních 10 000. [Rozklad podle typu signálu a měny](reports/blind/attribution.csv) připisuje odrazům +728,19 USDT a růstovým pozicím −699,14 USDT. Růstové obchody ztratily 290,85 USDT i při zpětném odečtení nákladů ze stejných množství. Účet využil 32,27 % součtu rozpočtů po omezení kvůli stop-lossu. Na hlavním koši to bylo 78,40 %. Při horším plnění zůstaly u dvou obchodů neprodané zbytky GRT a ICP, kterým simulace po termínu přiřadila nulovou hodnotu.

V [samostatném testu velikosti účtu](reports/blind/capital.csv) při 1 000 USDT vyšel na dalších měnách roční výnos −0,13 % a propad 21,62 %. Při 50 000 USDT vyšel roční výnos −0,06 % a propad 8,49 %. Tentýž test na hlavním koši vyšel na +16,28 % a +9,71 % ročně. Parametry trhu, minimální nákup a limity objemu se při změně kapitálu nemění. Žádné z těchto změn nezasahují do běžících účtů.

Kontrola před výpočtem ověří všech 910 vah obou hlavních účtů. Následuje sestavení [plánu](reports/blind/plan.csv) ze 480 měsíčních archivů a ověření 519 minutových úseků proti čtvrthodinovým cenám, obratu a agresivním nákupům. U minut s nulovým objemem se přenesená cena nepočítá jako obchod. Výstupy zahrnují [jednotlivá plnění](reports/blind/trades.csv), [roky](reports/blind/years.csv) a [párové srovnání](reports/blind/paired.csv). Rok 2026 je neúplný. Výsledky už byly vyhodnoceny, takže při dalších úpravách tento koš patří k vývojovým datům.

```powershell
python spot_archive.py 2021-12 2026-12 --blind
python blind.py --download
python blind_audit.py
python blind_scale.py
```

## Síla růstu bitcoinu

[Přepínatelné srovnání s držením BTC](reports/strength/index.html) ukazuje desátý a jedenáctý účet od ledna 2022 do konce listopadu 2026. Účty každý den rozhodnou, zda nakoupí dvě vedoucí měny, nebo budou během dne čekat na odraz po prudkém poklesu. Nový účet vyžaduje vedle původních hranic BTC přes 5 % týdně a 10 % za 30 dní také potvrzení obou pohybů vzhledem ke kolísání trhu.

Z 31 uzavřených denních cen BTC počítáme kvadratický průměr 30 denních logaritmických výnosů. Pro období 7 a 30 dní vydělíme logaritmický výnos za danou dobu tímto průměrem násobeným odmocninou počtu dní. Obě hodnoty musejí být větší než jedna. Výběr, limity a postupné prodeje zůstávají stejné jako u účtu Prodej s předstihem. Rozhodnutí vychází pouze z údajů známých do půlnoci UTC. V reálném čase chybějící denní řada pozastaví nové vstupy. V archivu zůstávají dny výpadků vynechané pro obchodování. Pro výpočet kolísání využijeme i poslední ověřený závěr BTC ze dne s výpadkem, pokud se uzavřel přesně o půlnoci. Původní kalendář přípustných obchodů zachováváme pro oba modely.

| Simulace, 10 000 USDT na začátku | Složený roční výnos | Max. propad | Konečný stav | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| Prodej s předstihem | 14,63 % | 9,13 % | 19 560 USDT | 9,44 % |
| Síla růstu BTC | 18,03 % | 8,17 % | 22 588 USDT | 13,09 % |
| Držení BTC | 5,25 % | 67,48 % | 12 860 USDT | 5,19 % |

Pro oba účty platí minutové plnění s náklady uvedenými v dalším oddílu. U BTC předpokládáme jediný nákup a závěrečný prodej se stejnou sazbou poplatku a skluzu. Propad BTC vychází z dostupných čtvrthodinových závěrů, u botů z minutových ocenění. Výnosy jsou pouze historické. Podrobné [výsledky po letech](reports/strength/years.csv) a [porovnání pravidel](reports/strength/summary.csv) označují původní pevnou osmičku jako `main`, měsíční výběr pro růst jako `rotation`, původní signál jako `fixed` a přísnější filtr jako `both`.

Nový filtr omezil růstové dny ze 178 na 112. Celkový počet obchodů klesl ze 455 na 330. V [48 překrývajících se ročních testech](reports/strength/rolling.csv) s počátečním kapitálem 10 000 USDT dosáhl při běžném plnění cíle 30 % při propadu do 20 % ve 12 obdobích. Při zhoršeném plnění jich bylo 9. V obou scénářích skončilo všech 48 období v zisku. Při [posunu hranice](reports/strength/threshold.csv) na 0,9 nebo 1,1 byl roční výnos 17,14 % a 15,75 %. Po vynechání listopadu 2024 vyšlo u hranice 1,0 celkem 12,57 % ročně při běžném a 8,10 % při horším plnění.

**Omezení.** Od ledna 2025 do listopadu 2026 dosáhl přísnější filtr 12,30 % ročně proti 12,17 % u předchozího účtu. Od února do prosince 2021 dosáhl jen 12,10 % za období proti původním 40,17 %. Na méně likvidní osmičce za hlavní období dosáhl 1,53 % ročně. [Kontrolní testy](reports/strength/checks.csv) používají stejná pravidla na jiných datech, která však už vstupovala do vývoje. [Poloviční nákupy](reports/strength/size/summary.csv) při nepotvrzeném růstu dosáhly na hlavním koši 15,74 % ročně při propadu 7,85 %. Samostatný jedenáctý účet od 19. 12. 2026 v 01.32 UTC sleduje přísný filtr bez navýšení velikosti nákupů.

Po přípravě podkladů pro měsíční výběr, předchozí test načasování a starší období lze výsledky sestavit takto. Volba `--download` doplní chybějící veřejné archivy, při opakování stačí lokální data.

```powershell
python strength_replay.py --download
python strength_past.py --download
python strength_size_run.py
python strength_windows.py
python strength_sensitivity.py
python strength_report.py
```

### Četnost obchodů a čekání na první nákup

V [testu četnosti](reports/frequency/summary.csv) zůstávají všechny původní příležitosti účtu Síla růstu BTC. Další pravidlo může vybrat ETH, SOL, XRP nebo DOGE s limitem 10 % kapitálu. Vyhrává první signál daného dne UTC. Při shodě času má přednost původní signál. Pozdější obchod už nelze vybrat podle toho, jak den dopadne. Vstupy používají jednu čekací čtvrthodinu, následně minutové plnění a stejný postupný výstup jako jedenáctý účet.

| Dodatečné pravidlo | Dny s nákupem z 1 795 | Ročně | Max. propad | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| Bez dalšího signálu | 165 | 18,03 % | 8,17 % | 13,09 % |
| V 19.30 UTC nejsilnější měna za čtyři hodiny | 1 790 | 5,93 % | 14,52 % | −1,68 % |
| V 19.30 UTC nejslabší měna za čtyři hodiny | 1 785 | 8,69 % | 10,43 % | 1,25 % |
| Hodinový pokles alespoň 2 % | 959 | 6,34 % | 10,33 % | −1,14 % |
| Hodinový pokles alespoň 3 % | 584 | 9,45 % | 8,22 % | 3,00 % |
| Hodinový pokles alespoň 4 % | 366 | 10,73 % | 7,85 % | 5,37 % |

Poklesy vyžadují nejméně dvojnásobný čtvrthodinový obrat proti průměru 96 předchozích čtvrthodin. Chybějící údaje či nedostatečná likvidita mohou zabránit nákupu. U večerního nákupu nejslabší měny vyšel součin denních výnosů jen za dodatečné obchodní dny na −25,98 % kumulativně. Dvanáct pozdějších původních signálů ustoupilo dřívějším nákupům. Výsledky nelze přičíst k výnosu původního účtu.

[Čekání](reports/strength/wait.csv) měří čas do nejbližšího simulovaného nákupu z deníku při běžném plnění. Startujeme každý den v 07.10 UTC s horizontem 60 dní a požadujeme celou signální i čekací svíčku po spuštění. Bez nákupu do 60 dní víme jen to, že čekání trvalo déle. Nejde o nový výpočet velikosti každého obchodu od nuly. Starty se překrývají a při skutečném provozu může rozhodnout i hloubka knihy. [Mezery ve snímcích účtu](reports/reversal/strength-gaps.csv) delší než tři minuty se zaznamenávají v živém přehledu. Po obnovení simulátor neobchoduje zpětně za nepozorované nabídky.

### Kontrola vstupů po sekundách

Pro [sekundové testy](reports/strength/seconds.csv) jsme ověřili 462 různých tříminutových úseků proti minutové historii. Vstup může začít po deseti sekundách, výstupy se modelují po minutách. Při rozložení nákupu z 60 na 120 sekund stoupl roční výnos přísnějšího účtu z 18,20 % na 19,50 % a při horším plnění z 12,17 % na 14,55 %. Při kombinaci horšího plnění a omezení na objem agresivních obchodů příslušného směru to bylo 8,77 % a 11,22 %. U delšího vstupu se v posledním scénáři nepodařilo doprodat jednu pozici a zbytek byl oceněn nulou. Výpočet pracuje s historickými obchody. Nezná tehdejší knihu objednávek. Běžící virtuální účet nadále nakupuje podle aktuální knihy.

Po přípravě podkladů pro Sílu růstu BTC a minutových archivů ETH, SOL, XRP a DOGE lze použít následující příkazy.

```powershell
python waiting_time.py
python daily_frequency.py
python strength_seconds.py --download
python strength_report.py
```

### Potvrzení nákupním tlakem a druhá minuta vstupu

V [testu návratu kupujících](reports/rebound_flow/summary.csv) se sleduje první hodinový pokles o 2, 3 nebo 4 % při alespoň dvojnásobném obratu. Ověření probíhá během již plánované čekací čtvrthodiny. Vstup může nastat až po jejím uzavření. Každý filtr se testuje samostatně a v kombinaci s účtem Síla růstu BTC. Převaha nákupů označuje podíl obratu iniciovaného kupujícími nad 50 %. Převaha prodejů znamená podíl pod 50 %. Historie nezachycuje celou tehdejší knihu objednávek.

| Dodatečný signál po poklesu 2 %, leden 2022 až listopad 2026 | Obchodní dny | Ročně | Max. propad | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| Bez dodatečného signálu | 165 | 18,03 % | 8,17 % | 13,09 % |
| Růst ceny a převaha nákupů | 463 | 15,29 % | 8,51 % | 10,11 % |
| Růst ceny při převaze prodejů a závěr v horní polovině rozpětí | 307 | 17,85 % | 7,85 % | 12,12 % |

Poslední signál přinesl samostatně na ETH, SOL, XRP a DOGE 0,37 % ročně při běžných nákladech. Při horším plnění ztrácel 0,53 % ročně. Při [kontrole na BTC, BNB, ADA a LINK](reports/rebound_flow/checks.csv) ztrácel 0,75 % ročně již v běžném scénáři. Výběr ze všech osmi měn dosáhl v kombinaci s účtem Síla růstu BTC 17,41 % ročně při 319 obchodních dnech. Běžící účty si ponechaly původní seznam signálů.

V [sekundové simulaci vstupů](reports/strength/entry_split.csv) je stejných 330 plánovaných nákupů. Rozpočet účtu je první minutu dostupný celý, u děleného nákupu se může první minutu utratit nejvýše polovina. Nevyužitá část zůstává k dispozici do konce druhé minuty, pokud nezasáhl stop-loss. Všechny varianty začínají deset sekund po plánovaném vstupu.

| Nákup | Ročně | Max. propad | Využití rozpočtu | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| 60 sekund | 18,20 % | 9,12 % | 94,8 % | 12,17 % |
| 120 sekund | 19,50 % | 9,12 % | 99,1 % | 14,55 % |
| 120 sekund s uvolněním druhé poloviny po minutě | 18,74 % | 8,49 % | 98,9 % | 14,15 % |
| 120 sekund a vyšší váha růstových pozic | 21,58 % | 10,14 % | 99,1 % | 15,71 % |

Přínos delšího vstupu při původní velikosti přetrval i po odebrání tří nejpříznivějších dnů pro tuto změnu. [Rozdíl ročních výnosů](reports/strength/entry_change.csv) pak činil 0,70 procentního bodu. Větší nákup zvyšuje váhu potvrzených růstových pozic až o polovinu při zachování stropů. Od ledna 2025 do listopadu 2026 však při 120 sekundách přinesl 11,83 % ročně proti 12,03 % s původní velikostí. Při horším plnění a omezení na objem v příslušném směru se u obou variant jedna pozice nedoprodala.

Dvanáctý virtuální účet od 19. 12. 2026 v 07.19 UTC zkouší pouze doplnění částečného nákupu. Jeho zdrojem jsou snímky veřejné knihy přibližně po minutě. Na rozdíl od sekundového testu má na dokoupení jediný pokus. Při nákupu v první minutě uloží nevyužitou část původního limitu včetně omezení podle obratu. Potřebuje novější nabídku ve druhé minutě po plánovaném vstupu, nejméně 30 sekund po prvním nákupu. Přepočítá množství i cenu a nesníží původní hranici stop-lossu. Při zásahu stop-lossu, po uplynutí dvou minut nebo bez prvního plnění už nic nedokupuje. Historické výnosy tímto živým testem dosud nebyly potvrzeny.

Po testech četnosti, starších období a sekundových dat spustíte srovnání takto.

```powershell
python rebound_flow.py
python rebound_check.py --download
python strength_past.py
python strength_seconds.py
python split_entry.py
python strength_report.py
```

## Denní obchodování

Od 19. 12. 2026 v 07.28 UTC běží samostatný virtuální účet **Denní obchod**. Přebírá pravidla účtu Síla růstu BTC. Pokud do 19.30 UTC včetně nepřijde jeho signál, vybere z ETH, SOL, XRP a DOGE měnu s nejnižším výnosem za poslední čtyři hodiny. V 19.45 UTC může simulovat nákup za nejvýše 2,5 % účtu. Chybějící údaje, opožděný snímek, široké rozpětí nebo malá hloubka mohou obchod znemožnit. Večerní signál vytlačí případný pozdější původní signál.

U večerních nákupů začíná postupný prodej při růstu nejlepší nabídky kupce o 0,6 % nad průměrnou nákupní cenu před náklady. Cena se během pěti dílčích prodejů může změnit. Při poklesu o 8 % má přednost stop-loss. Běžný časový výstup probíhá od 23.15 do 23.45 UTC, při výpadku nebo malé hloubce může trvat déle. [Živý přehled](reports/reversal/paper.html) započte den podle data vstupu UTC až po prodeji všech pozic z daného dne. Původní a večerní signály vede zvlášť.

V [historickém srovnání](reports/strength/index.html) od ledna 2022 do listopadu 2026 včetně proběhl nákup v 1 785 z 1 795 dnů. Ziskových bylo 995 a ztrátových 790. Celý účet dosáhl po nákladech +12,78 % ročně při maximálním propadu 7,85 %. Samotné večerní dny složeně ztratily 9,49 % za celé období. Varianta bez dodatečných vstupů vydělala 18,03 % ročně. Při horším plnění vyšel denní účet na +6,84 % ročně, od ledna 2025 do listopadu 2026 na −1,46 % ročně. Výsledek závisí na zvoleném období. V roce 2024 činil při běžném plnění +48,89 %, za prvních jedenáct měsíců 2026 činil −0,59 %.

Pravidlo jsme vybrali po srovnání více možností na stejných datech. Simulace používá minutové objemy a ceny, historické nabídky z knihy nemáme. Alternativní model odhaduje pohyb z předchozích 365 dní a každý měsíc se přepočítá z již ukončených dnů. Rozhoduje šestkrát za den, poslední předpověď může vést k nákupu i při slabém očekávaném výnosu.

Po přípravě místních archivů a vstupů účtu Síla růstu BTC lze test zopakovat příkazy `python daily_fit.py`, `python daily_experiment.py`, `python daily_target.py` a `python strength_report.py`. K dispozici jsou [varianty](reports/daily/targets.csv), [denní výnosy](reports/daily/target_daily.csv), [roky](reports/daily/target_years.csv) a [rozklad nákladů dodatečných obchodů](reports/daily/extra_costs.csv). Rozklad zachovává časy i množství jednotlivých plnění. Částky v USDT vycházejí z velikosti celého účtu v okamžiku nákupu.

### Přednost původního signálu

Čtrnáctý účet **Denní obchod s předností** běží od 19. 12. 2026 v 07.39 UTC. Pokud se po večerním signálu objeví původní příležitost účtu Síla růstu BTC, bot zruší plánovaný večerní nákup nebo začne prodávat už otevřenou pozici po částech. Dokud pozici neuzavře, další nákup neprovede. Peníze z prodeje může využít až při novějším snímku. Po uzavření všech obchodů a skončení dne UTC se den se dvěma vstupy započte jednou. V deníku jsou zisky i ztráty obou typů oddělené.

V [historickém testu](reports/daily/switch.csv) pro leden 2022 až listopad 2026 se tak zachovalo všech 165 původních signálů. Šestkrát bylo třeba začít s dřívějším prodejem. Účet skončil v zisku v 999 z 1 785 aktivních dnů. Výnos činil 15,87 % ročně při maximálním propadu 8,41 %. Při horším plnění vyšlo 9,60 % ročně a jen 653 ziskových dnů z 1 771. Samostatný výsledek večerních vstupů je stále záporný, za celé období −9,43 % při běžném plnění. 

Konečný zůstatek při běžném plnění překonal první denní variantu o 14,22 %. Bez 10. října 2025 klesá náskok na 2,85 %. Po vynechání tří dnů s největší relativní výhodou vychází rozdíl −0,33 %. Přepočet skládá zbývající denní výnosy z [obou deníků](reports/daily/switch_trades.csv) a nemění velikosti původních obchodů. Variantu jsme vybrali po porovnání na stejných datech. Nové výsledky z virtuálních obchodů sledujeme zvlášť.

Další pokusy lze zopakovat na stejných archivech.

* `python daily_wait.py` porovnává až dvě hodiny čekání na pokles ceny s nákupem po původním signálu. Nákup následuje až po uzavřené minutě a zpoždění plnění. [Každá z osmi variant](reports/daily/wait.csv) na dodatečných vstupech celkově ztratila.
* `python micro_integrity.py` a `python daily_shock.py` měří první výrazný pětiminutový pokles dne při nejméně dvojnásobném minutovém obratu proti předchozí hodině. Kontrolují i rozdíl vůči mediánu čtyř měn a směr agresivních obchodů. Vyřazují 18 dní včetně dní po nesrovnalostech v datech. Ve vzorku od ledna 2025 nebyla při běžném plnění zisková žádná z [30 kombinací](reports/daily/shock/summary.csv).
* `python daily_priority.py` zkouší [pozdější výběr ve 22.30 UTC](reports/daily/priority.csv). Při běžném plnění přinesl 15,61 % ročně, ale jen 479 ziskových dnů z 1 781.
* `python daily_switch.py` a `python strength_report.py` přepočítají přechod mezi obchody a [srovnání včetně citlivosti na jednotlivé dny](reports/strength/index.html).

### Doplnění nákupu u denní varianty

Od 19. 12. 2026 v 08.24 UTC běží patnáctý virtuální účet na stejných snímcích a se stejnou velikostí nákupů jako účet 14. U hlavního signálu po částečném nákupu v první minutě může jednou dokoupit zbytek v druhé minutě podle pravidel účtu 12. Večerní vstup zůstává beze změny. Dokoupení nezvyšuje původní rozpočet, nesnižuje stop-loss a představuje část původní pozice. Denní výsledek vznikne po doprodání všech částí a skončení dne UTC.

[Minutová simulace](reports/daily/retry/summary.csv) od ledna 2022 do listopadu 2026 porovnává u hlavních signálů tři způsoby vstupu. Výsledky platí pro celý účet včetně večerních obchodů po nákladech.

| Načasování | Ročně | Propad | Ročně od 2025 | Ročně při horším plnění |
|---|---:|---:|---:|---:|
| Původní čekání jednu minutu | 15,87 % | 8,41 % | 9,74 % | 9,60 % |
| Nákup v první minutě | 16,49 % | 8,77 % | 8,93 % | 9,10 % |
| Nákup v první minutě s doplněním ve druhé | 17,22 % | 8,77 % | 9,12 % | 11,32 % |

Pouze poslední dva řádky se liší samotným dokoupením. Při běžném plnění přineslo 43 doplnění zlepšení o 0,73 procentního bodu ročně. Po vynechání tří nejpříznivějších dní na obou stranách zbývá 0,24 bodu. V samotném období od roku 2025 se po takovém vynechání náskok ztrácí. Při vyšších vahách růstových pozic vyšel roční výnos s dokoupením na 19,20 %, ale od roku 2025 na 8,95 %. Vyšší váhy se v živé simulaci nepoužívají.

Historická minutová cena je objemově vážený průměr obchodů za celou minutu. Výsledek závisí na předpokládaném podílu na objemu. Živé účty mohou dostat první použitelný snímek až ve druhé minutě a příležitost k dokoupení vůbec nedostanou. [Citlivost](reports/daily/retry/sensitivity.csv) porovnává jednu a dvě minuty při stejném začátku nákupu. Počítá 10 000 výběrů bloků tří po sobě jdoucích měsíců se stejnými měsíci pro obě varianty. Jde o popis již zkoumané historie. Příkazy `python daily_retry.py`, `python retry_audit.py` a `python strength_report.py` obnoví simulaci, kontrolu deníků i přehled.

Příkaz `python retry_depth.py` změří [prostor pro druhý nákup](reports/daily/retry/depth.csv) od první celé dostupné čtvrthodiny. Používá uložené nejlepší ceny, součty hloubky, limity předchozího obratu a skutečné časové odstupy. Zahrnuje každou měnu bez ohledu na signál a uvažuje horní hranici 35 % z počátečních 10 000 USDT. Když první nákup vyčerpá celý limit podle objemu, ve druhé minutě už nelze nic doplnit. Záznam `possible` pouze říká, že by kniha při tomto rozpočtu mohla umožnit druhý nákup. Počet skutečných příležitostí závisí na signálech, velikosti účtu a cenách na jednotlivých úrovních. Časy chybějících prvních snímků vykazuje zvlášť. Přehled vygenerovaný příkazem `python strength_report.py` ukazuje datum poslední vyhodnocené čtvrthodiny.

### Menší večerní nákup

Od 19. 12. 2026 v 08.59 UTC běží účet 16 **Denní obchod s menším večerním nákupem**. Používá stejné signály, přednost a uzavírání pozic jako účet 14. Večerní nákup má limit 1,25 % místo 2,5 % dostupných peněz. Při souběhu se sedmidenním omezením po stop-lossu se velikost večerního nákupu sníží jen jednou. Hlavní nákupy mají stejné limity jako na účtu 14. Oba účty mohou dostat méně, než dovoluje jejich limit, podle aktuální knihy a obratu. [Denní výsledky](reports/reversal/small-evening-results.csv) se ukládají po doprodání všech pozic a skončení dne UTC.

V [historické simulaci](reports/daily/btc-lead/fall/turn/size.csv) od ledna 2022 do listopadu 2026 vyšlo při běžném plnění u obou účtů 999 ziskových dní z 1 785 aktivních. U menší varianty vyšel roční výnos 16,85 % a maximální propad 8,31 %. Původní varianta měla výnos 15,87 % a propad 8,41 %. Samostatný složený výsledek večerních nákupů za celé období zůstal záporný a změnil se z −9,43 % na −5,25 %. Vyšší historický výnos plyne z omezení ztrátové části strategie. V prosincové kontrole skončily obě varianty v mínusu. Živé plnění závisí na nabídkách v okamžiku přijetí snímku.

Porovnali jsme také [velikost podle včerejšího propadu](reports/daily/btc-lead/fall/turn/risk.csv). Při výpočtu bereme maximum z dokončené čtvrthodiny a minimum z některé přísně pozdější čtvrthodiny stejného dne UTC. Při alespoň 8% poklesu se testuje změna velikosti u stejné měny následující den. Chybí-li část historie, velikost se nemění. Zvýšení o polovinu má limity 35 % na pozici a 60 % na celý účet a respektuje kontrolu objemu. U této změny se vždy zachovává omezení po stop-lossu. Při větších hlavních nákupech bez podmínky včerejšího poklesu vyšlo 17,33 % ročně a propad 10,12 %. V únoru až prosinci 2021 výnos klesl proti původní variantě z 11,75 % na 9,86 %. Do běžící simulace jsme vyšší riziko nezařadili.

### Týdenní virtuální účet 18

[Živý přehled účtu 18](reports/reversal/paper.html#weeklyPanel) je součástí společného simulátoru `python basket.py run`. Využívá stejné veřejné snímky knihy jako účty 11 a 16. Hlavní signály smí využít každý den. Pokud zatím nenakoupil nebo uplynulo alespoň sedm kalendářních dní UTC od posledního nákupu, smí použít večerní pravidlo účtu 16. Rozhodnutí přichází v 19.30 UTC a nákup nejdříve v 19.45 UTC do 1,25 % účtu. Vynechaný nákup čekání neprodlužuje. Čas posledního kladného plnění se načítá z deníku i po restartu. Algoritmus nezaručuje dostupnost trhu ani nákup v každém sedmidenním úseku.

[Historické srovnání](reports/strength/index.html#weekly) pro leden 2022 až listopad 2026 zahrnuje 256 úplných týdnů od pondělí do neděle UTC. Týdenní účet nakoupil v každém z nich, 140 týdnů bylo ziskových a 116 ztrátových. Při běžném plnění vyšel roční výnos na 17,89 % a největší propad na 8,18 %. Při horším plnění vyšlo 12,84 % ročně, 107 týdnů v zisku a 149 ve ztrátě. Za běžného plnění byly 2 z 1 789 překrývajících se sedmidenních úseků bez nákupu, při horším 3. Zisk účtu pocházel především z hlavních signálů. Samotné doplňkové nákupy znamenaly složený výsledek −0,65 % za celé období při běžném plnění. Volba sedmidenního pravidla sleduje délku přestávek a současně omezuje tyto ztrátové vstupy. Ostatní týdenní varianty jsou výzkumné.

V [kalendáři virtuálních účtů](reports/reversal/weekly-calendar.csv) vidíme týdny zasahující do posledních 30 dnů. Neúplný týden, výpadek dat, nedokončený obchod nebo chybějící pozorování brání započtení týdenního výsledku. Uzavřený týden bez obchodu má samostatnou kategorii. Zisk vychází z prodejů po nákladech.

### Týdenní virtuální účet 19 a kontrola rozestupů

[Účet 19](reports/reversal/paper.html#weeklyEarlyPanel) může použít večerní nákup už šestý den UTC od posledního nákupu. Ostatní pravidla sdílí s účtem 18. Pokud nevyjde pokus šestého dne, může to zkusit i sedmý den. Oba účty mají oddělené virtuální peníze a deníky. Do čekání započítáváme jen nákupy s kladným množstvím. Nákup na hlavní signál může přijít kdykoliv a obnoví čekací lhůtu. Výsledky obou účtů zahrnuje týdenní kalendář.

[Kontrola po hodinách](reports/strength/index.html#weeklyWindows) měří mezery mezi časy nákupů s kladným plněním. Více měn nakoupených ve stejnou minutu tvoří jeden okamžik. Začátek a konec testu bez navazujícího nákupu se do této metriky nezapočítávají. V letech 2022 až 2026 do konce listopadu nastalo na účtu 18 při běžném plnění 46 mezer delších než 168 hodin, přesto nakoupil v každém celém kalendářním týdnu. U účtu 19 v tomto období žádná mezera 168 hodin nepřekročila. V kratší kontrole od února do prosince 2021 nastalo i u účtu 19 pět delších mezer, přičemž 68 dat nebylo kvůli kvalitě podkladů použitelných pro doplňkové vstupy. Podmínky trhu, kvalita dat i běh počítače ovlivňují dostupnost příležitostí.

Při běžném plnění dosáhl účet 19 od ledna 2022 do listopadu 2026 složeného ročního výnosu 17,92 % a propadu 8,26 %. Simulace zaznamenala 141 ziskových týdnů z 256. Při horším plnění vyšlo 12,86 % ročně, 106 ziskových týdnů a propad 7,22 %. Samostatné doplňkové obchody zůstaly za celé období ztrátové. Prvních 18 dnů prosince 2026 přineslo při novém startu a běžném plnění −0,04 %.

Ve 48 překrývajících se ročních testech vždy od prvního dne měsíce byla nově nastavena hotovost 10 000 USDT, historie stop-lossů i datum posledního nákupu. Účet 19 skončil při běžném plnění 48krát v zisku a 12krát dosáhl výnosu alespoň 30 % s propadem do 20 %. Při kombinaci horšího plnění a stresu podle krátkého vzorku knihy vyšel nejnižší výnos na 0,69 % a cíl splnily tři testy. Jde o vývojové výsledky na opakovaně použité historii. Po přípravě denních oken, snímků knihy a kontrolních dat lze test zopakovat místně.

```powershell
python weekly_replay.py
python weekly_windows.py
python weekly_extensions.py
python strength_report.py
```

### Nakolik odpovídají historické nákupy provozu účtu 19

[Přehrání podle sekundových cen](reports/strength/index.html#weeklyExecution) odděluje citlivost na stop-loss od vlivu zpoždění a odhadované hloubky knihy. Výchozí minutový test ověřujeme proti jednotlivým záznamům účtu 19. V simulaci příznivějšího i horšího plnění jsme porovnali minimum minuty s její závěrečnou cenou během první čtvrthodiny. V živém virtuálním účtu nelze k ochraně ihned po nákupu použít minimum celé vstupní čtvrthodiny, které mohlo nastat ještě před nákupem. Při běžném plnění změnil výpočet hranice stop-lossu včetně nákupního skluzu čas prodeje dvou pozic. Při stejném jednominutovém zpoždění zůstal počet ziskových týdnů na 141.

Z 598 společných snímků z 18. a 19. prosince 2026 jsme pro každou čtvrthodinu vybrali první dostupný snímek do dvou minut. Ze 39 takových pozorování vychází po zaokrouhlení nahoru medián 13 sekund, 90. percentil 17 sekund a maximum 55 sekund. Přidali jsme pomalejší scénář 90 sekund. Jde o čas dokončení pozorování celého koše. Pro jednotlivé nákupy se může lišit.

S minutovou historií souhlasilo 330 tříminutových sekundových úseků pro hlavní nákupy a 262 pro večerní termíny včetně alternativ při vynechaném plnění. Cena je aproximována poslední uzavřenou sekundou před vstupem, a to i v sekundách bez obchodu. Nákup počítá přímo funkce `fill_buy` s odhadem nabídky a poptávky. Velikost nákupu omezuje obrat a hloubka, bez dalšího omezení objemem dosud nedokončené minuty. Po nákupu se simulace vrací k minutovým cenám. Odhad knihy používá pevné hodnoty rozpětí a hloubky pro každý pár z krátkého vzorku. Tímto postupem nelze rekonstruovat skutečné historické nabídky.

Za leden 2022 až listopad 2026 vyšel při zpoždění 13 sekund, běžných nákladech a mediánové knize roční výnos 16,42 %, maximální propad 6,30 % a 142 ziskových týdnů z 256. Kniha omezila 41 z 577 nákupů, z toho 40 u ADA a jeden u LINK. V předchozí sekundě nebyl u 148 nákupů zaznamenán obchod. S menší hloubkou a širším rozpětím při stejném zpoždění a nákladech vyšlo 15,12 % ročně. Při spuštění od roku 2025 byly roční výsledky 10,90 % a 9,55 %.

Po přípravě denních a týdenních testů lze doplnit chybějící veřejné sekundové údaje volbou `--download`. Opakované ověření již uložených dat funguje i bez ní.

```powershell
python weekly_execution.py
python weekly_ticks.py --download
python weekly_quote_replay.py
python weekly_retry.py
python weekly_book_pairs.py
python strength_report.py
```

### Dokoupení ve druhé minutě

[Pokus s účtem 19](reports/strength/index.html#weeklyRetry) dovolí jen u částečně provedeného hlavního nákupu jeden další pokus v mezích původního rozpočtu. Používá stejné pravidlo `retry_partial` jako virtuální účty s touto funkcí. Po poklesu pod stop-loss se nákup nedoplňuje a levnější doplnění nesnižuje ochrannou hranici. Simulace používá sekundovou cenu před oběma pokusy, minutové výstupy a běžné náklady. Pravidla běžícího účtu 19 zůstávají beze změny.

Při pevném mediánu hloubky a rozpětí, nákupu ve 13. sekundě a doplnění v 73. sekundě vzrostl za leden 2022 až listopad 2026 roční výnos z 16,42 % na 18,07 % a maximální propad z 6,30 % na 6,88 %. Počet ziskových týdnů zůstal 142 z 256. Ze 42 doplnění připadlo 40 na ADA. Změny hodnoty účtu ovlivňují další velikosti pozic. Při novém startu v lednu 2025 se roční výnos změnil z 10,90 % na 11,23 % a ziskových bylo v obou případech 42 z 99 týdnů.

Ve druhém testu se střídá 37 pozorovaných dvojic snímků knihy z 18. a 19. prosince 2026. Každý scénář posune pořadí přiřazení o jednu dvojici. Všechny měny v jednom nákupním termínu dostanou stejnou dvojici časů zaokrouhlených dolů na celé sekundy a každá vlastní rozpětí a hloubku. Obrat vychází z historie v době nákupu. Prodej používá odhad rozpětí z prvního snímku. Medián rozdílu ročních výnosů dosáhl +1,47 procentního bodu. V pěti scénářích přibyly ziskové týdny, v šesti ubyly a ve 26 se počet nezměnil. Od ledna 2025 vyšel medián +0,60 bodu a počet ziskových týdnů se nezměnil ani jednou. Scénáře sdílejí historii cen i krátkou ukázku knihy. Výsledek proto vyžaduje ověření na dalších datech.

### Půlnoční výběr na virtuálním účtu 20

[Účet 20](reports/reversal/paper.html#weeklyMidnightPanel) odděleně sleduje stejnou šestidenní lhůtu jako účet 19. V 00:00 UTC může vybrat nejslabší čtyřhodinový výnos mezi ETH, SOL, XRP a DOGE, pokud nemá hlavní signál. Nákup plánuje na 00:15 UTC s limitem 1,25 % účtu. Po úspěšném nákupu se lhůta počítá znovu. Cíl je +0,6 % před náklady, stop-loss 8 %. Při pozdějším hlavním signálu uvolňuje prostředky. Jinak začne zbývající pozici prodávat ve 23:15 UTC s plánem dokončit prodej do 23:45 UTC. Výpadek nebo chybějící likvidita mohou prodej zdržet. Účet používá pouze veřejná data a virtuální obchody.

[Přínos půlnočních nákupů účtu 20](UCET_20_TYDNY.md) porovnává čtyři rozvrhy se stejnými hlavními signály a testuje odklad při pokračujícím poklesu. Při běžném plnění přidaly doplňky 143 ziskových týdnů a snížily konečný zůstatek o 64,24 USDT.

[Porovnání časů](reports/strength/index.html#weeklySession) začíná rozkladem původní simulace účtu 19 s odkladem 13 sekund a mediánovou knihou. Při novém startu od ledna 2025 do konce listopadu 2026 bylo ziskových jen 28 ze 75 týdnů obsahujících pouze večerní obchody. Tyto týdny dohromady ztratily 41,79 USDT.

Další tabulka používá minutová plnění. Porovnává stejné hlavní signály a šest časů doplňkových nákupů s limitem čtyř hodin nebo do večera. Při porovnání vyřazujeme doplňky ve dnech s nedostatky v datech i následující den kvůli potřebné historii. V každé běžné simulaci tak vznikla jedna mezera mezi nákupy přes 168 hodin. Započítáváme jen celé týdny od pondělí do neděle UTC.

Za leden 2022 až listopad 2026 přinesl vstup v 00:15 UTC s delším držením 192 ziskových týdnů z 256 proti 140 při vstupu v 19:45 UTC. Při novém startu v lednu 2025 vyšlo 72 proti 45 z 99. U půlnoční varianty měl celý účet v delším testu roční výnos 17,97 % a maximální propad 8,27 %. Samotné doplňky ztratily 0,31 % účtu za celé období. Z 253 nákupů skončilo 208 v plusu, ale průměrná ztráta činila 2,36 % vložené částky a průměrný zisk 0,38 %. Při horším plnění a stresovém odhadu knihy vyšlo 139 ziskových týdnů, výnos celého účtu 10,30 % ročně a příspěvek doplňků −1,28 % kumulativně. Výběr času proběhl na známé historii. Nový účet slouží k dalšímu měření.

Po přípravě sekundového testu a souboru `reports/minute/differences.csv` spustíme `python weekly_session.py`, `python weekly_session_audit.py` a `python strength_report.py`. Živý deník se ukládá do `reports/reversal/weekly-midnight-trades.csv` a uzavřené dny do `reports/reversal/weekly-midnight-results.csv`.

### Ochrana před ztrátou a cílová cena půlnočního nákupu

[Test prodejů účtu 20](reports/strength/index.html#midnightRisk) porovnává přísnější stop-loss a časové pravidlo. Po 6, 12 nebo 18 hodinách od nákupu sledujeme každý dokončený minutový závěr. První závěr pod vstupní cenou spustí postupný prodej, pokud ještě nedošlo k jinému výstupu. Vyhodnocujeme jak původní nákupy se stejnou cenou, množstvím a rozpočtem, tak celé účty s přepočítávanými zůstatky a ochranou po stop-lossu.

Při běžném minutovém plnění od ledna 2022 do listopadu 2026 snížila změna stop-lossu z 8 % na 2 % průměrnou ztrátu nejhorších 5 % půlnočních obchodů z 5,05 % na 2,98 % vložené částky. Ze 53 předčasných prodejů ztratilo 22 původně ziskových obchodů svůj zisk. Lepší výstupy přidaly 72,72 USDT a horší ubraly 143,81 USDT. Ziskových týdnů na celém účtu ubylo ze 192 na 176. Změny pravidel se do běžícího účtu nepromítají.

Samostatně zkoušíme vyšší prodejní cíle a proměnný cíl podle předchozího dne. Proměnná varianta používá polovinu odmocniny součtu čtverců 96 čtvrthodinových logaritmických výnosů a výsledek omezuje na 0,6 až 2,4 %. Při běžných nákladech byl původní cíl 0,6 % mezi zkoušenými nejméně ztrátový na celé historii od roku 2022. Cíl 1,2 % vydělal na doplňkových pozicích při novém startu v lednu 2025 celkem 11,81 USDT, ale při horším plnění skončil ve ztrátě. Všechny výpočty využívají známou historii.

Kratší srovnání začínají s novým zůstatkem 10 000 USDT. Od února do prosince 2021 vynecháváme doplňkové signály v 68 dnech kvůli nedostatkům v datech. V samostatném testu od 1. do 18. prosince 2026 proběhly pouze tři nákupy. U kratších období zátěžová varianta zahrnuje omezení účasti na minutovém objemu a vyšší skluz. Simulace od roku 2022 při horším plnění navíc zahrnují odhad hloubky a rozpětí knihy.

Po přípravě testů načasování a archivů pro rok 2021 a prosinec 2026 lze výsledky obnovit těmito příkazy. Přepínač `--download` u druhého příkazu doplní chybějící veřejné minutové svíčky pro prosinec.

```powershell
python midnight_risk.py
python midnight_extensions.py
python midnight_profit.py
python strength_report.py
```

### Výběr měny a částky u půlnočního nákupu

[Porovnání deseti variant](reports/strength/index.html#midnightChoices) zachovává hlavní signály, šestidenní lhůtu účtu 20, pravidla prodeje a celkový limit doplňkového nákupu 1,25 % zůstatku. Pořadí ETH, SOL, XRP a DOGE vychází z dat uzavřených do 00:00 UTC. Obrat v následující čtvrthodině už jen omezuje velikost plnění. Při rozdělení mezi více měn se nevyužitá část nepřerozděluje a vyhodnocení počítá společný výsledek dne.

Zkoušíme nejsilnější i nejslabší čtyřhodinový výnos, nejmenší denní kolísání, poměr pohybu ke kolísání, nejvyšší čtyřhodinový podíl objemu nákupů uskutečněných proti nabídkám prodejců a pokles po růstu. V posledním případě přiřadíme přednost největšímu čtyřhodinovému poklesu mezi měnami, které v předchozích dvaceti hodinách rostly. Pokud žádná taková měna neklesala, použijeme původní volbu. Kromě rozdělení částky mezi dvě nejslabší nebo všechny čtyři měny testujeme poloviční nákup a zmenšení nákupu při velkém kolísání. Denní kolísání je odmocnina součtu čtverců 96 čtvrthodinových logaritmických výnosů. Podíl nákupu je 2 % děleno tímto kolísáním, omezený na 20 až 100 % původní částky.

V běžném testu od ledna 2022 do listopadu 2026 ztratily samotné půlnoční nákupy u všech deseti variant. U účtu 20 vyšlo −53,76 USDT a při poloviční velikosti −31,02 USDT. Na 100 skutečně zaplacených USDT včetně nákladů se výsledek změnil z −0,112 na −0,125 USDT. Nejmenší ztráta na 100 USDT vyšla u poklesu po růstu, a to 0,093 USDT. Při horším plnění tato ztráta vzrostla na 0,441 USDT.

Při samostatném porovnání s rozpočtem do 125 USDT na volbu se obě pravidla lišila v 18 termínech účtu 20 při běžném plnění. Pokles po růstu vyšel dohromady o 6,62 USDT lépe. Po vynechání tří nejlepších rozdílů zůstalo 0,79 USDT. Ve 117 dalších dnech, kdy byl při odlišném výběru možný půlnoční signál, vyšel o 8,28 USDT hůře. Jde o nezávisle účtované pokusy bez převodu kapitálu a s nulovým výsledkem při neprovedení. Stejné cenové řady a překrývající se období omezují vypovídací hodnotu. Živý účet 20 ponechává původní pravidla.

Po přípravě předchozích výpočtů spustíme následující příkazy. Přepínač `--download` u prvního doplní chybějící veřejné minutové údaje pro prosincové termíny. Kontrola zopakuje výpočty z deníků a přepočte výsledky na 100 USDT v 10 000 výběrech tříměsíčních bloků. Vzorek z prosince 2026 je kvůli krátkému trvání jen v souhrnném CSV a deníku.

```powershell
python midnight_choice.py
python midnight_choice_audit.py
python midnight_pullback.py
python strength_report.py
```

### Náklady půlnočních obchodů a odklad nákupu

[Rozpis nákladů účtu 20](reports/strength/index.html#midnightExecution) porovnává devět způsobů plnění. Při odečtení nákladů zachováváme původní množství, okamžiky nákupu a prodeje, případné rozpětí knihy a nepříznivé cenové skoky při stop-lossu. Od ledna 2022 do listopadu 2026 přinesly půlnoční nákupy při běžném plnění hrubý zisk 90,21 USDT. Po započtení 95,99 USDT poplatků a 47,99 USDT skluzu vznikla čistá ztráta 53,76 USDT. Hodnoty se zaokrouhlují samostatně.

Původní simulace používá minutovou cenu váženou objemem od 00:16 UTC. V testu s čekajícím nákupem určujeme limit 0,05 nebo 0,15 % pod závěrem této první sledované minuty od 00:15 do 00:16. Následuje minuta na zadání, devět minut možnosti plnění od 00:17, minuta na zrušení a případný nákup za tržní cenu v 00:27. Pokud cena při zahájení čekání již leží na limitu nebo pod ním, počítáme jen odložený nákup. Po prvním částečném nákupu se zbytek nedoplňuje.

U limitního prodeje simulujeme nabídku 0,6 % nad nákupní cenou od druhé minuty po minutě nákupu. Odhad zohledňuje objem na protistraně, možnost postupných prodejů a přednost stop-lossu, pokud by stejná svíčka zasáhla obě hranice. Zbývající množství se řídí pravidly původního časového výstupu a přednosti hlavních signálů. U obou limitů vyžadujeme pohyb o více než 0,01 % za limit. Přísná varianta vyžaduje průchod i minutový závěr o více než 0,05 % za limitem. Poplatek v modelu činí 0,1 % na každé straně. Při limitním plnění počítáme přesnou limitní cenu bez dalšího skluzu. Historické pořadí příkazů v knize není dostupné.

Při běžném plnění vyšel ze zkoušených variant na celém období nejlépe samotný odklad na 00:27 UTC. Ztráta půlnočních obchodů klesla na 13,30 USDT a celý účet vykázal 195 ziskových týdnů z 256. Při novém startu od ledna 2025 byly doplňkové obchody v zisku 4,42 USDT, při horším plnění ve ztrátě 33,03 USDT.

Zvlášť porovnáváme jednotlivé minuty mezi 00:16 a 00:29 UTC při rozpočtu do 125 USDT bez převodu kapitálu mezi pokusy. V původních 253 termínech se odklad na 00:27 vyplatil o 19,48 USDT oproti 00:16. V 00:28 byl výsledek o 8,04 USDT horší než v 00:16. Ve zbývajících 1 411 dnech s možným signálem se 00:27 zlepšilo o 46,13 USDT, ale při stejné kontrole na únoru až prosinci 2021 výsledek klesl o 19,60 USDT. Živý účet 20 zůstává u původního nastavení.

Po testech výběru měny lze výpočet zopakovat příkazy `python midnight_costs.py`, `python midnight_clock.py` a `python strength_report.py`.

### Dřívější půlnoční nákup při známkách odrazu

`python midnight_confirmation.py` přehrává [osm pravidel nákupu](reports/daily/weekly/session/confirmation/summary.csv) se stejnou předností hlavních signálů, limitem 1,25 % pro doplňkovou pozici a původním výstupem. Základní pravidlo připouští další půlnoční nákup po šesti dnech UTC od posledního nákupu. Kontrolní varianty ho povolují denně nebo po třech dnech. Zbývajících pět pravidel dovoluje nákup ve třetím až pátém dni jen za určitých podmínek.

V 00.00 UTC vybereme nejslabší ze čtveřice ETH, SOL, XRP a DOGE za předchozí čtyři hodiny. Pro časnější vstup musí její cena za čtyři hodiny klesnout a během následující čtvrthodiny stoupnout (`bounce`). Ostatní varianty navíc požadují přes polovinu obratu v agresivních nákupech (`demand`), méně než polovinu (`absorption`), růst alespoň pěti z osmi měn (`breadth`) nebo zotavení o více než 0,3 % (`recovery`). Údaje z nákupní svíčky do rozhodnutí nevstupují. Historická měření využívají provedené obchody ze svíček. Snímky knihy jsou dostupné až pro novější průběžnou simulaci.

Od ledna 2022 do listopadu 2026 při běžném plnění vydělalo 1 315 z 1 662 denních doplňkových obchodů. Součet výdělků 982,27 USDT nestačil na ztráty 1 907,27 USDT. V [ročním rozkladu](reports/daily/weekly/session/confirmation/by_year.csv) měla tato složka ztrátu v každém z pěti let. U 413 případů s převahou agresivních nákupů po odrazu činila ztráta 346,53 USDT. V [deníku](reports/daily/weekly/session/confirmation/daily.csv) mají tato měření příznak `demand=1`. Zahrnují všechna uskutečněná měření denní varianty, výsledek při změně kalendáře se může lišit.

Celý denní účet včetně hlavních obchodů měl složený roční výnos 16,18 % a 130 ziskových týdnů z 256. Při šestidenním pravidle to bylo 17,97 % a 192 týdnů. Všech pět podmíněných přístupů zhoršilo výnos i počet ziskových týdnů proti tomuto základu. Pravidla živé simulace proto zůstávají beze změny.

`python midnight_starts.py` po tomto testu znovu spustí účet 20 ve [283 ročních obdobích](reports/daily/weekly/session/confirmation/starts.csv). Každé začíná s 10 000 USDT bez pozic a bez předchozího nákupu. Začínáme 1. až 6. den každého měsíce od ledna 2022 do listopadu 2025 a 1. prosince 2025. Výsledky měří citlivost na počáteční datum v již zkoumané historii. Období se značně překrývají.

V [přehledu startů](reports/strength/index.html#confirmation) byl medián ročního výnosu celého účtu 21,33 % při běžném plnění a 12,44 % při horším. Po vynechání tří nejlepších dní z každého výpočtu zůstalo ziskových 193 a 150 období. Všechna období měla nákup v každém celém kalendářním týdnu UTC. V obou scénářích mělo 68 období alespoň jednu mezeru mezi nákupy nad 168 hodin. Půlnoční složka samostatně dosáhla kladného složeného výnosu v 77 obdobích při běžném plnění a v žádném při horším. Při dalším hodnocení má smysl sledovat oba zdroje zisku odděleně.

### Silný růst BTC na jednom časovém horizontu

[Přehled růstových variant](reports/strength/index.html#weeklyTrend) vychází z účtu 20. Ráno po uzavření dne UTC musí změna BTC za sedm dní přesáhnout 5 % nebo za 30 dní 10 %. Na stejném horizontu zároveň vyžadujeme skóre růstu vyšší než jedna, stejně jako v hlavní strategii. Splnění obou horizontů patří hlavním nákupům. Čtyři varianty pro doplnění rozlišují, který horizont podmínky splnil a zda byl druhý v plusu.

V 00.00 UTC podle uzavřených svíček vybereme BTC nebo nejsilnější měnu s kladným sedmidenním výnosem z BTC, ETH, SOL, XRP a DOGE. První čtvrthodina může omezit objem nákupu. Počítáme s minutovým zpožděním po 00.15, limitem 1,25 % kapitálu, stop-lossem 8 % a postupným prodejem. Pozdější hlavní signál vyžaduje předčasný výstup. Při ztrátě může stop-loss omezit pozdější hlavní nákup stejné měny.

`python weekly_trend.py` porovnává nákupy mezi řádnými termíny bez posunu dalšího termínu (`between`), nahrazení půlnočního nákupu ve stejném termínu (`replace`) a růstový nákup při každém splnění podmínek s novým počátkem šestidenní lhůty (`both`). [Rozklad změny zůstatku](reports/daily/weekly/session/trend/audit.csv) zachycuje vedle nových obchodů i změny v dalších nákupech. Příkaz `python weekly_trend.py --exits` porovnává devět prodejních pravidel mezi běžnými termíny při silném týdnu a kladném měsíci. `python weekly_trend_audit.py` ověří oba deníky a `python strength_report.py` obnoví přehled.

V období od ledna 2022 do listopadu 2026 přinesly dodatečné nákupy při výběru nejsilnější měny s cílem 2,4 % při běžném plnění 76,80 USDT a po odstranění tří nejlepších obchodů 51,83 USDT. Změna celkového zůstatku činila +97,54 USDT. Počet ziskových týdnů klesl ze 192 na 180 z 256. Za horšího plnění zbylo po vynechání tří nejlepších nových obchodů −3,35 USDT. V samostatném testu od února do prosince 2021 byla změna celkového zůstatku −26,81 USDT při běžném plnění. Nové pravidlo zůstává historickým experimentem.

### Růst mezi nákupy na virtuálním účtu 21

Od 19. prosince 2026 ve 12.09 UTC běží [účet 21](reports/reversal/paper.html#weeklyTrendPanel) souběžně s účtem 20 pouze na veřejných datech. Nový účet začal s 10 000 virtuálními USDT. Obvyklý nákup probíhá podle pravidel účtu 20. Během prvního až pátého dne UTC po takovém nákupu navíc sledujeme silný růst bitcoinu za týden při kladném měsíci. Při shodě obou silných horizontů dostává přednost hlavní strategie.

Dodatečný nákup nejsilnější měny z pětice má limit 1,25 % účtu a vlastní stop-loss 8 %. Po dosažení růstu o 2,4 % před náklady se pozice postupně prodává. Tento nákup neposouvá šestidenní termín. Po aktivaci jeho stop-lossu přeskočíme dalších sedm dní UTC doplňkový růstový nákup stejné měny. Hlavní signály a pravidelné půlnoční nákupy mají nadále vlastní společné omezení. [Přehled uzavřených dnů](reports/reversal/weekly-trend-results.csv) odděluje všechny tři druhy výsledků. Den se započítá až po úplném uzavření pozic a skončení dne UTC.

[Historický test](reports/strength/index.html#trendRisk) od ledna 2022 do listopadu 2026 při běžném plnění přidal 105 nákupů s čistým ziskem 73,99 USDT. Celý účet 21 proti účtu 20 vydělal navíc 92,86 USDT. Ziskové týdny klesly ze 192 na 180 z 256. Při horším plnění přinesly dodatečné nákupy 10,86 USDT a bez tří nejlepších −5,52 USDT. Změnu omezení jsme navrhli po zkoumání ztrát roku 2021, takže tento rok už není nezávislou kontrolou. Nová měření z knihy začala až při spuštění účtu. Odchylky mohou způsobit okamžik získání nabídky, skutečná hloubka, rozpětí cen i výpadky.

`python trend_risk.py` přehraje osm pravidel včetně společné a oddělené evidence stop-lossů. `python trend_risk_audit.py` ověří [výběr měny](reports/daily/weekly/session/trend/risk/signals.csv), termíny nákupů, zůstatky, [následné nákupy](reports/daily/weekly/session/trend/risk/stops.csv) a evidenci pauzy. Přehled se obnoví příkazem `python strength_report.py`.

### Poptávka a hodinová kontrola na účtu 22

[Samostatný virtuální účet 22](reports/reversal/paper.html#weeklyDynamicPanel) začal 19. 12. 2026 ve 13.59 UTC s 10 000 USDT. Používá stejné hlavní signály jako účet 20. Změny se týkají jen doplňkových půlnočních obchodů. Přehled porovnává výnosy z hodnot obou účtů od prvního společného snímku. Každý účet počítá další šestidenní lhůtu ze svých vlastních nákupů. Vynechaný nákup ji neposouvá, takže časem mohou obchodovat v různé dny.

V 00.00 UTC se při splnění podmínek účtu 20 vybere nejslabší čtyřhodinový výnos z ETH, SOL, XRP a DOGE. Pro nákup v 00.15 UTC použijeme poslední pozorování každé z minut 00.12, 00.13 a 00.14 podle času Binance. Odstup sousedních pozorování musí být 30 až 90 sekund. Objem nákupních nabídek v USDT do 0,10 % od středové ceny musí v obou intervalech vzrůst a nejlepší nabídka kupujících nesmí klesnout. Pro samotný nákup použijeme novější knihu, standardní kontrolu likvidity a limit 1,25 % hotovosti. Chybějící údaje nebo nesplněná podmínka znamenají vynechání vstupu. Uskutečněný nákup má cíl +0,6 % před náklady a stop-loss 8 %.

Za 60 až 62 minut od skutečného virtuálního vstupu se u stále otevřené pozice bez rozběhnutého prodeje jednou odhadne čistý výnos z prodeje celého množství do dostupných nabídek kupujících. Odečte se poplatek a rezerva na skluz. Pokud by čistá částka nepokryla náklady na nákup, začne postupný prodej v pěti dílech od dalšího nového snímku. Skutečný výsledek simulace se tak může od odhadu lišit. Při nedostatečné hloubce se ocenění zopakuje jen ve vymezeném okně. Po zmeškání kontroly zůstává standardní výstup. Stop-loss a uvolnění pozice pro hlavní signál mají přednost.

[Podklady rozhodnutí](reports/reversal/weekly-dynamic-checks.csv) rozlišují vstup a hodinovou kontrolu. U vstupu sloupec `samples` obsahuje pro každý snímek čas pozorování v ms, místní čas přijetí v ms, pořadové číslo knihy, nejlepší nákupní cenu a nákupní hloubku. U hodinové kontroly obsahuje viditelné cenové úrovně a množství. [Deník](reports/reversal/weekly-dynamic-trades.csv) zaznamenává i přeskočené vstupy. [Denní výsledky](reports/reversal/weekly-dynamic-results.csv) zahrnují uzavřené dny UTC. Testy `python -m unittest test_book_dynamics` používají oddělenou databázi v paměti.

### Kolik týdnů bylo ziskových a o kolik

`python trend_weeks.py` porovnává přímo ze zúčtovaných nákupů celé kalendářní týdny a [všechna sedmidenní období](reports/daily/weekly/session/trend/risk/weekly-pairs.csv). Od ledna 2022 do listopadu 2026 přidal účet 21 při běžném plnění čtyři ziskové týdny a o šestnáct jiných přišel. Zisk alespoň 0,1 % mělo 49 z 256 týdnů proti 47 u účtu 20. Medián týdenního výsledku přepočtený na kapitál 10 000 USDT byl u obou přibližně 0,43 USDT. Nejdelší série ztrát vzrostla ze čtyř na šest týdnů. Mezi 1 789 pohyblivými obdobími měly oba účty jedno bez nákupu. Překrývající se období nemají stejnou vypovídací hodnotu jako nezávislé pokusy.

`python trend_starts.py` navazuje na výsledky `python midnight_starts.py` a [srovnává 283 shodných ročních startů](reports/strength/index.html#trendStarts). Větší výnos při stejném nebo vyšším počtu ziskových týdnů přinesl účet 21 v 48 případech při běžném plnění a ve 37 při horším. Při kontrole na 1. až 18. prosinci 2026 nevznikl žádný nový růstový signál. Obě pravidla se proto v tomto období chovala stejně. Po každé změně výpočtu obnovte přehled pomocí `python strength_report.py`.

### Ochrana zisku od pondělí

`python weekly_lock.py` prověří [omezení doplňkových nákupů](reports/strength/index.html#weeklyLock) podle výsledku od pondělí 00.00 UTC. V okamžiku rozhodnutí v 00.15 jsou k dispozici jen výsledky předchozích dní. První neúplný týden začíná počátečním zůstatkem. Filtr nemění pravidla hlavních vstupů a nezvyšuje velikost žádné pozice. Rezerva 0,125 % odpovídá ztrátě 10 % při využití 1,25 % kapitálu, skutečná ztráta může být větší.

Vynechání všech doplňkových nákupů při kladném výsledku týdne zvedlo při běžném plnění počet ziskových týdnů proti účtu 21 ze 180 na 197 z 256. Konečný zůstatek ale klesl o 206,09 USDT a počet týdnů se ziskem alespoň 0,1 % klesl ze 49 na 46. Vynechaný nákup neposouvá začátek šestidenní lhůty, proto se změnily i pozdější termíny. Při omezení pouze růstových doplňků přibylo 11 ziskových týdnů a zůstatek klesl o 68,41 USDT. Období od ledna 2022 do listopadu 2026 jsme opakovaně použili pro vývoj. Žádné z těchto pravidel jsme nezapnuli v průběžné simulaci.

`python weekly_lock_audit.py` ověří [rozhodnutí](reports/daily/weekly/session/trend/risk/weekly/decisions.csv) podle skutečně zúčtovaných výsledků simulace a [rozliší změnu termínů a změnu výsledků společných obchodů](reports/daily/weekly/session/trend/risk/weekly/effects.csv). Potom obnovte přehled příkazem `python strength_report.py`.

### Dřívější vstup podle převahy kupujících

[Pokus se čtvrtým a pátým dnem](reports/strength/index.html#weeklyFlow) ponechává výběr měny i ostatní pravidla účtu 20. Pro půlnoční rozhodnutí počítáme čtyřhodinový logaritmický výnos měny a jeho rozdíl proti BTC. Měna musí klesat a její ztráta vůči BTC musí přesáhnout odhad běžného pohybu za čtyři hodiny. Odhad je odmocnina ze součtu čtverců čtvrthodinových změn logaritmu poměru cen za předchozích 20 hodin děleného pěti. Druhá podmínka vyžaduje, aby podíl agresivních nákupů na obratu v USDT vzrostl z méně než poloviny za první tři hodiny nad polovinu v poslední hodině. Současně musí její obrat překročit hodinový průměr předchozích tří hodin. Od šestého dne se používá původní volba bez těchto podmínek.

V období od ledna 2022 do listopadu 2026 při běžném plnění přineslo sedm ziskových dřívějších nákupů s oběma podmínkami celkem 7,19 USDT. Další dva ztratily 27,46 USDT. Po započtení změny dalších nákupů skončil účet o 49,42 USDT níže než účet 20. Počet ziskových týdnů poklesl ze 192 na 187 z 256. Při horším plnění činil rozdíl −43,17 USDT. Tato varianta zůstává historickým testem. [Kontrola](reports/daily/weekly/session/flow/effects.csv) počítá odstupy od uskutečněných nákupů a ověřuje součet výsledků vůči konečnému zůstatku.

```powershell
python weekly_flow.py
python weekly_flow_audit.py
python strength_report.py
```

### Nákupy po výprodeji mezi termíny účtu 20

[Pokus s mírnějšími vstupními podmínkami](reports/strength/index.html#weeklyReversals) sleduje první vyhovující pokles dne u BTC, ETH, SOL, XRP nebo DOGE. Porovnáváme hodinový pohyb s průměrem osmi měn. Původní hranice jsou pokles o 8 % za hodinu, 10 % za čtyři hodiny nebo zaostání o 4 procentní body za hodinu. Stačí jedna z nich. Současné kandidáty řadíme podle nejvyššího poměru poklesu k příslušné hranici. Minimální obrat čtvrthodiny je dvou nebo čtyřnásobkem průměru předchozích 96 čtvrthodin. Signál vyhodnocujeme po uzavření svíčky. Počkáme ještě čtvrthodinu a první možné plnění počítáme v následující minutě. Při potvrzení musí během čekání cena růst a podíl obratu nákupů na straně takera přesáhnout 50 %.

Zkoušíme nejvýše jeden takový nákup denně za maximálně 1,25 % účtu od prvního do pátého dne UTC po nákupu. Varianta s odkladem začíná až třetím dnem. Hlavní signály mají vždy přednost. Stop-loss je 8 %, prodej plánujeme ve více částech po 3,5 hodinách nebo do konce dne. Varianta s cílem 0,6 % připouští dřívější výstup. V prvním porovnání každý uskutečněný nákup posouvá termín půlnočního výběru. Ve druhém porovnání jej posouvají jen původní hlavní a půlnoční nákupy. U obou porovnání případný stop-loss ovlivňuje velikost dalších pozic.

V běžném testu od ledna 2022 do listopadu 2026 skončilo při původní velikosti poklesu, dvojnásobném obratu a cíli 0,6 % v zisku 21 z 25 nových obchodů. Přinesly 13,82 USDT. Kvůli změnám dalších obchodů se však celkový zůstatek proti účtu 20 snížil o 70,91 USDT. Při zachování termínů půlnočních nákupů přineslo 24 nových obchodů 18,92 USDT a celý účet získal navíc 26,63 USDT. Ziskových týdnů ubylo ze 192 na 191. Při horším plnění přinesly nové obchody 5,39 USDT. Při ověření na únoru až prosinci 2021 ztratily za běžného plnění 11,72 USDT. Test změny pravidel se do běžících účtů nepromítá.

Po přípravě dat pro účet 20 proběhne výpočet a kontrola obchodních deníků těmito příkazy.

```powershell
python weekly_reversals.py
python weekly_reversals.py --independent
python weekly_reversal_audit.py
python strength_report.py
```

### Dřívější vstup ve třetím až šestém dni

[Experiment s nákupem po pohybu bitcoinu](reports/strength/index.html#weeklyOpportunity) přidává k týdnu účtu 19 možnost využít první mimořádné zaostání měny po růstu BTC nebo po pohybu v kterémkoli směru. Pravidlo se aktivuje na začátku pokusu a pak od třetího dne UTC od posledního nákupu. Počítáme s jednominutovým odkladem, limitem 1,25 % a výběrem zisku při růstu ceny o 0,6 %. Hlavní signály mají přednost. Porovnáváme stejné rozhodovací okamžiky s nákupem nejslabší měny a samotného BTC.

V období od ledna 2022 do listopadu 2026 přidala varianta po růstu BTC při běžném plnění 32 ziskových týdnů a ztratila 31 jiných. Z nových 142 vstupů vyšlo 95 v zisku, dohromady ale znamenaly ztrátu 19,60 USDT. Roční výnos účtu činil 17,94 % oproti původním 17,92 %. Rozdíl vznikl i změnou termínů večerních nákupů. Při horším plnění klesl výnos z původních 12,86 % na 12,81 %. 

U tříminutového zpoždění nákup SOL dne 9. května 2022 skončil stop-lossem. Ten o dva dny později omezil hlavní nákup SOL. Kontrola odchylky používá pouze minuty uzavřené před plněním a přepočítá původní odhad podle změny cen měny i BTC. Pokud už není odchylka alespoň 0,006, nákup se zruší. Při zrušení nejpozději v 19.30 UTC se ještě může uplatnit běžné večerní pravidlo. Oddělené počítání ochranných limitů slouží k vysvětlení vlivu pozdějších nákupů. Tyto varianty zůstávají výzkumné.

Po ověření dat o reakcích měn a sestavení výsledků týdenních účtů lze experiment přehrát místně.

```powershell
python weekly_opportunity.py
python weekly_opportunity_audit.py
python weekly_confirmation.py
python strength_report.py
```

### Jak pravidelně denní účet vydělával

[Kalendář historických výsledků](reports/strength/index.html#consistency) umožňuje přepínat mezi účtem 16, dvěma scénáři likvidity a účtem 11 bez večerního vstupu. Výnosy skládáme z jednotlivých denních změn stejného běžícího účtu od ledna 2022 do listopadu 2026. Den s více vstupy má jediný výsledek po všech prodejích. Dny bez nákupu mají v historické simulaci nulovou změnu. Započítáváme jen celé týdny od pondělí do neděle a celé kalendářní měsíce v UTC.

Při běžném plnění skončil účet 16 v zisku v 94 z 256 týdnů a v 29 z 59 měsíců. Od března do září 2026 prodělal sedm měsíců v řadě. Od ledna 2025 do listopadu 2026 vydělal v 7 z 23 měsíců. Pro tuto část nepřerušené simulace činí výnos 9,09 % ročně. Při samostatném startu 1. ledna 2025 s 10 000 USDT vyšel výnos na 10,93 % ročně. Při jiném počátečním zůstatku se vzhledem k limitům podle obratu mění podíl investovaného kapitálu.

Pokud by nejlepší tři dny měly nulový výnos a ostatní denní výnosy zůstaly stejné, výnos účtu 16 by za celé období klesl z 16,85 % na 10,98 % ročně. Od začátku roku 2025 by stejná zkouška snížila roční výnos z 9,09 % na 0,20 %. [Vynechání nejlepších dní](reports/daily/consistency/concentration.csv) měří citlivost na výjimečné obchody. Neprovádí nové rozhodování ani změnu velikosti následných pozic.

[Samostatné roční starty](reports/daily/consistency/windows.csv) začínají vždy prvního dne měsíce s 10 000 USDT a čerstvou evidencí stop-lossů. Při běžném plnění bylo ziskových 48 ze 48 období, bez tří nejlepších dní každého okna 32 ze 48. Alespoň 30 % při propadu do 20 % dosáhlo 12 období. Samotné večerní nákupy nebyly v zisku ani jednou. Okna se překrývají a používají stejnou historii jako vývoj strategie. Po výpočtu zátěžových testů lze výsledky sestavit přes `python daily_consistency.py`, `python daily_windows.py` a `python strength_report.py`.

### Živý denní kalendář

Od 19. 12. 2026 přibližně v 09.32 UTC sledujeme pro účty 11 a 13 až 16 [pokrytí posledních 30 dní](reports/reversal/daily-calendar.csv) a [skutečně zachycené signály](reports/reversal/daily-signals.csv). Každá čtvrthodina dostane příznak dostupnosti při prvním použitelném vyhodnocení. Za dobu před spuštěním evidence ho zpětně nedoplňujeme. Mezera delší než tři minuty mezi snímky zasáhne i obě data při přechodu přes půlnoc. Sloupec délky uvádí jen část mezery uvnitř daného dne.

Při příchodu signálu se uloží okamžik pozorování i plánovaný vstup. Deník rozliší nákup, přednost nového signálu, neuzavřenou předchozí pozici, nedostatek likvidity a zmeškané dvouminutové okno. Neúplný den bez zachyceného signálu označí jako neznámý. U dne s nákupem ponechá výsledek prázdný do uzavření všech pozic a skončení dne UTC.

### Nákupní limity a zátěžový test podle knihy

Od 19. 12. 2026 přibližně v 09.24 UTC evidují virtuální účty 11 až 16 u [prvního pokusu o nákup](reports/reversal/entry-budget.csv) plán, omezení velikosti pozice, rezervu podle obratu, limit právě uzavřené čtvrthodiny, hloubku knihy a výslednou částku včetně nákladů. Široké rozpětí a částka pod minimem mohou nákup zablokovat. Případné doplnění nákupu se účtuje samostatně v obchodním deníku. Pokud výpadek nebo otevřená pozice zabrání pokusu, nevznikne záznam o výši nákupu.

U večerních vstupů jsme sjednotili okno 96 čtvrthodin s historickým testem. Končí uzavřením signální svíčky. Obrat následující čekací čtvrthodiny určuje samostatný limit. U odrazů rezerva nadále vychází z historie před výprodejem. Z 1 969 plánovaných vstupů účtu 16 by se změnilo [25 stropů](reports/daily/book-stress/limits.csv). Rozdíl ve skutečně simulovaných nákupech nepřesáhl ani cent.

Ve [srovnání podle knihy](reports/strength/index.html#bookRisk) vycházíme z 598 úplných sad osmi měn mezi 18. 12. 2026 ve 20.56 a 19. 12. 2026 v 09.14 UTC včetně mezer v měření. Pro každou měnu použijeme medián desetiny dostupného objemu na slabší straně knihy do 0,1 % od středu. Minutové ceny považujeme za střed a připočítáme polovinu pozorovaného rozpětí v každém směru navíc k dosavadnímu skluzu. Hloubku tím omezujeme pouze při nákupu. Výstupy si ponechávají historické minutové limity obratu. Přísnější varianta používá 10. percentil hloubky a 90. percentil rozpětí. Krátký vzorek je pouze zátěžový scénář a nedokládá historickou likviditu.

| Účet 16 od ledna 2022 do listopadu 2026 | Hlavní nákupy omezené hloubkou | Ročně | Propad | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| Původní minutová simulace | 0 / 330 | 16,85 % | 8,31 % | 11,06 % |
| Medián hloubky i rozpětí | 41 / 330 | 14,69 % | 7,14 % | 9,29 % |
| Nižší hloubka a větší rozpětí | 61 / 330 | 13,58 % | 7,16 % | 8,51 % |

Samostatný [test doplnění](reports/daily/book-stress/retry.csv) zkouší první nákup hned v první minutě a případný další ve druhé minutě při nedostatku hloubky. Oproti horní tabulce se liší načasování. Při mediánech a běžném plnění vyšel roční výnos 14,99 % bez doplnění a 16,44 % s ním. Z 36 dokoupení bylo 35 na ADA. Od začátku roku 2025 činil rozdíl 9,47 % proti 9,73 % ročně. U běžícího účtu 15 rozhoduje skutečná novější nabídka a zůstatek původního rozpočtu, přičemž večerní nákup má oproti účtu 16 vyšší limit.

V [kontrole na 37 dvojicích snímků](reports/daily/book-stress/paired.csv) se pro každou dvojici opakuje stejných 330 hlavních nákupů se stejnými historickými rozpočty. Druhý pokus se řídí hloubkou a rozpětím novějšího snímku. Medián součtu rozdílů zisků za celé období byl 874 USDT. Po vyloučení dokoupení ADA klesl na 9 USDT. Výsledky nelze sčítat napříč dvojicemi ani je pokládat za nezávislá pozorování. Úspěch tohoto postupu na budoucích obchodech zůstává otevřený.

Po přípravě podkladů pro účet 16 lze použít `python book_stress.py`, `python book_retry.py`, `python book_pairs.py` a `python strength_report.py`. První příkaz uchovává [původní vzorek](reports/daily/book-stress/sample.csv) z místního deníku. Pro reprodukci po vypršení třicetidenní historie knihy je potřeba tento soubor zachovat.

### Učení z čistého výsledku večerních nákupů

[Přehled](reports/strength/index.html#eveningRank) porovnává účet 16 se třemi modely. Každý měsíc se lineární regrese s penalizací učí z předchozích 365 dní. První trénink v lednu 2022 měl 266 použitelných dní od února 2021 po kontrole archivů. Vstupy zahrnují cenové pohyby, kolísání, polohu ceny ve čtyřhodinovém rozpětí, obrat a převahu kupujících. V 19.30 UTC se podle již uzavřených svíček rozhoduje mezi ETH, SOL, XRP a DOGE. Pro učení modelujeme na každé měně samostatný večerní nákup za nejvýše 125 USDT včetně následného prodeje. Od každého výsledku odečítáme průměr daného večera pro všechny čtyři možnosti. Neprovedený nákup má před odečtením průměru nulu. Modely tak odhadují vzájemné pořadí měn. V porovnání účtů se skutečná simulovaná částka mění podle zůstatku a likvidity a platí přednost hlavních signálů.

| Výběr v 19.30 UTC | Ziskové dny / aktivní | Ročně | Samotné večery celkem | Průměrná ztráta / zisk večer | 1.–18. 12. 2026 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nejslabší za čtyři hodiny, účet 16 | 999 / 1 785 | 16,85 % | −5,25 % | 2,79× | −0,26 % |
| Odhad čistého výnosu | 966 / 1 787 | 16,87 % | −5,19 % | 2,54× | −0,28 % |
| Odhad šance na zisk | 1 082 / 1 787 | 16,77 % | −5,61 % | 3,30× | −0,30 % |
| Výnos s omezením extrémů při učení na ±1 % | 1 054 / 1 788 | 16,65 % | −6,02 % | 3,21× | −0,30 % |

První čtyři číselné sloupce pokrývají leden 2022 až listopad 2026 při běžném plnění. Poměr vychází z velikosti ztrát a zisků v procentech účtu. Prosincová kontrola používá modely uzavřené k 1. prosinci a známé historické období. Zlepšení ročního výnosu při výběru podle očekávaného výnosu bylo 0,016 procentního bodu. Po vynechání tří nejpříznivějších dnů pro změnu výběru vyšlo −0,035 procentního bodu. Při horším plnění klesl výnos z 11,06 % na 11,02 %. Ve virtuálním provozu proto zůstává původní výběr.

Po přípravě archivů a výpočtu velikostí přes `python prior_size.py` spusťte `python evening_rank.py`, `python evening_check.py --download` a `python strength_report.py`. Další přepočty vystačí s uloženými prosincovými minutami bez přepínače `--download`. K dispozici jsou [měsíční modely](reports/daily/evening-rank/models.csv), [volby měn](reports/daily/evening-rank/choices.csv), [výsledky](reports/daily/evening-rank/summary.csv), [citlivost na výběr dní a měsíců](reports/daily/evening-rank/audit.csv) a [prosincové obchody](reports/daily/evening-rank/december_trades.csv).

### Večerní limit s nákupem po vypršení

[Pokus s levnějším vstupem](reports/strength/index.html#bidTest) zachovává výběr měny, pravidla prodeje, velikost nákupu a přednost hlavního signálu účtu 16. První minuta od 19.45 UTC určuje cenu. Po minutě na zadání je virtuální limit aktivní od 19.47 včetně do 19.56 bez poslední hranice. Když první cena při příchodu už leží na limitu nebo pod ním, model čekající příkaz nevytvoří. Pokud do 19.56 nákup neproběhne, po minutě na zrušení následuje jediný pokus za tržní cenu v 19.57. Po částečném nákupu už nic nedoplňujeme. Poplatek zůstává 0,1 % na každé straně. Při limitním vstupu se neúčtuje vstupní skluz, na prodeji zůstává.

[První srovnání](reports/daily/evening-bid/summary.csv) zkouší samotný odklad a slevy 0,05 % a 0,15 %. V základním modelu musí minimum klesnout o více než 0,01 % pod limit. Počítáme nejvýše 2 % objemu agresivních prodejů v této minutě, ve ztíženém scénáři 0,5 %. Přísnější varianta vyžaduje i závěr minuty více než 0,05 % pod limitem. Varianta `far_deep` používá jen minimum a vyžaduje přesah 0,10 %. První model se slevou 0,15 % zvedl roční výnos z 16,85 % na 17,04 % za leden 2022 až listopad 2026. V přísnější variantě zbylo 16,90 % a počet ziskových dní klesl z 999 na 980. V samostatné kontrole roku 2021 se při slevě 0,15 % i v základním modelu zhoršil celkový výsledek z 12,30 % na 11,66 %.

Pro [sekundové ověření](reports/daily/evening-bid/seconds.csv) bereme všech 566 dnů, kdy minutový model se slevou 0,15 % dovolil čekající nákup. U ostatních dnů se limit při omezení započteného objemu nemůže dodatečně vyplnit. Časy, ceny a objemy po minutách znovu skládáme z devíti minut sekundových dat. Prodejní objem započítáváme jen ze sekund, ve kterých pod hranici kleslo alespoň minimum (`touch`), případně se pod ní udrželo i maximum (`below`). Tyto varianty neznají pořadí příkazů ve frontě. Přínos odlišného vstupu vůči samotnému čekání ukazuje [párové srovnání](reports/daily/evening-bid/sensitivity.csv). Sloupce s vynecháním tří dnů vyřazují z obou účtů tři data nejvíce ve prospěch změny.

Při přísnější sekundové kontrole `below` prošlo 498 limitních nákupů. [Výnos celého účtu](reports/daily/evening-bid/checked.csv) při běžném plnění činil 17,06 % ročně, ziskových bylo 1 002 z 1 784 aktivních dní. Samostatné večerní obchody s limitem 125 USDT [ztratily po nákladech](reports/daily/evening-bid/costs.csv) 457,36 USDT oproti původním 546,35 USDT. [Rozklad rozdílu](reports/daily/evening-bid/attribution.csv) oceňuje na každém dni menší ze dvou útrat. Rozdíl nakoupeného množství při stejné útratě oceněný původní čistou prodejní cenou přispěl −37,72 USDT. Změna prodejní ceny při novém množství přidala 73,88 USDT. Rozdílné velikosti nákupů a chybějící obchody přidaly 52,83 USDT. Jde o zpětné vysvětlení, protože původní prodej mohl časově předcházet novému nákupu. V provozu účet 16 zůstává beze změny.

[Snímky knihy](reports/daily/evening-bid/book.csv) slouží k samostatné kontrole ceny. V každé čtvrthodině měříme čtyři měny a vyžadujeme čerstvé snímky v každé sledované minutě. Referencí je střed rozpětí v minutě 1. K průchodu pod limit musí po zadání klesnout nejlepší prodejní nabídka pod hranici na některém snímku v minutách 3 až 10. U tržního nákupu používáme nejlepší nabídku plus rezervu na skluz. Při srovnání požadujeme dostatečnou kapacitu pro 125 USDT. Kladné hodnoty `savings_bp` znamenají nižší odhad nákupní ceny. Pozorování všech čtvrthodin nezachycují výběr večerní měny, výsledek prodeje ani pohyby mezi snímky. Nepřipisují se žádnému účtu.

Po přípravě podkladů pro `prior_size.py` lze testy spustit v uvedeném pořadí. Při opakování s uloženými sekundovými daty lze vynechat `--download`. Kontrola snímků vyžaduje běh virtuálního účtu a uložené snímky v místní databázi.

```powershell
python evening_bid.py
python bid_ticks.py --download
python bid_replay.py
python bid_attribution.py
python bid_book.py
python strength_report.py
```

### Večerní výběr zisku podle kolísání ceny

[Srovnání pěti cílů a proměnlivého pravidla](reports/strength/index.html#adaptiveTarget) vychází z účtu 16. V 19.30 UTC změříme střední kvadratickou hodnotu posledních 96 uzavřených čtvrthodinových logaritmických výnosů vybrané měny. Pro odhad na 14 čtvrthodin ji násobíme odmocninou ze 14. Polovině odhadu přiřadíme nejbližší z cílů 0,45 %, 0,60 %, 0,90 %, 1,20 % a 1,80 %. Čekací čtvrthodina ani cena plnění do volby nevstupují. Cíl označuje růst od nákupní ceny před náklady. Prodej po částech začíná nejdříve v následující minutě po potvrzení cíle na uzavřené svíčce. Přednost hlavních signálů zůstává stejná.

V období od ledna 2022 do listopadu 2026 dosáhl proměnlivý cíl při běžném plnění 16,83 % ročně oproti původním 16,85 %. Pevný cíl 0,45 % vyšel na 16,90 % a přidal 100 ziskových dnů. Při horším plnění však počet ziskových dnů klesl z 653 na 337. U rozdílu ročních výnosů pro 0,45 % zahrnuje prostředních 90 % výsledků při převzorkování tříměsíčních bloků i záporné hodnoty. Varianty zůstávají výzkumné.

Samostatná kontrola používá stejná množství nakoupená do 125 USDT bez skládání výnosů. U původního cíle přineslo 1 632 nákupů hrubých 49,97 USDT, skluz stál 198,77 a poplatky 397,55 USDT. Při stejných plněních by tedy nestačilo ani zrušení poplatků. V souboru `audit.csv` je také kontrola bez problematických dnů a srovnání s 10 000 náhodnými přerozděleními cílů uvnitř každého měsíce. Řádek `hindsight` používá budoucí výsledky k určení nejlepší možné volby mezi těmito pěti výstupy pro každý nákup. Slouží pouze jako horní mez.

```powershell
python evening_time.py
python adaptive_target.py
python target_audit.py
python strength_report.py
```

### Rozhodování mezi nákupem a čekáním

[Postupný výběr času](reports/strength/index.html#entryModel) zachovává šest možných časů a stejný výběr měny jako srovnání pevných hodin. V každém z prvních pěti termínů model vyhodnotí rozdíl mezi nákupem a dalším čekáním. Rozhodnutí vychází z posledních 96 uzavřených čtvrthodin. Sledujeme hodinový a čtyřhodinový pohyb vybrané měny i BTC, odstup za ostatními měnami, převahu kupujících, relativní obrat, kolísavost a polohu ceny ve čtyřhodinovém rozpětí. Při první kladné předpovědi se další výběr zastaví. Varianta s rezervou vyžaduje výhodu přes 0,1 % rozpočtu. Pokud žádná předpověď nevyhoví, zůstává poslední možnost v 19.45 UTC. Neprovedený pokus se neopakuje a hlavní signály mají stále přednost.

Na počátku každého měsíce se z posledních nejvýše 730 dní učí pravidla postupně od posledního rozhodnutí k prvnímu. [Koeficienty](reports/daily/entry-clock/learn/models.csv) vycházejí z lineární regrese s penalizací velikosti vah. Porovnáváme výsledek samostatného nákupu za maximálně 125 USDT s výsledkem pokračování podle pozdějších rozhodnutí. Při tréninku omezujeme vliv extrémních rozdílů na ±2 % rozpočtu. Při hodnocení používáme plné výsledky včetně nákladů. Rok 2022 slouží pro první trénink. Stejné historické období používáme v dalších vývojových testech, takže ani časově oddělené měsíční trénování nezajišťuje nezávislé ověření celé strategie.

Od ledna 2023 do listopadu 2026 při běžném plnění [celý účet](reports/daily/entry-clock/learn/summary.csv) dosáhl s pevným večerním časem 19,75 % ročně a 756 ziskových dnů. Model dosáhl 19,66 % a 787 ziskových dnů. Výsledek samostatných nákupů modelu −475,99 USDT byl lepší než 57,21 % z [10 000 náhodných rozvrhů](reports/daily/entry-clock/learn/random.csv). Stejný večerní čas dosáhl −446,57 USDT a překonal 80,37 % rozvrhů. V náhodném srovnání losujeme každý den rovnoměrně jeden ze šesti časů. Druhá kontrola přeskládává časy v rámci měsíce při zachování počtů jednotlivých hodin. Celý účet se přepočítává jen pro jeden předem určený náhodný rozvrh.

V [kontrole rizika](reports/daily/entry-clock/learn/diagnostic.csv) se největší propad po minutách zmenšil z 8,44 % na 7,85 %. Při použití původního pravidla pouze 24. listopadu 2024 se u modelu vrátil na 8,42 %. Tehdy doplňkový nákup XRP skončil ztrátou a prodloužil snížení velikosti dalšího hlavního nákupu XRP. Podle denních zůstatků měl model propad 5,18 % proti 5,13 % při večerním pravidlu. Model v provozu nepoužíváme.

**Oprava při opakovaném stop-lossu.** Nová ztráta nesmí zrušit již běžící sedmidenní omezení ve zbytku stejného dne UTC. Ještě tentýž den zůstává v platnosti předchozí ochrana. Od dalšího dne začne nových sedm dní se sníženým nákupem dané měny. Oprava je součástí společné simulace i účtů na veřejné knize. Znovu byly přepočítány historické rozvrhy, dotčené původní testy s XRP z roku 2021 a test počtu otevřených kontraktů pro hranici propadu BTC 0,5 %.

Po testu pevných časů lze výpočty a nezávislé přehrání rozhodnutí ze souboru parametrů spustit v uvedeném pořadí.

```powershell
python entry_learn.py
python entry_learn_replay.py
python entry_learn_audit.py
python entry_learn_risk.py
python strength_report.py
```

### Stejné pravidlo nákupu v různých časech

[Šest plánovaných vstupů](reports/strength/index.html#entryClock) v 00.15, 04.15, 08.15, 12.15, 16.15 a 19.45 UTC testujeme každý na samostatném účtu. Vždy o čtvrt hodiny dříve vybereme podle předchozích čtyř hodin nejslabší z ETH, SOL, XRP a DOGE. První možné plnění je po další minutě. Ponecháváme velikost doplňkových pozic do 1,25 % účtu, cílový růst 0,6 %, ochrany i přednost hlavního signálu. U doplňkových pozic vyřazujeme pro všech šest časů stejné dny s nedostatky v datech a dny bez spolehlivého předchozího dne. Proto se kontrolní účet v 19.45 UTC liší od historického účtu 16.

V [simulaci celého účtu](reports/daily/entry-clock/summary.csv) od ledna 2022 do listopadu 2026 měl při běžném plnění nejvyšší roční výnos ze šesti časů původní večerní vstup s 16,85 %. Samotné doplňkové pozice ztratily v tomto čase 5,26 % za celé období. [Samostatné nákupy](reports/daily/entry-clock/common.csv) mají rozpočet do 125 USDT. Na 1 597 společných dnech skončilo všech šest pevných časů po nákladech ve ztrátě od 533,02 do 670,50 USDT. Pro 1 267 dnů při každém načasování vystačila likvidita na celou částku. U stejného dne mohou různé časy vybrat jinou měnu.

[Zpětný výběr](reports/daily/entry-clock/potential.csv) ukazuje ziskový vstup alespoň v jednom čase v 1 579 z 1 597 společných dnů, při horším plnění v 1 371 z 1 510 dnů. Takový výběr vyžaduje znalost budoucích výsledků. Dostupnost plnění ve všech šesti časech také známe až na konci dne. Tyto údaje slouží pouze ke srovnání, žádné z těchto rozhodnutí nepřepisuje virtuální deník.

Po přípravě `evening_time.py` a záznamů `reports/minute/differences.csv` lze testy spustit příkazy `python entry_clock.py`, `python entry_clock_audit.py` a `python strength_report.py`.

### Učení času prodeje a omezení večerního vstupu

[Pokus s časem prodeje](reports/strength/index.html#learnedExit) nechává stejné nákupy jako účet 16. Po 60, 120 a 180 minutách od plánovaného vstupu v 19.45 UTC model z posledních uzavřených minut odhaduje rozdíl mezi dřívějším prodejem v pěti částech a běžným dokončením obchodu. Vidí pohyb od nákupu, odstup od minima a maxima, změny ceny a převahu kupujících za 5 a 15 minut, kolísavost, relativní obrat a rozpětí posledních 15 minut. Rozhodnutí předchází první možné prodejní minutě o jednu minutu. Dál platí stop-loss, cíl 0,6 % a přednost hlavního signálu.

Pro každý z těchto časů se od začátku měsíce používá samostatná lineární regrese s penalizací velikosti koeficientů. [Parametry](reports/daily/exit-learning/models.csv) vycházejí z nejvýše 730 předchozích dní. Prvním zdrojem byly obchody z roku 2021. Je potřeba alespoň 80 dokončených příkladů pro daný čas, jinak zůstává původní prodej. Při učení omezujeme vliv extrémních příkladů na ±2 % z vložené částky. Skutečné výsledky v simulaci ponecháváme celé. [Odhady](reports/daily/exit-learning/scores.csv) a volby jsme znovu spočítali z uložených koeficientů. V daném dni smí dřívější prodej vyvolat jen první splněná podmínka.

Při běžném plnění za leden 2022 až listopad 2026 [výnos účtu](reports/daily/exit-learning/summary.csv) stoupl z 16,85 % na 16,89 % ročně, počet ziskových dní klesl z 999 na 896. Na 2 903 odhadech činila [odmocnina průměrné čtvercové chyby](reports/daily/exit-learning/errors.csv) 83,01 bazického bodu oproti 82,74 u prostého průměru dřívějších omezených příkladů. Jedna pozice může mít až tři odhady. [Párový test](reports/daily/exit-learning/sensitivity.csv) obsahuje kladné i záporné změny ročního výnosu. Model není nasazen.

**Zpětný výběr se znalostí budoucnosti je diagnostika.** Při stejných nákupech s limitem 125 USDT by i vždy správná volba z původního prodeje a tří časů dřívějšího prodeje vedla za celé období jen k +9,84 USDT. Při horším plnění vychází −531,61 USDT. V [další kontrole](reports/daily/exit-learning/hindsight.csv) jsme pro každý z 1 639 večerů navíc vyzkoušeli všechny čtyři měny. Zahrnujeme alespoň jeden nákup, pokud se některý mohl vyplnit. Ve 335 případech nebyla zisková žádná ze 16 kombinací. V horším scénáři to bylo 609 večerů. Řádek `equal` zahrnuje jen dny, kdy každá měna umožnila nákup za celých 125 USDT. Zpětné srovnání se nepoužívá pro trénink ani pro zadávání virtuálních obchodů.

Po testu `evening_time.py` lze výsledky reprodukovat bez přístupu k síti.

```powershell
python exit_learning.py
python exit_learning_replay.py
python exit_learning_audit.py
python evening_bounds.py
python strength_report.py
```

### Rychlost večerního prodeje

Od 19. 12. 2026 v 10.02 UTC sledujeme na [virtuálním účtu 17](reports/reversal/paper.html#quickProfitPanel) stejné vstupy, limity, hlavní signály a ochrany jako na účtu 16. Při prvním dosažení růstu o 0,6 % na nejlepší nabídce kupujících zkusí nový účet prodat celou večerní pozici na stejném snímku. Kupující musí poptávat celé množství na cílové ceně nebo výše a hodnota pozice podle středu rozpětí se musí vejít do limitu pro obrat, rozpětí a hloubku. Pokud podmínka nevyjde, pozice se dál prodává v pěti částech podle původního pravidla. Stop-loss a uvolnění pro hlavní signál mají přednost. Účet 17 má vlastní virtuální hotovost a zapojuje se i do denního kalendáře a kontroly velikosti nákupů.

[Společné večerní vstupy](reports/reversal/quick-profit-pairs.csv) se objeví po úplném doprodání na obou účtech. Jde o shodnou měnu i čas nákupu v milisekundách. Porovnáváme čistý výnos dělený skutečnou útratou, protože zůstatky se mohou lišit. Kladné číslo v bazických bodech znamená výhodu účtu 17. Sloupec `quick_exit` rozlišuje rychlý prodej od použití původních pravidel. Dvojice se evidují odděleně od výsledku celého dne.

[Minutová simulace](reports/strength/index.html#exitTime) od ledna 2022 do konce listopadu 2026 může ověřit jen dostupný zobchodovaný objem. Pokus prodat najednou v první minutě po dosažení cíle zvýšil historický výnos celého účtu z 16,85 % na 16,87 % ročně. Počet ziskových dní stoupl z 999 na 1 013 při stejných 1 785 aktivních dnech. [Samostatné nákupy](reports/daily/evening-time/isolated.csv) s limitem 125 USDT zůstaly ve ztrátě 535,15 USDT. Zlepšení o 11,20 USDT by vymazal dodatečný skluz zhruba 0,0105 % na prodejích po dosažení cíle. [Citlivost](reports/daily/evening-time/sensitivity.csv) při 10 000 výběrech tříměsíčních bloků obsahuje i záporné změny ročního výnosu. Jde o experiment na dosud známých datech.

Další varianty zkoušejí dvě části, vynucený prodej po jedné nebo dvou hodinách a prodej při prvním závěru minuty pod nákupní cenou od příslušného času. U každé varianty dál platí stop-loss, přednost hlavního signálu a časový limit. Po přípravě večerních nákupů pomocí `evening_bid.py` a `bid_replay.py` spustíme `python evening_time.py` a `python strength_report.py`.

### Prodej poloviny večerní pozice

V [testu výstupů](reports/strength/index.html#partialExit) začíná po uzavření minuty s růstem alespoň 0,6 % postupný prodej poloviny pozice. Zbytek může zůstat otevřený do časového výstupu nebo do ztráty poloviny dosavadního růstu měřeného z minutových závěrů. Dvě další varianty takto postupují pouze při růstu za pět úplných minut po vstupu a podílu iniciovaných nákupů nad 55 % nebo pod 45 %. Pokud podmínka chybí, prodává se po dosažení cíle celá pozice. Stop-loss a přednost hlavního signálu zůstávají v platnosti.

Při běžném plnění od ledna 2022 do listopadu 2026 přineslo držení druhé poloviny do časového výstupu 823 ziskových dnů místo 999 při 1 785 aktivních dnech. Oba roční výnosy po zaokrouhlení činí 16,85 %. Při [stejných nákupech za nejvýše 125 USDT](reports/daily/evening-exit/isolated.csv) by tato změna prodeje přidala za celé období 7,00 USDT. Bez tří nejlepších dní pro tuto úpravu by ubrala 12,40 USDT. [Výsledky](reports/daily/evening-exit/summary.csv) zahrnují i starší a novější období. Po přípravě podkladů pro velikost nákupů je přepočítá příkaz `python evening_exit.py`.

### Prudké poklesy na dalších 24 měnách

[Rozšíření účtu 16](reports/strength/index.html#wider) testuje odrazy ve třech dalších skupinách po osmi měnách podle `CONTROL`, `HOLDOUT` a `BLIND` v souboru `spot_archive.py`. Jde o již známou historii. V každé skupině hledáme do 19.30 UTC první pokles o 8 % za hodinu, o 10 % za čtyři hodiny nebo zaostání o 4 procentní body za hodinovým průměrem skupiny. Vždy vyžadujeme alespoň čtyřnásobek průměrného obratu předchozích 96 čtvrthodin. Rozhoduje první signál, při shodě času se limit rozdělí mezi vybrané měny. Následuje čekací čtvrthodina. U hlavních signálů zůstává původní přednost. Rozšíření nezasahuje do běžících virtuálních účtů.

| Varianta | Dny s nákupem | Ročně | Propad | Ročně při horším plnění |
| --- | ---: | ---: | ---: | ---: |
| Účet 16 | 1 785 | 16,85 % | 8,31 % | 11,06 % |
| Všechny skupiny | 1 783 | 16,37 % | 9,19 % | 9,73 % |
| Společný limit 1,25 % | 1 783 | 16,93 % | 8,40 % | 11,14 % |
| Šestina původního limitu podle obratu | 1 782 | 17,24 % | 8,80 % | 11,32 % |
| Limit podle nejklidnější půlhodiny | 1 783 | 16,65 % | 9,16 % | 10,91 % |
| Vynechat večerní vstup při varování | 1 683 | 17,01 % | 8,30 % | 11,28 % |

Od ledna 2022 do listopadu 2026 zůstalo v přísnějším scénáři bez dodatečného omezení neprodaných 135,274 UNI dne 4. června 2025. Zůstatek jsme ocenili nulou. Omezení na šestinu původního objemového limitu snížilo nákup z 2 541 na 438 USDT a pozici se podařilo doprodat. U nejklidnější půlhodiny používáme 0,5 % minimálního obratu ve dvou sousedních čtvrthodinách za den před signálem. V obou případech se podle už sníženého limitu přepočítá i dostupnost větších pozic. Při limitu na šestinu obratu po [odebrání tří nejpříznivějších dnů](reports/daily/wider-reversal/sensitivity.csv) zaostal roční výnos za účtem 16 o 1,13 procentního bodu.

Samostatná kontrola bez náhradního nákupu vypouští večer po varování. Při [10 000 náhodných výběrech](reports/daily/wider-reversal/omissions.csv) jsme ze zaznamenaných výnosů odstranili stejný počet vstupů pro každou kombinaci měny a měsíce bez přepočtu dalších pozic. Při běžném plnění takto 1,49 % výběrů dosáhlo alespoň stejného výsledku. Po předchozím hledání pravidel na těchto datech je to pouze popis historie. [Od 1. do 18. prosince](reports/daily/wider-reversal/december.csv) by filtr vynechal tři ziskové večery a prohloubil ztrátu z 0,264 % na 0,284 %.

Po přípravě historie účtu 16 spusťte `python wider_reversal.py --download`, `python wider_skip.py`, `python wider_check.py --download` a `python strength_report.py`. Pro přepočet z místních archivů lze vynechat `--download`. Jednorázová kontrola `python wider_check.py --download --today` používá jen dnešní již uzavřené svíčky do 19.30 UTC a předchozí den pro výpočet obratu. [Aktuální záznam](reports/daily/wider-reversal/current.csv) platí pouze do uvedeného času.

### Širší výběr měn a prosincová kontrola

V [prvním srovnání](reports/daily/cross/screen.csv) model odděluje společný pohyb trhu od pohybu jednotlivých měn. V každém měsíci od července 2022 do listopadu 2026 se koeficienty počítají jen ze starších ukončených dnů, nejvýše za 365 dní. Trénink a ukazatele trhu používají stále 32 měn, šířka výběru omezuje kandidáty pro nákup. Po rozhodnutí následuje jedna čekací čtvrthodina a odhad držení 3,5 hodiny s 8% stop-lossem. Jde o předběžnou simulaci s poplatky a skluzem na čtvrthodinových cenách. Denní varianta s limitem 2,5 % účtu ztratila při výběru ze 4, 8 a 32 měn postupně 10,87 %, 9,84 % a 10,67 % za celé období. Pevný výběr dnes známých párů může zkreslit minulou výkonnost.

V [minutovém testu](reports/daily/cross/breadth.csv) se přes půlnoc sleduje výnos všech 32 měn za právě skončený den. Při mediánu nejméně 2 % se vybírá nejvyšší kladný týdenní výnos mezi 4, 8 nebo 32 měnami. Nákup v 00.15 UTC má limit 10 % kapitálu, prodej probíhá nejpozději před koncem dne. Zkontrolováno bylo 696 odlišných minutových oken. V [kombinaci s účtem 14](reports/daily/cross/combined.csv) má původní ranní signál přednost. Nový ranní obchod nahradí večerní a může být dříve ukončen při pozdějším původním signálu. Od ledna 2022 do listopadu 2026 snížily všechny tři varianty výnos proti účtu 14. U 32 měn činil výnos 14,56 % ročně oproti 15,87 %. Od ledna 2025 činil 11,42 % oproti 9,74 %.

[Oddělený přepočet 1.–18. prosince 2026](reports/daily/december/summary.csv) používá veřejné minutové záznamy a nový počáteční zůstatek 10 000 USDT. Oba denní účty by tehdy postupovaly stejně. Uskutečnilo by se 18 večerních nákupů s osmi zisky a deseti ztrátami. Ztráta před náklady činila 37,07 USDT a po nákladech 49,30 USDT. Srovnání s BTC předpokládá, že investor použije celý účet, zatímco večerní strategii stačí nejvýše 2,5 % na jeden vstup. Jde o zpětný test a jeho obchody nevstupují do virtuálního deníku.

Testy [společného omezení po ztrátě](reports/daily/stops.csv) a [odděleného omezení](reports/daily/separate/stops.csv) ponechávají původní 8% stop-loss hlavní strategie a mění hranici jen u večerního nákupu. Při oddělené evidenci se ztrátový výstup promítá do příštích sedmi dní pouze u stejného typu obchodu na stejné měně. Hranice 0,6 % zlepšila historický výnos na 16,08 % ročně, ale snížila počet ziskových dní na 801 z 1 785. Při výběru těchto hranic byl prosincový výsledek již známý. Vliv stop-lossu uvnitř minuty lze z historických svíček pouze odhadovat.

Po přípravě archivů a výchozích účtů lze výsledky zopakovat příkazy `python cross_daily.py`, `python cross_breadth.py --download`, `python cross_priority.py`, `python december_check.py --download`, `python daily_stops.py`, `python daily_stops.py --separate` a `python strength_report.py`. Pro první sestavení prosincové kontroly je zapotřebí uložený panel `data/btc-comparison.json`. Další přepočty využívají uložené výřezy v `data/december_check` a obejdou se bez přepínače `--download`.

### Čekající limitní obchody

V [simulaci večerních nákupů](reports/daily/limits/summary.csv) přebíráme původní signály účtu 14. Limit pro večerní nákup se odvozuje z poslední zavřené minuty před 19.45 UTC a platí až dvě hodiny. Při slevě 0,25 % a cílovém růstu 0,6 % zůstalo z 1 639 příležitostí 517 bez nákupu. Z 1 122 uskutečněných večerních nákupů bylo 686 ziskových. Samotné večerní obchody ztratily za celé období 5,42 % účtu. Celkový výsledek těží z původních signálů.

V [celodenním testu](reports/daily/limits/audit.csv) běží každý scénář samostatně od ledna 2022 do listopadu 2026 bez původních signálů. Po prvním intervalu s nákupem už ten den bot nové nabídky nezadává. Pokud v tomto intervalu dojde na více měn, započte všechny nákupy. Maximálně může nakoupit ETH, SOL, XRP a DOGE za 2,5 % kapitálu na každou měnu. Test vylučuje stejných 18 dní s výpadky nebo nesrovnalostmi a navazující historií jako test pětiminutových poklesů.

* [Obnova po čtvrthodině](reports/daily/limits/scan.csv) využívá závěr poslední čtvrthodiny jako referenční cenu. První minuta je vyhrazená na zadání.
* [Obnova po dvou minutách](reports/daily/limits/relative.csv) střídá minutu pro zadání s minutou pro nákup. Cena vychází ze závěru před 15 minutami. Varianta podle trhu ji při poklesu snižuje o medián pohybu dalších tří měn. Nákupní limit je vždy alespoň 0,1 % pod posledním známým závěrem.
* [Zkrácené držení](reports/daily/limits/short.csv) zkouší zahájit postupný prodej po 5, 15, 30 nebo 60 minutách s další minutou na provedení prvního prodeje. Běžný časový výstup začíná půl hodiny před koncem čtyřhodinového okna nebo před 23.45 UTC podle toho, co přijde dřív.

Každá limitní cena vyžaduje průchod alespoň o 0,01 % za hranici, samotný dotyk nestačí. Plnění odhaduje podíl na minutovém obratu agresivních obchodů v opačném směru. Jde o odhad, protože v historických datech chybí pořadí příkazů a objem na konkrétní ceně. Při běžném scénáři bot využije nejvýše 2 % tohoto obratu, při horším 0,5 %. Při otevření minuty pod nákupním limitem běžný scénář nákup vynechá, varianta `gap` dovolí plnění za původní limit. Varianta `close` vyžaduje také závěr minuty za hranicí. Bot simuluje poplatek 0,10 % na obou stranách a skluz u nucených prodejů. Prodeje za limitní cenu nepovoluje v minutě nákupu ani v minutě, kdy mohl být zasažen stop-loss.

Žádná z 92 celodenních kombinací při běžném ani horším plnění za celé období nevydělala. Při obnově podle trhu, nákupní hranici 1 % a cíli 0,6 % vyšlo 1 034 z 1 373 dní v plusu. Průměrný zisk byl 0,0107 % celého účtu a průměrná ztráta 0,0519 %. Výsledkem byla ztráta 6,29 %. Simulace neslouží k doplnění reálného virtuálního deníku.

Po přípravě minutových archivů lze testy spustit příkazy `python resting_run.py`, `python resting_scan.py`, `python resting_relative.py`, `python resting_relative.py --short`, `python resting_audit.py` a `python strength_report.py`. Kontrola skládá výsledky ze samostatných plnění, ověřuje datum vstupu a výstupu, rozpočty a přípustný počet pozic.

### Prémiový index a nákupy na spotovém trhu

[Přehled archivů](reports/daily/premium/archives.csv) zahrnuje 300 měsíčních souborů z [veřejného archivu Binance](https://data.binance.vision/?prefix=data/futures/um/monthly/premiumIndexKlines/). Pro BTC, ETH, SOL, XRP a DOGE obsahují čtvrthodinová data prémiového indexu od prosince 2021 do listopadu 2026. Po ověření kontrolních součtů, časů a cenových rozsahů zbývá 1 258 chybějících záznamů, které nedoplňujeme. V testu je index pouze vstupem pro výběr. Obchody používají historické spotové ceny a objemy.

Z posledních čtyř uzavřených svíček počítáme průměr rozdílu indexu příslušné měny a BTC. Každý signál potřebuje úplnou hodinovou historii všech pěti měn. Vstup povolujeme až po další uzavřené čtvrthodině. [Pevné varianty](reports/daily/premium/summary.csv) pracují s rozdílem 5, 10 nebo 20 bazických bodů. [Proměnlivé varianty](reports/daily/premium/scaled/summary.csv) na začátku dne zafixují medián a mezikvartilové rozpětí dělené 1,349 z 30 dní před prvním porovnáním. Pro každou měnu musí zbýt aspoň 27 dní platných pozorování. Zkoušíme velký kladný rozdíl, velký záporný rozdíl a návrat nad zápornou hranici. Simulace má limit 2,5 % účtu na nákup.

Do [srovnání s účtem 14](reports/daily/premium/combined.csv) vstupuje první vysoký kladný rozdíl do 19.30 UTC. Původní signál má přednost, večerní nákup se při novém vstupu vynechá. Při pětinásobné odchylce vzniklo 73 nových obchodů a roční výnos se změnil z 15,87 % na 16,00 %. Od ledna 2025 činil 9,71 % proti původním 9,74 %. Po vynechání tří dnů s největší relativní výhodou skončila nová varianta se zůstatkem o 0,18 % nižším. Výběr variant po prohlédnutí výsledků může výhodu nadhodnotit. Žádná z těchto změn nezasahuje do obchodních pravidel běžících účtů.

Reprodukce po přípravě spotových dat používá `python premium_data.py --download`, `python premium_signal.py`, `python premium_replay.py`, `python premium_replay.py --scaled`, `python premium_combined.py` a `python strength_report.py`.

### Zpožděná reakce vůči bitcoinu

[Test reakce měn](reports/strength/index.html#response) měří běžnou závislost výnosu každé ze čtyř měn na BTC z 288 nepřekrývajících se pětiminutových logaritmických výnosů před sledovaným pohybem. Vyžadujeme korelaci alespoň 0,5 a kladný sklon regrese do 2,5. BTC se musí posunout alespoň o 0,5 % při dvojnásobku obvyklého objemu za předchozí hodinu a podílu agresivních obchodů ve směru pohybu nad 55 %. Vybíráme největší standardizované zaostání za odhadem alespoň o 0,006 v logaritmickém výnosu a dvě směrodatné odchylky reziduí. Přehrání zkrácené historie končící poslední uzavřenou minutou ověřilo všech 875 signálů včetně rozšíření z roku 2021. Používáme stejná omezení dat jako u rychlých poklesů BTC.

Samostatné nákupy s limitem 125 USDT srovnáváme ve stejné minutě s BTC a s nejslabší měnou. V přehrání účtu má hlavní signál přednost. Kontrola s hotovostí vynechá doplňkový nákup při stejném signálu. Týdenní varianty s reakcí na BTC zkoušejí výběr zisku po růstu o 0,6 % a v týdnu po nákupu další doplňkové pozice neotevírají. Samostatné týdenní pravidlo účtu 18 tento model nepoužívá.

Po přípravě minutových dat, ověření rozdílů v roce 2021 a sestavení výsledků pro výběr večerního zisku lze testy přehrát místně.

```powershell
python btc_response.py
python response_check.py
python response_audit.py
python response_account.py
python weekly_replay.py
python strength_report.py
```

### Pětiminutové pohyby bitcoinu

Z [veřejného archivu Binance](https://github.com/binance/binance-public-data) jsme získali [59 měsíčních souborů BTC/USDT](reports/daily/btc-lead/archives.csv) s minutovými svíčkami od ledna 2022 do listopadu 2026. Vedle kontroly SHA-256 jsme ověřili 172 128 agregovaných čtvrthodin. [Dvanáct rozdílů](reports/daily/btc-lead/differences.csv) připadlo na objemy v šesti dnech. Po zahrnutí známých rozdílů na ostatních měnách, výpadků a následujícího dne potřebného pro historii se nové signály nevyhodnocují ve 20 dnech. Původní účet se počítá podle stejných pravidel jako v předešlém testu.

Od 01.05 do 19.30 UTC hledáme první dokončenou pětiminutovku s růstem nebo poklesem BTC alespoň o 0,5 %, 1 % nebo 2 %. Potvrzené varianty vyžadují i dvojnásobný pětiminutový obrat oproti průměru za hodinu před pohybem a přes 55 % obratu v agresivních obchodech ve směru pohybu. Měny ETH, SOL, XRP a DOGE řadíme podle výnosu za tutéž pětiminutovku. První možná reakce v běžném scénáři přichází minutu po signálu. Nákup má limit 250 USDT, prodej probíhá po částech od 5., 30. nebo 210. minuty od vstupu, případně dříve při poklesu o 8 %. Zůstáváme u spotových nákupů bez páky v obou směrech pohybu BTC.

Při běžném plnění nevyšla v součtu po nákladech žádná z 36 variant [po růstu](reports/daily/btc-lead/summary.csv) a dvě z 36 [po poklesu](reports/daily/btc-lead/fall/summary.csv) byly ziskové. Po vynechání tří nejlepších jednotlivých obchodů nezůstala v plusu žádná. Případy se překrývají, nelze sčítat výsledky různých pravidel ani považovat každý test za nezávislý.

Do [denního účtu](reports/daily/btc-lead/fall/combined.csv) jsme zkušebně zařadili první potvrzený pokles o 1 % a výstup po 210 minutách. Při hlavním signálu má přednost původní strategie. Přísnější varianta vyžaduje, aby nejslabší měna klesla více než BTC. Když tuto podmínku první signál nesplní, další pokusy o odraz v tomtéž dni nejsou. Pokud chybí hlavní signál i nákup po poklesu, zůstává původní večerní výběr. Započítáváme dopad obchodů na hotovost a velikost dalších nákupů po stop-lossu. Následující přehled se týká běžného plnění.

| Varianta | Ziskové dny / aktivní | Ročně | Propad | Ročně od 2025 | 1.–18. 12. 2026 |
|---|---:|---:|---:|---:|---:|
| Účet 14 | 999 / 1 785 | 15,87 % | 8,41 % | 9,74 % | −0,49 % |
| Nejslabší měna | 988 / 1 786 | 16,44 % | 8,38 % | 10,34 % | −0,52 % |
| Větší pokles než BTC | 993 / 1 786 | 16,47 % | 8,37 % | 10,19 % | −0,65 % |

Při [kontrole bez náhradního nákupu](reports/daily/btc-lead/fall/control.csv) zůstávají hlavní signály a v příslušných dnech vynecháme večerní nákup. Přísnější varianta tak měla 1 597 aktivních dní a vydělala 16,18 % ročně. Při horším plnění tato kontrola vyšla na 10,095 % ročně, se zařazením odrazu na 10,086 %. Uvedené rozdíly zahrnují i pozdější vliv na výši pozic. [Zpoždění nákupu](reports/daily/btc-lead/fall/delay.csv) mění dobu čekání pouze u nového signálu. [Jednotlivé roky](reports/daily/btc-lead/fall/years.csv) končí listopadem 2026. [Prosincový test](reports/daily/btc-lead/fall/december/summary.csv) má vlastní počáteční hotovost a krátkou historii. Změnu jsme do běžících účtů nezařadili.

Příkazy používají stejné vstupní soubory jako další denní testy. Stažení minutových dat BTC i prosincového rozšíření vyžaduje připojení. Prosincový test se po prvním načtení dá opakovat bez volby `--download`.

```powershell
python minute_spot.py btc
python btc_minute_check.py
python btc_lead.py
python btc_lead.py --fall
python btc_lead_audit.py
python btc_lead_account.py
python btc_lead_account.py --fall
python btc_lead_delay.py
python btc_lead_control.py
python btc_lead_december.py --download
python strength_report.py
```

### Počet otevřených kontraktů po výprodeji

[Přehled obou hranic propadu BTC](reports/strength/index.html#interest) porovnává účet 16 s experimentem na spotovém trhu. Pro každý první kvalifikovaný výprodej dne vybíráme nejslabší z ETH, SOL, XRP a DOGE, pokud klesla více než BTC. Za pět minut musel BTC ztratit alespoň 1 % nebo v druhém samostatném testu 0,5 %, obrat dosáhnout alespoň dvojnásobku obvyklé pětiminutové hodnoty za předchozí hodinu a agresivní prodejci překročit 55 % obratu. Data se mezi testy překrývají.

Z [archivu Binance](https://data.binance.vision/?prefix=data/futures/um/daily/metrics/) bereme pro vybranou měnu počet otevřených kontraktů `sum_open_interest`. Pokles této hodnoty sám o sobě neprokazuje nucené likvidace. Kontrolujeme kontrolní součet SHA-256, měnu, datum a čtyři po sobě jdoucí pětiminutové údaje za 15 minut. Poslední údaj je z první pětiminutové hranice v okamžiku signálu nebo po něm. Na zveřejnění počítáme dalších 5 nebo 10 minut. Skutečné zpoždění archiv neuvádí. Rozhodnutí musí padnout do 19.30 UTC. Filtr vyžaduje pokles počtu kontraktů nejméně o 1 %. Srovnání bez čekání používá pouze údaje staré alespoň 5 minut a směr změny neřeší.

Při běžném plnění od ledna 2022 do konce listopadu 2026 přinesl [přísnější filtr](reports/daily/open-interest/combined-0.01.csv) s čekáním 5 minut ročně 17,16 % proti 16,85 % na účtu 16. Ziskových dnů ubylo z 999 na 992. V [deníku](reports/daily/open-interest/ledger-0.01.csv) připadá z celkového rozdílu 281,15 USDT na 92 nových nákupů jen 41,85 USDT. Dalších 32,33 USDT tvoří změna večerních obchodů a 206,97 USDT změna hlavních obchodů, jejichž velikost ovlivňují zůstatek a dřívější stop-lossy. Při horším plnění nové nákupy ztratily 6,47 USDT. Po [vynechání tří nejpříznivějších dnů](reports/daily/open-interest/sensitivity-0.01.csv) příspěvek nákupů oproti pouhému přeskočení večerního vstupu klesl z +0,244 na −0,015 procentního bodu ročně při běžném plnění. [Mírnější hranice](reports/daily/open-interest/combined-0.005.csv) vedla k 16,75 % ročně. Filtr zatím zůstává mimo běžící virtuální účty.

Po přípravě spotových dat pomocí `btc_lead.py --fall` a referenčního účtu pomocí `prior_size.py` lze test opakovat následujícími příkazy. S uloženými archivy a jejich kontrolními součty lze vynechat přepínač `--download`.

```powershell
foreach ($level in '0.01','0.005') {
    python interest_data.py --level $level --download
    python interest_screen.py --level $level
    python interest_replay.py --level $level
}
python strength_report.py
```

### Potvrzení obratu po propadu BTC

U přísnějšího pravidla po propadu BTC porovnáváme [pět reakcí na stejný výprodej](reports/daily/btc-lead/fall/turn/summary.csv). Ve všech pěti variantách se na takový den ruší dodatečný večerní obchod. Stále platí přednost hlavního signálu. Kontrola vynechá náhradní nákup, druhá možnost nakoupí bez dalšího potvrzení, třetí počká přesně 15 minut. Další dvě varianty potřebují uzavřenou minutu, kdy BTC i vybraná měna společně rostly proti předchozím závěrům. Poslední varianta navíc vyžaduje více než polovinu obratu v agresivních nákupech na obou trzích. Potvrzení se hledá nejvýše 15 minut, nejpozději do 19.30 UTC. Běžné plnění následuje po další minutě čekání. Velikost vychází z obratu známého při potvrzení.

Roční výnos při běžném plnění vyšel bez potvrzení 16,47 %, při čekání 15 minut 16,27 %, při společném růstu 16,44 % a při potvrzení kupujícími 16,36 %. Vynechání náhradního nákupu přineslo 16,18 % ročně při nižší aktivitě. [Po odebrání tří nejlepších dní pro každou změnu](reports/daily/btc-lead/fall/turn/sensitivity.csv) žádná varianta nepřekonala vynechání nákupu. Při [odděleném omezení velikosti po stop-lossu](reports/daily/btc-lead/fall/turn/cooldown.csv) klesl výnos přímého vstupu na 16,31 %. Po ztrátě na DOGE dne 12. 4. 2024 se další den díky společnému omezení nakoupilo za polovinu původního podílu, což zmírnilo další ztrátu. Část rozdílu mezi strategiemi proto pochází z velikosti pozdějších pozic.

Do [kontroly za únor až prosinec 2021](reports/daily/btc-lead/fall/turn/extensions.csv) vstupuje 55 měsíčních souborů z pěti trhů. V 156 960 kontrolovaných čtvrthodinách se našlo [639 rozdílů v jednotlivých polích](reports/daily/btc-lead/fall/turn/2021_differences.csv). Pro dodatečné vstupy jsme vynechali 68 dní včetně neúplných dní a dní potřebných na historii. Původní hlavní strategie zůstala zachována a její výsledek odpovídá dřívějšímu testu. Při [přepočtu výběru a objemů pouze z minutových svíček](reports/daily/btc-lead/fall/turn/minutes.csv) se pro dodatečné vstupy zpracovalo 319 dní v roce 2021. První dostupný den po začátku série nebo přerušení slouží na historii. Výnos při potvrzení kupujícími se v roce 2021 změnil z 13,43 % na 12,43 %. Rozdíly mezi obdobími a mezi způsoby výběru dat omezují spolehlivost závěrů.

Po testech pětiminutových pohybů se kontrola a přepočet velikostí spustí těmito příkazy.

```powershell
python minute_spot.py turn2021
python selloff_replay.py
python selloff_2021.py
python selloff_minutes.py
python selloff_cooldown.py
python prior_drop.py
python prior_size.py
python strength_report.py
```

### Hodinové maximum BTC a počet obchodů na osmi párech

Samostatný experiment nakupuje BTC nejvýše jednou denně po první uzavřené pětiminutovce nad maximem předchozích 60 minut. Varianta s potvrzením vyžaduje současně alespoň pět z osmi párů s vyšším počtem obchodů než v kterémkoli z dvanácti předchozích pětiminutových úseků. Třetí varianta vyžaduje totéž pro obrat v USDT. Každá čeká na první vlastní signál od 01.05 do 20.20 UTC. Porovnání tak zahrnuje i změnu času vstupu.

Simulace investuje nejvýše 1,25 % zůstatku a nejvýše 1 % obratu poslední uzavřené minuty. Nákup a prodej používají první cenu po jedné minutě čekání. Pozici uzavře po 210 minutách nebo po první minutě s minimem alespoň 2 % pod vstupní tržní cenou. Poplatek je 0,1 % a skluz 0,05 % na každé straně. Historická minutová data neukazují skutečnou hloubku knihy. Každé období začíná s 10 000 virtuálními USDT. Týdny počítáme jen při dostupnosti všech sedmi dní UTC.

| Potvrzení | 2022–2024 čistě v USDT | Leden 2025 až listopad 2026 čistě v USDT | Obchody v novějším období | Ziskové týdny v novějším období |
| --- | ---: | ---: | ---: | ---: |
| Bez potvrzení | −379,80 | −249,56 | 699 | 8 z 99 |
| Počet obchodů | −300,25 | −209,15 | 629 | 17 z 99 |
| Obrat v USDT | −283,66 | −201,52 | 542 | 20 z 99 |

U počtu obchodů se BTC v novějším období mezi vstupem a výstupem posunul průměrně o +0,031 % před náklady. Na úhradu nákladů bylo potřeba přibližně +0,30 %. Po zjištění výsledku jsme zkusili vynechat první potvrzený průraz, pokud rozpětí předchozí hodiny bylo pod 1,5 %, bez dalšího pokusu toho dne. Zůstalo 35 obchodů se ztrátou 25,04 USDT ve starším období a 13 se ztrátou 8,46 USDT v novějším. Žádná varianta se do průběžné simulace nezařadila.

Příkaz `python breadth_break.py` vytvoří [souhrn](reports/breadth_break/summary.csv), [deník](reports/breadth_break/trades.csv) a [týdny](reports/breadth_break/weeks.csv). Souhrn obsahuje také samostatné scénáře se skluzem 0,2 % nebo zpožděním tři minuty. Příkaz `python breadth_check.py` znovu určí první signály z minutových dat, ověří vstupy, výstupy a výsledky a spočítá [vliv rozpětí](reports/breadth_break/range.csv).

### Průraz ranního pásma

Test na ETH, SOL, XRP a DOGE určí maximum a minimum z prvních osmi hodin dne UTC. První uzavřená čtvrthodina mezi 08.15 a 19.30 UTC, která překročí maximum nebo se zpod minima vrátí nad něj, spustí čekání na nákup. Při shodě času rozhodne větší procentní překročení hranice. Varianty s potvrzením zároveň vyžadují alespoň dvojnásobek mediánu obratu stejné čtvrthodiny za všech 20 předchozích dní a přes 55 % obratu v agresivních nákupech. Bez úplné historie tento filtr neprojde. Stejně jako u účtu 14 čekáme 15 minut, použijeme nejvýše 2,5 % účtu a zachováme přednost hlavního signálu.

Příkaz `python morning_range.py` porovnává [výstup s cílem 0,6 %](reports/daily/morning/combined.csv) a [prodej do závěru dne UTC](reports/daily/morning/close/combined.csv). Příkaz `python morning_audit.py` ověří peněžní výsledky vůči oběma deníkům a rozloží [hrubý výsledek a náklady](reports/daily/morning/costs.csv). Výsledek bez nákladů zachovává modelované množství i ceny plnění před poplatky a skluzem. Slouží k rozboru jednotlivých vstupů. Celkový výsledek strategie při jiné ceně obchodování by vyžadoval nový přepočet velikostí nákupů. Přehled se aktualizuje příkazem `python strength_report.py`.

V období od ledna 2022 do listopadu 2026 bylo při běžném plnění ztrátových všech osm skupin dodatečných vstupů. U samotného průrazu s cílem přibylo proti účtu 14 celkem 30 ziskových dní, ale výnos celého účtu klesl na 15,60 % ročně. U návratu s potvrzením vyšlo 15,88 % ročně. Po vynechání tří nejpříznivějších dní i při horším plnění tato malá výhoda zmizela. Do průběžného obchodování jsme změnu nezařadili.

### Průběžné měření převahy v knize

Proces `basket.py` využívá od 19. 12. 2026 již načítané snímky bez dalších požadavků na burzu. V prvních 120 sekundách čtvrthodiny zachytí první čerstvý snímek každé měny. Kupující převažují, pokud nákupní strana představuje alespoň 60 % viditelného objemu v USDT do 0,10 % od středové ceny a agresivní nákupy přesáhly polovinu obratu v předchozí čtvrthodině. Pro prodávající platí zrcadlová podmínka. Sledujeme i ostatní případy.

Novější snímek po 30 až 120 sekundách slouží k odhadu nákupu do 250 USDT se stejnou kontrolou likvidity jako virtuální účty. Výstup vyžaduje novou knihu 15, 60 nebo 210 minut po nákupu s tolerancí dvou minut. Používají se pouze okna v rámci jednoho dne UTC. Neprovedený vstup, nedostatečná hloubka pro výstup a výpadky se vykazují odděleně. Průměr představuje prostý průměr výnosů z provedených dvojic nákup a prodej po nákladech, výpadky mohou výsledek zkreslit. Pozorování se překrývají a nezapočítávají se do zůstatků účtů. [Výpis za nejvýše 30 kalendářních dní](reports/reversal/depth-study.csv) uvádí časy v milisekundách od začátku unixové epochy, intervaly v minutách a výnosy desetinným číslem.

Příkaz `python depth_pairs.py` vytvoří [srovnání měn ve stejnou dobu](reports/reversal/depth-pairs.csv). Zahrne jen případy, kdy se pro všech osm měn shoduje čas pozorování, nákupu i úplného prodeje. Od průměru měn se signálem odečte průměr ostatních měn. Každé časové okno má při výpočtu průměrného rozdílu stejnou váhu. Výsledek se týká jen oken s dostatečnou likviditou na všech osmi trzích.

[Odrazy po poklesu](reports/reversal/depth-context.csv) se obnovují v průběžné simulaci. Ve sloupci `slot_utc` je čas druhého pozorování před simulovaným nákupem. Při prvním pozorování o čtvrthodinu dříve vybereme z ETH, SOL, XRP a DOGE nejslabší měnu za čtyři hodiny, pokud klesla. Druhé pozorování určuje skupinu podle hloubky knihy a objemu uskutečněných obchodů. Sloupec `difference` udává čistý výnos vybrané měny po odečtení průměru zbylých tří. Koš osmi měn má v každém okně jediný výsledek se stejnou vahou všech měn.

Samostatná skupina `shock` sleduje i BTC. Vyžaduje obrat alespoň 2× nad základním průměrem 96 předchozích čtvrthodin a pokles alespoň 8 % za hodinu, 10 % za čtyři hodiny nebo zaostání o 4 procentní body za hodinovým průměrem osmi měn. Stačí jedna cenová podmínka. Největší pokles v poměru k příslušné hranici porovnáme s ostatními čtyřmi měnami. Sledujeme všechny vyhovující okamžiky od 00.15 do 22.30 UTC. Měření nepoužívá pozvolné prodeje ani stop-loss virtuálních účtů.

V každé skupině a délce držení započteme jen první dostupné okno a další až po uplynutí doby držení plus šest minut na zpoždění snímků (`separate=1`). Interval rezervujeme i při neúplném prodeji. Úplně chybějící snímky nevytvářejí řádky. Vyžadujeme shodné časy pozorování, nákupu a prodeje všech osmi měn. Řádky různých skupin se mohou překrývat. Ani časově oddělená pozorování nezaručují statistickou nezávislost. Přehled zahrnuje i dříve uložená měření z doby před zavedením tohoto rozdělení.

Zvlášť jsme pomocí `python depth_preview.py` ověřili výpočet na 529 starších snímcích do 19. 12. 2026 08.09 UTC. [Uložený odhad](reports/daily/book-preview/summary.csv) používá celou hloubku za nejlepší cenu, protože v původní historii chybějí jednotlivé cenové hladiny. Tento optimistický odhad se nepřepisuje. Po 15 minutách skončilo v plusu 5 z 21 měření s převahou kupujících. V [16 společných oknech](reports/daily/book-preview/depth-pairs.csv) dosáhly tyto měny průměrně −0,188 % oproti −0,219 % u ostatních. Rozdíl 0,031 procentního bodu v tak malém vzorku nedokládá ziskovost signálu.

Příkaz `python depth_audit.py` zkontroluje [otevřená a dokončená měření](reports/reversal/depth-audit.csv) proti uloženým údajům z knihy. Ověřuje čas, pořadí snímků u uzavřených měření, podíly objemů, nákupní limit a cenu vůči nejlepší dostupné nabídce na každé straně. Kladné hodnoty ve sloupcích s dopadem nákupu a prodeje udávají zhoršení ceny v bazických bodech. Bez jednotlivých cenových hladin nelze zpětně přesně přehrát celé plnění. Export se obnovuje ručním spuštěním skriptu.

## Načasování prodeje a likvidita

Od 19. 12. 2026 v 00.33 UTC sleduje desátý virtuální účet Prodej s předstihem stejné nabídky jako devátý účet Shoda 2 a 7 dní. Liší se pouze u odrazů. Devátý účet začíná s prodejem 9 až 30 minut před limitem podle odhadu kapacity. Desátý účet začíná vždy 30 minut před limitem. Oba se při stop-lossu snaží ihned prodat vše dostupné.

Starší minutové testy devátého účtu používaly pevný začátek 30 minut před limitem a pět dílčích prodejů bez dodatečného omezení požadavku předchozím obratem. Výsledky níže používají pro výpočet času a velikosti požadavku stejnou funkci `staging.tranche` jako běžící simulátor. K dispozici je 1 074 různých minutových úseků z ledna 2022 až listopadu 2026. **Historická kniha objednávek chybí.** Kapacitu pro rozhodnutí odhadujeme z obratu poslední uzavřené čtvrthodiny a poslední známé ceny. Pro samotné plnění používáme minutový objem a objemově váženou cenu. Všechny výsledky jsou simulace po nákladech.

| Původních osm párů | Roční výnos | Max. propad | Nedoprodané pozice při limitu |
| --- | ---: | ---: | ---: |
| Devátý účet, běžné podmínky | 14,65 % | 9,13 % | 0 |
| Desátý účet, běžné podmínky | 14,63 % | 9,13 % | 0 |
| Devátý účet, horší plnění a odpis zbytku | 8,70 % | 11,98 % | 2 |
| Desátý účet, horší plnění a odpis zbytku | 9,44 % | 9,94 % | 0 |
| Devátý účet, horší plnění a další pokusy o prodej | 9,43 % | 11,62 % | 2 |
| Desátý účet, horší plnění a další pokusy o prodej | 9,44 % | 9,94 % | 0 |

Při běžném plnění dovolujeme 2 % minutového objemu a skluz 0,05 %, při zhoršeném 0,5 % objemu a skluz 0,20 %. Poplatek činí vždy 0,10 % na každé straně. Při striktním limitu se zbytek odepíše. Druhý scénář zkouší prodat i v minutě limitu a následujících 14 minutách, nejdéle do dostupné minuty 23.45 UTC včetně. Ve skutečné virtuální simulaci se zbytek převádí do dalších snímků knihy až do prodeje. U ADA a LINK dne 7. 6. 2024 se podařilo v minutové simulaci doprodat obě pozice ve 22.32 UTC při limitu 22.30. Odpis proto výrazně nadsazoval výhodu dřívějšího prodeje. Na osmi méně likvidních párech při horším plnění zůstaly k termínu neprodané části 20 pozic oproti dvěma. Po dalších pokusech oba přístupy na této skupině prodělávaly.

[Výsledky](reports/staging/summary.csv) · [Jednotlivé roky](reports/staging/years.csv) · [Opakování prodejů](reports/staging/retry.csv) · [Opožděné prodeje](reports/staging/late.csv)

Po přípravě podkladů pro měsíční výběr a samostatnou skupinu osmi párů spustíte kontrolu příkazy `python staging_replay.py` a `python staging_retry.py`. První skript ověřuje i shodu původního výpočtu se staršími výsledky pro všechny tři koše.

## Velikost nákupu podle kolísání ceny

V [historickém srovnání](reports/volatility/summary.csv) zůstávají stejné vstupy, 30 minut na výstup, snížení po stop-lossu a limity podle likvidity. Mění se pouze plánovaná velikost růstových obchodů. Zvýšení o polovinu má strop 35 % na pár a 60 % děleno počtem kandidátů. Žádné vypůjčené peníze. Poměr kolísání porovnává kvadratický průměr čtvrthodinových logaritmických výnosů za posledních sedm dní s předchozími 21 dny. Používají se pouze uzavřené svíčky před půlnocí UTC. Pokud okno není úplné, pravidla podle kolísání velikost nemění.

| Leden 2022 až listopad 2026 | Ročně | Max. propad | Ročně při horším plnění | Ročně při horším plnění bez listopadu 2024 |
| --- | ---: | ---: | ---: | ---: |
| Pevný koš, účet Prodej s předstihem | 14,63 % | 9,13 % | 9,44 % | 4,63 % |
| Pevný koš, větší nákup při zvýšeném kolísání | 15,96 % | 11,24 % | 10,04 % | 3,99 % |
| Měsíční výběr při růstu, původní velikost | 14,74 % | 8,41 % | 10,11 % | 6,18 % |
| Měsíční výběr při růstu, větší nákup při zvýšeném kolísání | 16,18 % | 10,10 % | 10,74 % | 5,80 % |
| Měsíční výběr při růstu, vždy větší růstový nákup | 16,20 % | 10,10 % | 10,53 % | 5,65 % |

Měsíční výběr v této tabulce řadí 32 párů podle mediánu počtu obchodů za čtvrthodinu. Při odrazech se používá původních osm párů. Při vynechání listopadu 2024 zůstává kapitál tento měsíc v hotovosti. Následující obchody znovu počítají velikost a historii stop-lossů. V [kontrole citlivosti](reports/volatility/paired.csv) se rozdíl mezi 16,20 % a 14,74 % po odebrání tří nejpříznivějších dní 10. až 12. listopadu 2024 zmenšil na 0,19 procentního bodu. Při zhoršeném plnění a vynechání celého měsíce měly větší nákupy nižší výnos i vyšší propad než původní velikost.

Na [starších datech](reports/volatility/checks.csv) se pevný koš pro roky 2019 a 2020 skládá z tehdy dostupné osmičky. Při horším plnění vydělala základní velikost od února do prosince 2021 celkem 32,04 % a zvýšení při silnějším kolísání 38,63 %. V letech 2019 až 2020 obě varianty ztrácely ročně 2,52 % a 2,59 %. Dřívější období už byla použita během vývoje. Žádný z těchto výpočtů není nezávislým důkazem budoucí ziskovosti. Na běžících účtech zůstává původní velikost.

Po testech načasování lze spustit `python volatility_size.py` a `python volatility_check.py`. Druhý příkaz vyžaduje také archivní podklady pro roky 2019 až 2021 a dřívější výsledky výběru podle dvou a sedmi dnů. [Záznam vstupních vah](reports/volatility/decisions.csv) obsahuje plánované hodnoty před uplatněním omezení po stop-lossu a skutečnou simulací plnění.

## Měsíční výběr z 32 párů

V [simulaci výběru měn](reports/rotation/summary.csv) robot posuzuje vždy posledních 30 uzavřených dnů UTC před začátkem měsíce. Pro každý pár počítá medián denního obratu, spodní kvartil čtvrthodinového obratu, medián počtu obchodů za čtvrthodinu a podíl celkového obratu k součtu relativních rozpětí svíček. Poslední ukazatel je pouze odhad vztahu objemu a cenového rozpětí. Kombinované pravidlo sčítá pořadí podle posledních tří ukazatelů. Mírnější obměna ponechá měnu v koši, dokud je v první dvanáctce kombinovaného pořadí, a doplní volná místa. Neúplné dny se vynechávají pro všechny měny. Výběr vyžaduje alespoň 27 úplných dní.

[Zvolených osm měn](reports/rotation/selection.csv) se používá celý následující měsíc. Každá měna si ponechá svou historii včetně přechodu mezi měsíci. Při výpočtu velikostí a plnění platí stejná pravidla jako u devátého účtu. Obměnou koše nevzniká nákup, protože účty přes noc nedrží pozice. Ověření zahrnuje 721 odlišných minutových úseků, dvě původní kontrolní strategie a [rozklad výsledku podle signálů](reports/rotation/attribution.csv).

| Výběr osmi měn, leden 2022 až listopad 2026 | Ročně | Max. propad | Ročně při horším plnění |
| --- | ---: | ---: | ---: |
| Původní pevný koš | 14,62 % | 9,13 % | 9,44 % |
| Denní obrat | 13,00 % | 8,89 % | 7,65 % |
| Spodní kvartil obratu | 13,46 % | 8,89 % | 8,54 % |
| Počet obchodů | 14,03 % | 8,48 % | 9,77 % |
| Obrat vůči cenovému rozpětí | 11,54 % | 10,29 % | 8,13 % |
| Kombinované pořadí | 13,94 % | 8,89 % | 9,13 % |
| Mírnější obměna | 12,21 % | 9,66 % | 7,89 % |
| Pevný koš při růstu, počet obchodů při odrazech | 13,90 % | 9,13 % | 9,10 % |
| Pevný koš při odrazech, počet obchodů při růstu | 14,74 % | 8,42 % | 10,11 % |

Poslední dvě kombinace vznikly po prohlédnutí prvních výsledků. Společný režim trhu určuje BTC o půlnoci. Varianta `fixed_reversal` používá původní koš při odrazech a osmičku podle počtu obchodů při růstu. Při [samostatných ročních startech](reports/rotation/rolling.csv) skončilo při běžném plnění všech 48 období v plusu stejně jako u původního účtu. Nejhorší rok vydělal 4,26 % oproti 1,34 % původní verze. Při horším plnění zůstalo v plusu 45 oproti 39 obdobím. Nejhorší rok tehdy ztratil 2,32 % oproti 6,17 %. Okna se překrývají. Po [odebrání tří nejpříznivějších dnů](reports/rotation/paired.csv) změna zaostala o 1,35 procentního bodu ročně. Výsledky slouží k vývoji, běžící účty zůstávají na původním koši.

[Pořadí na prosinec 2026](reports/rotation/next.csv) využívá pouze listopad. Prosincové výnosy test neobsahuje. Pro reprodukci ze stažených archivů všech 32 párů a výsledků obou kontrolních košů slouží následující příkazy.

```powershell
python rotation_data.py
python rotation_run.py --download
python rotation_windows.py
python rotation_audit.py
```

## Odraz po společném výprodeji

Signál vyžaduje hodinový pokles alespoň šesti z osmi měn o 2 % nebo 3 % a u alespoň čtyř měn čtvrthodinový obrat nejméně třikrát vyšší než průměr předchozích 96 čtvrthodin. Sledujeme obrat v USDT. Obchodovat lze ETH a SOL (`dev`), XRP a DOGE (`check`) nebo všechny čtyři (`all`). Dny s růstovými kandidáty vybranými o půlnoci jsou rezervované pro původní strategii. U ostatních dnů má přednost dřívější vstup. Při shodě času má přednost původní strategie. Vstupy zpracovává stejná minutová simulace včetně nákladů a snížení pozic po stop-lossu jako u osmého účtu.

V [prvním testu](reports/selloff/summary.csv) se po další uzavřené čtvrthodině kupuje nejrychleji rostoucí měna (`fast`), nejpomaleji rostoucí (`slow`), nejrychlejší s převahou agresivních nákupů (`buyers`) nebo všechny s kladnou změnou (`both`). Částka na pár je nejvýše 20 % kapitálu, součet nejvýše 60 %. V [druhém testu](reports/selloff/second/summary.csv) po prvním výprodeji dne sledujeme následujících 60 minut. Kupuje se první měna, která na uzavřené minutě ztratí další 3 % proti závěru výprodejové čtvrthodiny (`fall`), případně se ještě čeká na zotavení o 1 % od nejnižšího minutového závěru (`rebound`). Shodu řeší pořadí ETH, SOL, XRP, DOGE. Po 22.59 UTC nové vstupy nevznikají.

Ve [variantě s rezervou](reports/selloff/second/reserve/summary.csv) se pro druhou vlnu používá nejvýše 10 % kapitálu. Pokud už je známý původní signál čekající na vstup, nový nákup se vynechá. Pozdější původní signály se mohou uplatnit u ostatních měn s celkovým limitem 50 % ranního zůstatku. Rezerva se během dne neuvolňuje ani po uzavření první pozice. Simulace započítává oba vstupy do jediné minutové křivky účtu.

| Varianta na hlavním koši | Výnos ročně | Max. propad | Výnos ročně od ledna 2025 |
| --- | ---: | ---: | ---: |
| Osmý účet bez změny | 14,32 % | 9,62 % | 11,34 % |
| Další propad po poklesu trhu o 2 %, s rezervou | 14,59 % | 9,69 % | 10,86 % |
| Totéž s potvrzením zotavení | 14,60 % | 9,83 % | 10,79 % |

První dva sloupce výsledků pokrývají leden 2022 až listopad 2026. Poslední sloupec vychází ze samostatného startu v lednu 2025. U varianty se zotavením bylo 28 signálních dnů, z toho 23 nových a pět dnů, kdy stejný den vydala signál i původní strategie. [Vynechání tří nejpříznivějších dnů](reports/selloff/second/reserve/paired.csv) změnilo náskok 0,29 procentního bodu ročně na ztrátu 0,20 bodu. Historie sloužila k vývoji a tato pravidla zůstávají mimo běžící účty.

Po přípravě dat pro osmý účet a minutových archivů pro čtyři uvedené měny lze test zopakovat v tomto pořadí.

```powershell
python selloff.py
python washout.py
python selloff_reserve.py
```

## Nákup po průrazu maxima

V [prvním testu](reports/breakout/main/summary.csv) porovnáváme průrazy maxim z posledních 24 hodin a sedmi dnů na čtvrthodinových svíčkách. Růstová svíčka musí zavřít o více než 0,25 % nad předchozím maximem. Obrat musí dosáhnout alespoň čtyřnásobku průměru posledních 96 předchozích svíček a podíl agresivních nákupů musí překročit 55 %. Následující svíčka musí opět uzavřít nad původním maximem. Varianta se širším potvrzením vyžaduje průraz a druhý závěr nad maximem alespoň u tří z osmi párů. Podmínky obratu platí pro nakupované páry. Půlnoční výběr růstových pozic má přednost. Jinak rozhoduje dřívější vstup, při shodě času má přednost odraz. V tomto testu vycházíme z účtu Růst a odrazy a scénář `thin` zvyšuje pouze skluz.

Do [minutového testu](reports/breakout/main/minute.csv) postoupil týdenní průraz se širším potvrzením. Od ledna 2022 do konce listopadu 2026 přidal k účtu Velikost podle RSI 59 dnů se 126 nákupy. Každý nový nákup může využít nejvýše 20 % kapitálu, celý souběžný vstup nejvýše 60 %. Používají se také původní limity likvidity.

| Varianta | Složený roční výnos | Max. propad | Roční výnos při horším plnění |
| --- | ---: | ---: | ---: |
| Velikost podle RSI | 14,14 % | 11,88 % | 8,32 % |
| Navíc týdenní průrazy | 14,18 % | 12,18 % | 6,99 % |

Horší plnění zde snižuje dostupný podíl minutového objemu z 2 % na 0,5 % a zvyšuje skluz z 0,05 % na 0,20 % na každé straně. Při běžném plnění po [vynechání tří dnů nejvíce zvýhodňujících změnu](reports/breakout/main/paired.csv) zaostala nová varianta o 0,77 procentního bodu ročně. Průrazy zůstávají výzkumným pokusem. Oba testy využívají stejnou historii.

Po přípravě dat pro účty Růst a odrazy a Velikost podle RSI a spuštění `recovery.py` lze testy zopakovat příkazy `python breakout.py` a `python breakout_minute.py --download`. Po stažení chybějících minut lze přepínač vynechat.

## Bot a držení bitcoinu

[Graf a roční srovnání](reports/bitcoin/index.html) a [data CSV](reports/bitcoin/annual.csv) ukazují původní koš, dvě rizikovější výzkumné varianty a nákup BTC/USDT na začátku každého vybraného období s prodejem na konci. Zdroj tvoří [archivy Binance](https://github.com/binance/binance-public-data) a [veřejné svíčky](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints). U BTC se používá první otevírací a poslední uzavírací cena. Pro srovnání propadů se všechny účty oceňují na závěrech čtvrthodin. U BTC se v mezeře 24. března 2023 hodnota nepozoruje. Během mezery by skutečný propad mohl být vyšší.

Výnos bota se pro každé období odvozuje poměrem hodnot průběžného historického účtu. Nevkládá se znovu kapitál každý rok. Příkaz `python benchmark.py --refresh` po vytvoření minutových testů doplní čerstvé svíčky od prosince 2026. Pokud v tomto prodloužení zjistí další signály, vyžádá si rozšíření historických deníků a zastaví přepočet. Bez přepínače se použije uložená sada dat.

## Odrazy na osmi párech

Na účtu se sledují BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE vůči USDT. Rozhodnutí vycházejí ze synchronizovaných uzavřených svíček po 15 minutách. Pro vstup musí cena klesnout o alespoň 8 % za hodinu nebo 10 % za čtyři hodiny. Po signálu bot čeká jednu celou svíčku a nakoupí na začátku následující. Denně využije pouze první takovou událost. Při souběhu rozdělí peníze rovnoměrně mezi zasažené měny, nejvýše 20 % kapitálu do každé a 60 % celkem. Obchodní den se řídí UTC.

Stop je 8 % pod otevírací cenou, teoretická ztráta při současném zásahu na všech párech tak dosahuje 4,8 % účtu plus náklady. Při skoku pod stop může být vyšší. Po čtyřech hodinách bot pozice prodá. Od 23:00 UTC neotvírá nové a ve 23:45 UTC prodá zbytek. Poplatek 0,10 % a skluz 0,05 % na každé straně jsou modelové předpoklady. Přesná plnění, hloubku trhu a skutečné náklady ze svíček neznáme.

První signál smí vzniknout až ze svíčky začínající po spuštění. Účet se po výpadku dopočítává z uložených dat. V [deníku](reports/reversal/paper.csv) poslední sloupec uvádí čas, kdy simulace před vstupem zaevidovala signál. Hodnota `replay` znamená, že se signál před vstupem nezaznamenal. Databáze je v `data/reversal-v2.sqlite3`. Při změnách pravidel měňte i verzi a uchovejte předchozí výsledky.

### Virtuální účty podle objemu a knihy objednávek

Proces `basket.py` provozuje souběžně cenový účet a 22 simulací na stejných nabídkách. [Přehled](reports/reversal/paper.html) ukazuje v horních kartách cenový účet. Další účty najdete v oddílu Objem a kniha objednávek společně se [snímky trhu](reports/reversal/depth.csv).

Pokud minimum čtvrthodiny s nákupem dosáhne stop-lossu, simulace ověří [sekundové ceny po vstupu](reports/reversal/entry-checks.csv). Pro stejnou měnu a čtvrthodinu sdílí účty dotaz na veřejné svíčky Binance. Kontrola zahrne pouze celé uzavřené sekundy s obchodem od sekundy následující po nákupu. Při zvýšení stop-lossu po dokoupení platí vyšší hranice až od další sekundy. Krátký pokles ve stejné sekundě jako nákup tak může uniknout. Potvrzený pokles spustí pokus o prodej podle nově načtené knihy. Platí to i po výpadku, pokud je pozice stále otevřená. Zpětný prodej za historickou cenu se nezapisuje.

Při neúplných sekundových datech se kontrola označí jako `unverified`, zruší se případné dokoupení a při dalším snímku otevřené pozice se kontrola může zopakovat. Aktuální nabídky kupujících a časový limit pozice fungují dál. Každý účet vyžaduje rostoucí čas pozorování i pořadová čísla knih. Počet kontrol může být vyšší než počet nákupů.

| Účet a deník | Pravidla |
| --- | --- |
| [Kniha](reports/reversal/depth-trades.csv) | Cenový signál a omezení likvidity uvedená níže. |
| [Obrat 4×](reports/reversal/flow-trades.csv) | První cenový signál dne, při kterém obrat v USDT dosáhl alespoň čtyřnásobku průměru předchozích 96 čtvrthodin. Svíčka se signálem se do průměru nepočítá. |
| [4× a postupný výstup](reports/reversal/staged-trades.csv) | Stejný vstup jako u Obratu 4×. Prodej začne 9 až 30 minut před termínem podle posledního obratu a viditelných nabídek. Pět postupných částí, při nízké likviditě i více. Stop nebo poslední dvě minuty mají přednost a prodává se dostupné množství. |
| [Koš a rezerva](reports/reversal/reserve-trades.csv) | Stejný objemový filtr a postupný výstup. Vedle cenového poklesu stačí také zaostání o 4 procentní body za prostým průměrem hodinových změn všech osmi párů včetně daného páru. Při signálu se uloží dodatečný limit nákupu ve výši 1 % dolního kvartilu obratu předchozích 96 čtvrthodin. |
| [Růst a odrazy](reports/reversal/switch-trades.csv) | Pokud BTC přidal přes 5 % za 7 dní a přes 10 % za 30 dní, účet zkusí v 00.15 UTC koupit nejvýše dvě měny s nejsilnějším kladným týdenním růstem. Začne prodávat ve 23.15 UTC a stop 8 % zůstává v platnosti. Bez růstového signálu používá pravidla účtu Koš a rezerva. |
| [Růst s vyšším obratem](reports/reversal/confirmed-trades.csv) | Z týchž dvou kandidátů se připustí pouze měny, jejichž včerejší obrat v USDT překonal medián sedmi předchozích dní. Pokud neprojde žádná, účet vyhledává odrazy. |
| [Velikost podle RSI](reports/reversal/rsi-trades.csv) | Stejné příležitosti jako u Růstu a odrazů. RSI z uzavřené svíčky při signálu určuje limit 10 až 35 % na pár. |
| [Menší nákup po stop-lossu](reports/reversal/cooldown-trades.csv) | Limit podle RSI se na sedm dní po stop-lossu u stejné měny sníží na polovinu. |
| [Shoda 2 a 7 dní](reports/reversal/focus-trades.csv) | Zvýší podíl měny, která je v první dvojici za dva i sedm dní. Omezení po stop-lossu zůstává v platnosti. |
| [Prodej s předstihem](reports/reversal/early-trades.csv) | Stejné signály a limity jako u Shody 2 a 7 dní. Začíná prodávat 30 minut před koncem také u odrazů. Stop-loss má přednost. |
| [Síla růstu BTC](reports/reversal/strength-trades.csv) | Oproti Prodeji s předstihem požaduje, aby týdenní i měsíční růst BTC překonal také obvyklé kolísání ceny. Při slabším růstu sleduje signály odrazu. |
| [Doplnění nákupu](reports/reversal/retry-trades.csv) | Signály a rozpočet účtu Síla růstu BTC. Druhá minuta umožňuje jediný další pokus při částečném nákupu z první minuty. |
| [Denní obchod](reports/reversal/daily-trades.csv) | Původní signály účtu Síla růstu BTC doplňuje večerní výběr. [Výsledky uzavřených dnů](reports/reversal/daily-results.csv) se ukládají samostatně. |
| [Denní obchod s předností](reports/reversal/priority-trades.csv) | Po večerním vstupu může uvolnit prostředky pro původní signál. [Výsledek dne](reports/reversal/priority-results.csv) zahrnuje oba vstupy. |
| [Denní obchod s doplněním](reports/reversal/daily-retry-trades.csv) | Kopíruje pravidla účtu 14 a u hlavních signálů zkouší doplnit částečné nákupy. [Výsledek dne](reports/reversal/daily-retry-results.csv) zahrnuje všechny části. |
| [Menší večerní nákup](reports/reversal/small-evening-trades.csv) | Oproti účtu 14 omezuje dodatečný večerní nákup na 1,25 % účtu. [Výsledky](reports/reversal/small-evening-results.csv) vykazují příspěvky obou typů obchodů. |
| [Rychlý výběr zisku](reports/reversal/quick-profit-trades.csv) | Účet 17 podle účtu 16 s prodejem večerní pozice najednou při dostatečné likviditě na cílové ceně. [Denní výsledky](reports/reversal/quick-profit-results.csv) a [společné vstupy](reports/reversal/quick-profit-pairs.csv). |

- Z [veřejných svíček Binance](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) se bere obrat v USDT a podíl obratu připadající na nákupy, které přijaly nabídku prodejce. Podíl nákupů a počet obchodů se jen zaznamenávají.
- Přibližně jednou za minutu se načte [100 úrovní knihy](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#order-book) z každé strany. Při spreadu nad 0,08 % se vstup vynechá. Nákup se zmenší nejvýše na 2 % průměrného minutového obratu poslední uzavřené čtvrthodiny a na 10 % objemu slabší strany knihy v pásmu 0,10 % od středové ceny. Pod 10 USDT se vynechá. Jde o předpoklady simulace.
- Nákup čerpá postupně nabídky prodejců a prodej nabídky kupujících. Odhad zahrnuje poplatek a navíc 0,05 % na každé straně jako rezervu na prodlevu. Při nedostatku nabídek pro prodej zůstává zbytek k dalšímu snímku. Snímky nejsou nepřetržitý tok dat. Během výpadku může být výstup opožděný i přes půlnoc a během první svíčky se stop kontroluje na pozorovaných nákupních nabídkách.
- Účet knihy vyžaduje signál pozorovaný před plánovaným vstupem a čerstvá data do dvou minut od něj. Zmeškané vstupy nedopočítává. SQLite uchovává souhrny snímků za 30 dní a u rozhodnutí také konkrétní úrovně knihy. Účet podle knihy **nemá historický výsledek**. Současný snímek nelze použít jako náhradu historických objednávek.

Od 18. 12. 2026 ve 20.56 UTC se měří aktuální a maximální propad původních čtyř účtů podle knihy. Účet Růst a odrazy přibyl ve 21.06 UTC. Každý snímek se uloží do `paper_equity`. Ocenění otevřených pozic vychází z dostupných nákupních nabídek po odečtení už prodaného množství, skluzu a poplatku. Při nedostatku nabídek se hodnota označí za neznámou a předchozí maximum se zachová. Měření samo nemění obchodní pravidla.

### Porovnání výnosu a rizika

[Interaktivní graf a tabulka](reports/walkforward/index.html) a [souhrn CSV](reports/walkforward/comparison.csv) srovnávají osm variant ve dvou koších od ledna 2022 do konce listopadu 2026. Vstupy i výstupy se přehrávají po minutách. Nákup začíná s minutovým zpožděním v pěti částech. Objemová omezení se uplatňují podle skutečného objemu každé minuty. Velikost požadavku odpovídá podílu účtu ze čtvrthodinového deníku. Graf ukazuje denní zůstatky. Max. propad vychází z minutových závěrečných cen po započtení odhadovaných nákladů na prodej. Uvnitř minuty může být větší.

| Varianta | Ročně na původním koši | Propad | Ročně na druhém koši | Propad |
| --- | ---: | ---: | ---: | ---: |
| Obrat 4×, výstup podle obratu | 6,82 % | 6,95 % | 2,35 % | 6,62 % |
| Koš a rezerva, výstup podle obratu | 7,10 % | 6,42 % | 3,19 % | 4,10 % |
| Limit 50 % na pár a 95 % celkem, výstup 30 minut před koncem | 12,25 % | 12,18 % | 4,03 % | 7,87 % |
| Stejný výstup s limitem 95 % na jediný pár | 13,80 % | 19,02 % | 4,19 % | 13,15 % |

Tabulka předpokládá účast do 2 % minutového objemu, skluz 0,05 % a poplatek 0,10 % na každé straně. Při účasti do 0,5 % a skluzu 0,20 % vzrostl propad poslední varianty na původním koši na 20,52 %. Varianta s limitem 50 % na druhém koši bez tří nejlepších dnů za celé období ztratila 0,56 % i v běžném scénáři. Vyšší limity zůstávají výzkumné. Prvních šest simulací s knihou má nejvýše 20 % kapitálu na pár. Účet podle RSI má až 35 %. Pro všechny platí 60 % celkem. Oba koše i období už posloužily k výběru pravidel, skutečnou ziskovost na nových datech teprve měříme.

### Měsíční trénink

`walkforward.py` porovnává jednoduchá pravidla a lineární regresi s penalizací velikosti koeficientů. Po úvodním roce 2021 se každý měsíc učí ze všech dřívějších dokončených dnů zvlášť pro každý koš. Při tréninku má každý den s kandidáty stejnou souhrnnou váhu. Model používá vývoj cen včetně změny vůči koši, polohu závěru svíčky, obrat a podíl agresivních nákupů. Cílem je výnos po nákladech do čtyř hodin včetně stopu a denní uzávěrky, při učení omezený na ±8 %. Vstup nastane při odhadu alespoň 1 %. V [původním koši](reports/walkforward/main/summary.csv) vyšel model ridge na 1,28 % ročně a v [druhém koši](reports/walkforward/control/summary.csv) na 1,90 %. Tyto čtvrthodinové testy zahrnují také kombinace signálů, další zpoždění a dvojnásobné náklady. Model se v běžících účtech nepoužívá.

### Kontrola obratu a dostupnosti objemu

Tabulka ukazuje celkové výsledky simulace s limitem velikosti pozice podle předchozího obratu. „Bez filtru“ používá samotný cenový signál. „Obrat 4×“ vyžaduje prudký nárůst obratu. Sloupec „Dřívější prodej“ přehrává tytéž signály s minutovým zpožděním, postupným nákupem i prodejem za průměrné ceny vážené objemem a limitem 2 % objemu každé minuty. Poslední sloupec vynechává tři nejlepší obchodní dny z tohoto minutového testu.

| Trhy a období | Bez filtru | Obrat 4× | Dřívější prodej | Bez 3 nejsilnějších dnů |
| --- | ---: | ---: | ---: | ---: |
| [Vývoj 2022–2024](reports/flow/research/execution.csv) | +22,48 % | +22,04 % | +16,80 % | +7,02 % |
| [Původní koš 2025 až listopad 2026](reports/flow/recent/execution.csv) | +18,45 % | +19,67 % | +18,40 % | −0,29 % |
| [Původní koš 2021](reports/flow/earlier/execution.csv) | +42,18 % | +28,14 % | +13,96 % | +1,47 % |
| [Další koš 2022 až listopad 2026](reports/flow/control/execution.csv) | +10,43 % | +23,36 % | +12,08 % | −1,46 % |
| [Další koš 2021](reports/flow/new/execution.csv) | +11,31 % | +24,77 % | +20,05 % | +2,66 % |

Pouze kombinace druhého koše a roku 2021 byla při výběru objemového filtru dosud nepoužitá. Dřívější prodej jsme navrhli až po kontrole všech pěti období. Minutové testy používají poměry kapitálu z deníku a uzavření začíná podle průměrného objemu až deseti předchozích minut. Každý zbytek neprodaný včas je v zátěžovém testu oceněn nulou. To je přísný modelový postih, skutečnou hodnotu zbylých pozic nelze tímto testem určit. Na druhém koši v letech 2022 až listopadu 2026 zůstal při pevném pětiminutovém prodeji zbytek ve 29 obchodech ze 110, při dřívějším prodeji v jednom. Při ještě přísnějším limitu 0,5 % objemu a skluzu 0,2 % vyšel dřívější prodej na −8,82 %. Živá simulace používá konkrétní snímky knihy a postupně jen prodává. Výsledky minutového testu proto nelze připsat živým účtům.

### Výsledky cenové strategie po nákladech

| Období | Využití dat | Celkem | Max. propad | Bez 3 nejsilnějších dnů | Dvojnásobné náklady | Obchody |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [2022 až listopad 2026](reports/reversal/research/summary.csv) | Vývoj | +45,09 % | 6,56 % | +16,80 % | +35,35 % | 137 |
| [2021](reports/reversal/earlier/summary.csv) | Starší rok mimo vývoj | +41,65 % | 12,78 % | +4,49 % | +32,86 % | 113 |
| [2022 až listopad 2026](reports/reversal/control/summary.csv) | Jiné měny | +8,94 % | 6,73 % | −1,83 % | +1,73 % | 153 |

Každý řádek začíná samostatně. Jde o výnos za celé období. Propad je počítaný z hodnoty účtu po nákladech na konci 15minutových svíček. Vývojový test zahrnuje jen 74 aktivních dnů za téměř pět let. Výsledek bez tří nejlepších dnů vynechá tři nejvyšší denní výnosy a zbytek znovu složí. Varianta s dvojnásobnými náklady zdvojuje skluz i poplatek.

První verze nakupovala po propadu minima jediné svíčky. Na letech 2022–2023 vyšla na +28,11 %, na lednu 2024 až listopadu 2026 na −4,58 %. Po vyhodnocení těchto výsledků se z celého období 2022–2026 stala vývojová data. Zkoušely se i jiné hodnoty propadu, způsob potvrzení a délka držení. V2 tak má výhodu zpětného výběru. Rok 2021 a samostatný koš LTC, BCH, ETC, XLM, TRX, DOT, ATOM a UNI byly použity až po výběru druhé verze. Oba koše sdílejí tržní události a výběr dlouhodobě obchodovaných měn nezahrnuje všechny tehdejší neúspěšné projekty. Ziskovost na nových cenách zůstává neprokázaná.

### Reprodukce

Zdrojem je [archiv Binance](https://github.com/binance/binance-public-data). Každý ZIP se kontroluje proti SHA-256 zveřejněnému u archivu. Skript převádí mikrosekundy na milisekundy. Osm neúplných dnů vyjmenovaných v `spot_archive.HALTS` se vyřazuje u všech měn a po mezeře se historie indikátorů buduje znovu. Další mezery kontrola odmítne. Pro spuštění na jiném počítači použijte následující příkazy. První čtyři načtou přibližně 150 MB archivů, jsou-li již uloženy, zkontrolují je znovu.

```powershell
python spot_archive.py 2021-01 2022-01
python spot_archive.py 2022-01 2026-12
python spot_archive.py 2022-01 2026-12 --control
python spot_archive.py 2021-01 2022-01 --control
python audit.py
python minute_audit.py --download
python volume_audit.py
python flow.py
python flow_stress.py --download
python -m unittest -v
```

Pro měsíční trénink a vytvoření interaktivního srovnání po stažení archivů použijte Python s NumPy (ověřeno s 1.26.2). Při opakování s uloženými minutovými daty lze vynechat `--download`.

```powershell
python walkforward.py
python flow_stress.py --walkforward --download
python comparison.py
```

`audit.py` přehrává stejná pravidla jako simulace a exportuje denní hodnoty, měsíční výnosy, scénáře a deník. Vypisuje i orientační rozpětí při opakovaném výběru měsíčních výnosů s vracením. Tento odhad nezohledňuje výběr pravidel ani závislost mezi měsíci. `minute_audit.py` bez přepínače zopakuje ověření z místní mezipaměti. Minutové testy používají původní signály a kontrolují cenu vstupu, zásah stopu a vliv zpoždění. Sloupec close_dd zde měří jen propad na koncích dnů. U zpožděných vstupů se časový výstup posouvá o minutu dříve. Při výpočtu haircut odebereme hrubé zisky z obchodů přesahujících 5 % objemu vstupní nebo výstupní minuty, zachováme náklady a ztráty. To je zpětný zátěžový test. Objem budoucí minuty se nepoužívá pro rozhodování.

Samostatný test `volume_audit.py` přidává pouze omezení podle obratu před vstupem. Na vývojových datech snížil 2 ze 137 nákupů a vyšel na +45,23 %. V roce 2021 zmenšil 13 ze 113 nákupů a vyšel na +42,18 %. Na jiných párech zmenšil 14 ze 153 nákupů a vyšel na +10,43 %. Tento výpočet nezná tehdejší knihu objednávek. Při minutové kontrole cenového modelu překročilo 5 % skutečného objemu vstupní nebo výstupní minuty 12, 11 a 57 obchodů v uvedeném pořadí.

Volitelné skripty `explore.py`, `probe.py` a `diagnostics.py` slouží k průzkumu hypotéz a používají NumPy. Jejich orientační denní výsledky nenahrazují chronologické přehrání v `audit.py`.

## Prodej při stejných nákupních signálech

Experiment `exits.py` zachovává signály účtu Koš a rezerva. Simuluje nákup v jediné minutě s minutovým zpožděním. Liší se tak od pětidílného nákupu v grafu srovnání s BTC. Běžný prodej začíná půl hodiny před čtyřhodinovým termínem, nejpozději ve 23.15 UTC. Varianta day čeká až do 23.15 UTC. Prodej má pět částí s rezervou do termínu. Při propadu o 8 % má stop přednost od následující minuty. Zbytek neprodaný včas se odepíše. Změny podmínek thin a late odpovídají účasti do 0,5 % se skluzem 0,20 %, respektive prodlevě tří minut.

| Koš, leden 2022 až listopad 2026 | Ročně, čtyři hodiny | Ročně, konec dne | Max. propad při držení do konce dne |
|---|---:|---:|---:|
| [Původní](reports/exits/main/summary.csv) | 7,81 % | 9,24 % | 15,25 % |
| [Druhý](reports/exits/control/summary.csv) | 2,41 % | 5,59 % | 7,91 % |
| [Dalších osm měn](reports/exits/new/summary.csv) | −2,41 % | 0,98 % | 16,54 % |

Třetí koš tvoří AVAX, NEAR, AAVE, FIL, ALGO, VET, THETA a SUSHI. Při prvním testu výstupů byl novou sadou trhů, sdílí ale stejné kalendářní období. Delší držení zde bez tří nejlepších dnů vyšlo na −9,40 % celkem. Obchodní pravidla běžících účtů se nezměnila.

Sloupec matched_usdt porovnává prodeje při stejných množstvích s pevným referenčním kapitálem. Ostatní výnosy zohledňují průběžnou velikost účtu. [Citlivost](reports/exits/sensitivity.csv) porovnává roční výnosy na stejných datech po odebrání tří dnů nejvíce zvýhodňujících změnu. Orientační 5. a 95. percentil vychází z 10 000 výběrů společných tříměsíčních bloků s vracením. Nezohledňuje výběr modelu ani budoucí změnu trhu.

Po vytvoření čtvrthodinových deníků lze test spustit následovně.

```powershell
python spot_archive.py 2021-12 2026-12 --holdout
python exits.py main --download
python exits.py control --download
python exits.py new --download
python exit_sensitivity.py
```

## Růst a odrazy

Účet v půlnoci UTC používá posledních 31 uzavřených denních svíček každé měny. Denní vstupy se ukládají do tabulky `daily_regime`. Při růstovém signálu se nevyžaduje čtyřnásobný obrat. Zachovává se limit 20 % kapitálu na měnu, omezení podle předchozího obratu, kvartilu obratu, spreadu a knihy. Zmeškaný nákup se nedoplňuje.

[Minutová simulace](reports/regime/main/execution.csv) používá stejná pravidla plnění jako test prodejů v jedné minutě. Na hlavním koši od ledna 2022 do listopadu 2026 přinesly odrazy samotné 7,81 % ročně, kombinace 13,60 % při propadu 16,82 %. Při horší likviditě a vyšším skluzu klesla kombinace na 7,18 % ročně. V lednu 2025 až listopadu 2026 činil roční výnos samotných odrazů 10,61 % a kombinace 10,39 %. Samotná růstová část v novějším období ztratila 0,77 % celkem.

V [párovém srovnání](reports/regime/main/paired.csv) se rozdíl ročních výnosů kombinace a samotných odrazů pohyboval mezi −1,71 a +14,90 procentního bodu v 5. až 95. percentilu při opakovaném výběru tříměsíčních bloků. Toto rozpětí nepostihuje výběr pravidel podle historie. Čtvrthodinová kombinace na [dalším koši](reports/regime/control/summary.csv) přinesla 2,62 % ročně a na [třetím koši](reports/regime/new/summary.csv) ztratila 1,12 % ročně. Výsledky z různých simulací nelze sčítat.

Pro reprodukci po stažení čtvrthodinových archivů všech tří košů, provedení testu výstupů a stažení minutových dat níže spusťte následující příkazy. První pracuje s původními archivy a druhý doplní minutové ceny na hlavním koši. Poslední přidá výsledek do grafu s BTC.

```powershell
python regime_test.py
python regime_minute.py --download
python benchmark.py --refresh
```

## Kontrola pravidel na letech 2019 a 2020

Pro starší období jsem před zpracováním cen vybral BTC, ETH, BNB, XRP, ADA, LTC, TRX a XLM proti USDT. Prosinec 2018 poskytl historii pro první signály. Pravidla zůstala stejná jako v kombinaci Růst a odrazy. Jde o zpětný test na jiném období a částečně jiném koši. Výběr dnes známých měn může zvýhodnit ty, které přežily. Období se nedá spojit s hlavním testem do jednoho souvislého účtu.

| Simulace od 1. 1. 2019 do 31. 12. 2020 UTC | Celkem | Ročně složeně | Maximální propad |
| --- | ---: | ---: | ---: |
| Samotné odrazy | +3,77 % | +1,87 % | 5,81 % |
| Samotný růst | +11,14 % | +5,42 % | 15,40 % |
| Růst a odrazy | +15,29 % | +7,37 % | 14,50 % |
| Držení BTC | +679,12 % | +178,93 % | 72,19 % |

[Kombinace](reports/early/execution.csv) vykázala 396 nákupů z 399 pokusů. Po vynechání 21., 23. a 24. listopadu 2020 klesl celkový výsledek na −8,91 %. V [párovém testu](reports/early/paired.csv) vyšel rozdíl ročního výnosu proti odrazům mezi −8,25 a +24,08 procentního bodu v 5. až 95. percentilu při opakovaném výběru tříměsíčních bloků. [Držení BTC](reports/early/btc.csv) zahrnuje náklady při jednom nákupu a závěrečném prodeji. Propad BTC se měří ze čtvrthodinových závěrů, u strategií z minutových. Mezi měřeními mohl být hlubší.

V [archivech Binance](https://github.com/binance/binance-public-data) chybělo nebo bylo neúplných 203 čtvrthodin na pár. Okna s chybějící historií neposkytují signál. Během [výpadku v minutových datech](reports/early/minute_gaps.csv) se pozice oceňuje posledním známým kurzem, obchodovat nelze. Neprodaný zůstatek na konci obchodního okna má v testu nulovou hodnotu. Historická kniha objednávek není k dispozici.

[Citlivost na náklady](reports/execution/stress.csv) ukazuje složený roční výnos při změně jednoho předpokladu plnění. Poplatek je vždy 0,10 % na každé straně. Objem určuje strop plnění z objemu obchodů za danou minutu. Výpočet pokaždé znovu simuluje celý účet.

| Limit objemu | Skluz na každé straně | 2019–2020 | Leden 2022 až listopad 2026 |
| ---: | ---: | ---: | ---: |
| 2 % | 0,05 % | +7,37 % | +13,60 % |
| 0,5 % | 0,05 % | +2,01 % | +11,18 % |
| 2 % | 0,20 % | +0,40 % | +8,67 % |
| 0,5 % | 0,20 % | −2,26 % | +7,18 % |

První dva příkazy stáhnou ověřené archivy a přehrají starší období. Pro pozdější přepočet bez sítě stačí `python early.py`. Třetí příkaz potřebuje i data a výsledky předchozí kapitoly.

```powershell
python spot_archive.py 2018-12 2021-01 --early
python early.py --download
python execution_stress.py
```

## Růst s vyšším obratem

Šestý účet ukládá denní obrat vybraných měn do `daily_turnover`. Využívá osm ukončených dní UTC. Při chybě denních dat pozastaví nové signály. Pokud uspěje jediná měna, má stále limit 20 % kapitálu. Pokud účet vybral růstovou měnu a objednávka by se nedala naplnit, stejný den už nepřepne na odrazy. Živý deník se zpětně nedoplňuje.

| Období a scénář minutové simulace | Původní ročně | S filtrem ročně | Původní propad | Propad s filtrem |
| --- | ---: | ---: | ---: | ---: |
| [2019–2020](reports/breadth/minutes_early.csv) | +7,37 % | +12,01 % | 14,50 % | 12,57 % |
| 2019–2020 s horším plněním | −2,26 % | +1,88 % | 16,52 % | 11,17 % |
| [Leden 2022 až listopad 2026](reports/breadth/minutes_main.csv) | +13,60 % | +12,35 % | 16,82 % | 14,43 % |
| Leden 2022 až listopad 2026 s horším plněním | +7,18 % | +7,09 % | 14,74 % | 13,33 % |

Horší plnění znamená limit 0,5 % minutového objemu a skluz 0,20 % na každé straně. Při neúplné osmidenní historii obratu se v historickém testu vynechá příslušný růstový kandidát. Na starším koši klesl celkový výnos s filtrem po vynechání tří nejlepších dní na −0,86 %. V [novějším párovém srovnání](reports/breadth/paired_main.csv) ležel rozdíl ročního výnosu mezi −4,79 a +1,95 procentního bodu v 5. až 95. percentilu při opakovaném výběru tříměsíčních bloků. Test nezohledňuje výběr pravidla mezi více variantami.

Ve [čtvrthodinovém testu](reports/breadth/screen.csv) filtr na druhém koši zvýšil roční výnos z 2,62 % na 3,93 %, na třetím ho snížil z −1,12 % na −3,03 %. [Únor až prosinec 2021](reports/breadth/2021.csv) je samostatný doplňkový test. Leden slouží k přípravě historie. Tato období jsme už při vývoji viděli. Strategie se na živém virtuálním účtu teprve ověřuje.

Příkazy využijí lokální archivy a deníky z předchozích kapitol. Sloupec `weight` je strop podílu jedné růstové pozice. Vyšší podíl 0,30 byl použit jen v historickém testu.

```powershell
python breadth.py
python breadth.py --extra-year
python breadth.py --minutes main
python breadth.py --minutes early
```

## Minutové výkyvy a náklady

Samostatný historický experiment nad minutovými cenami Binance Spot. Žádná z těchto variant se nespouští v `basket.py` ani v `bot.py`. Tabulka uvádí celkové změny účtu po modelových nákladech. Každý řádek začíná znovu s 10 000 virtuálními USDT.

| Období a výsledky | Pokles 1 % za 5 minut | Pokles 5 % za 5 minut | Delší propad, čekání 15 minut |
|---|---:|---:|---:|
| [ETH a SOL 2022–2024](reports/minute/dev/summary.csv) | −71,19 % | +16,28 % | +9,78 % |
| [ETH a SOL od ledna 2025 do listopadu 2026](reports/minute/recent/summary.csv) | −55,97 % | +0,49 % | +13,28 % |
| [XRP a DOGE 2022–2024](reports/minute/check/summary.csv) | −54,38 % | +27,54 % | +1,20 % |
| [XRP a DOGE od ledna 2025 do listopadu 2026](reports/minute/check_recent/summary.csv) | −46,79 % | −7,69 % | +9,12 % |

První dvě varianty (`small`, `base`) vyžadují nejméně čtyřnásobek průměrného minutového obratu předchozí hodiny a čekají jednu celou minutu. Poslední varianta (`rolling_wait`) každou minutu vyhodnocuje pokles o 8 % za hodinu nebo 10 % za čtyři hodiny a čtyřnásobný obrat posledních 15 minut proti průměrné čtvrthodině předchozího dne. V každém páru je samostatně k dispozici polovina ranního zůstatku, na vstup nejvýše 35 % účtu. Po stejném signálu se další obchod povolí až po uplynutí dvouhodinového okna včetně prodlevy. Celé okno musí skončit do 23:45 UTC.

Simulovaný nákup za průměrnou cenu váženou objemem trvá jednu minutu. Omezuje ho 5 % mediánu minutového obratu hodiny před signálem a 2 % obratu poslední uzavřené minuty. Prodej začíná deset minut před koncem okna v pěti částech. Po dosažení stopu 8 % se prodává od další minuty s cenou omezenou shora stopem a otevírací cenou. Vstupy i výstupy čerpají nejvýše 2 % zobchodovaného množství minuty, poplatek je 0,10 % a skluz 0,05 % na každé straně. Scénář thin mění účast na 0,5 % a skluz na 0,20 %. Neprodaný zůstatek na konci okna se v simulaci odepíše. [Rozklad nákladů](reports/minute/attribution.csv) zachovává stejná množství a okamžiky obchodů.

V dalším testu se nakupují všechny čtyři měny s limitem 20 % na pár při společném signálu. Varianta `hour_15m_2` vyžaduje současný delší propad s objemovým filtrem alespoň na dvou párech a čeká 15 minut. [V letech 2022–2024](reports/minute/market/summary.csv) vyšla na 4,48 % ročně při propadu 12,61 %. [V novějším období](reports/minute/market_recent/summary.csv) dosáhla 8,86 % ročně při propadu 8,63 %, ovšem jen na sedmi obchodních dnech. Bez tří nejlepších dnů vyšla v obou obdobích ztráta. Trhy i výsledky předchozích čtvrthodinových testů už byly při vývoji známé.

Kontrola SHA-256 pokrývá 236 měsíčních souborů. Kvůli chybějící minutě SOL 14. února 2023 a výpadku 24. března 2023 jsou oba dny vynechané u všech párů. Při porovnání 688 512 čtvrthodin se po vynechání minut bez obchodů v cenové agregaci shodly ceny. [Ve 20 případech se lišil obrat](reports/minute/differences.csv) i jeho nákupní část. Poslední sloupec v rozkladu nákladů ukazuje citlivost na vynechání dnů obchodů, jejichž okna včetně historie signálu se s odchylkou překrývají.

Po stažení čtvrthodinových archivů lze test reprodukovat s NumPy. První tři příkazy stáhnou přibližně 422 MB, pokud data v projektu chybí.

```powershell
python minute_spot.py dev
python minute_spot.py recent
python minute_spot.py check
python micro.py dev
python micro.py recent
python micro.py check
python micro.py check_recent
python micro_market.py
python micro_integrity.py
python micro_costs.py
```

## Původní simulátor BTC/USDT

Bot simuluje nákupy BTC za virtuální USDT a následné prodeje v rámci jednoho dne UTC. Používá pouze veřejná data [Binance Spot](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md) přes GET na `data-api.binance.vision` pro čas a svíčky. Nezná klíče, nepřistupuje k účtu a neumí odeslat příkaz na burzu.

## Spuštění

Stačí Python 3.10 nebo novější. V adresáři projektu spusťte v PowerShellu

```powershell
python bot.py run
```

Otevřete [testovací účet](reports/day/paper.html). Bot načítá ceny zhruba každou minutu. Přehled se načte znovu po 90 sekundách a upozorní na data starší než tři minuty. Zavření stránky nezastaví výpočet. Ručně spuštěný proces lze ukončit přes Ctrl+C nebo z dalšího terminálu příkazem `python bot.py stop`. Při automatickém provozu použijte `.\paper_tasks.ps1 stop`.

| Příkaz | Co provede |
| --- | --- |
| `python bot.py once` | Jednou načte ceny a přepočítá virtuální účty. |
| `python bot.py backtest` | Vygeneruje [historický test](reports/day/backtest.html) od 1. 1. 2026 do poslední uzavřené svíčky. |
| `python bot.py backtest --offline --start 2025-01-01 --end 2026-01-01` | Přepíše historický report výsledky za rok 2025 z lokálních dat. Datum konce je vyloučené. |
| `python bot.py --data data/pokus2 run` | Založí samostatný experiment včetně vlastní databáze a reportů v `data/pokus2/reports`. Pro ukončení použijte stejnou volbu před `stop`. |
| `python -m unittest -v` | Spustí testy bez internetu. |

První spuštění stahuje i data před počátkem simulace pro trénink. První možná transakce připadá na následující čtvrthodinu. Bot si ukládá uzavřené svíčky, verzi a čas startu do `data/btcusdt-15m.sqlite3`. Po výpadku dopočítá hypotetické obchody z historie včetně doby, kdy neběžel. Pokud chybí svíčka, přepočet přeruší. V režimu run stahování opakuje. Pro nový experiment po změně algoritmu zvyšte VERSION v engine.py a zvolte jiný adresář, aby se dřívější výsledky nezměnily. Původní čtyřhodinové výstupy zůstávají mimo složku day.

## Jak bot hledá odrazy

Každá varianta má vlastní virtuální účet s 10 000 USDT. Obchoduje bez páky a drží nejvýše jednu pozici. Vstup vyžaduje pokles od nedávného maxima a zelenou svíčku uzavřenou nad maximem předchozí svíčky. Cena se přitom musí nacházet v dolní polovině sledovaného rozpětí. Hlavní strategie navíc vyžadují vyšší minimum a prostor k cíli do předchozího maxima. Varianta Korekce vyžaduje růst oproti ceně před 24 hodinami.

| Varianta | Okno | Minimální pokles | Minimální cíl | Maximální držení |
| --- | --- | --- | --- | --- |
| Korekce | 3 h | 1,2 % | 0,9 % | 2 h |
| Odraz | 2 h | 1,5 % | 1,2 % | 3 h |
| Výprodej | 4 h | 2,5 % | 1,8 % | 4 h |
| Vlnky | 2 h | 0,5 % | 0,6 % | 1 h |

Při vyšší volatilitě se prahy zvyšují podle průměrného skutečného rozpětí posledních 14 svíček (ATR). Tabulka uvádí hrubý pohyb ceny. Hlavní bot měsíčně vybere z prvních tří variant tu s nejvyšším logaritmickým výnosem po odečtení maximálního propadu za předcházejících 60 dní. Pro sběr dat simuluje obchody i při záporném skóre všech kandidátů. Rychlejší Vlnky se sledují nezávisle. Jejich obchody lze zobrazit v přehledu přepnutím deníku.

- Vstup proběhne za otevírací cenu další svíčky se skluzem. Nevyužívá její budoucí maximum ani uzavírací cenu.
- Maximálně 20 % kapitálu v pozici. Plánovaná ztráta při zásahu stopu je nejvýše 0,25 % kapitálu včetně modelových nákladů. Cenový skok může tuto hranici překročit.
- Stop je vzdálen větší z hodnot 0,65 % ceny a 2 ATR. Při otevření pod stopem se prodá za horší otevírací cenu. Jinak zásah stopu uvnitř svíčky vede k prodeji na stopu se skluzem.
- Cíl je větší z hodnot v tabulce a 3 ATR. Prodej následuje při otevření po potvrzeném uzavření na cíli nebo nad ním. Samotný dotyk nestačí. Při zasažení stopu ve stejné svíčce má stop přednost.
- Nejvýše tři vstupy na účet za den UTC. Po prodeji je hodinová pauza počítaná od začátku výstupní svíčky. Od 23:00 UTC se nové pozice neotevírají. V 23:45 UTC se všechny zbylé pozice uzavřou.

## Jak číst výsledky

V [přehledu](reports/day/backtest.html) najdete porovnání s držením BTC, měsíční výnosy, výběr pravidel, obchody a odkazy na CSV. Deník udává začátek 15minutové svíčky v UTC. U otevřené pozice zahrnuje hodnota účtu i odhadovaný náklad na prodej. Propad se měří z hodnot účtu na koncích svíček a z poslední dostupné ceny. Uvnitř svíčky může být hlubší.

Simulace počítá na každé straně s poplatkem 0,10 % a se skluzem 0,05 %. Tyto předpoklady lze změnit v Costs. Tabulka nákladů dopočítává hrubý výsledek pro stejná množství již uzavřených obchodů. Zátěžový test s dvojnásobnými náklady přepočítává i trénink a velikost pozic. Model nezohledňuje hloubku knihy objednávek, skutečnou latenci, částečná plnění, přesnost velikosti objednávek ani osobní sazbu poplatků.

V roce 2026 do 18. prosince vyšel hlavní bot na −1,40 % a Vlnky na −35,32 %. Rok 2026 sloužil k úpravě pravidel. Na [odděleném testu roku 2025](reports/day/2025/backtest.html) vyšly výsledky −2,24 % a −34,77 %. Dosavadní výsledky neprokazují ziskovost. Další změny porovnávejte na nových cenách se stejnými náklady a původními pravidly. [Omezení historických simulací popisuje FINRA](https://syndication.finra.org/content/smart-questions-ask-about-smart-beta-products-part-2).

