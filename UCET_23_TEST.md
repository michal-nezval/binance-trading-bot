# Účet 23 a převaha nákupních objednávek

Test z 19. prosince 2026 zkoumá, zda se při nákupu po krátkém poklesu vyplatí vyžadovat převahu nákupních objednávek. **Na devíti úsecích prodělaly obě varianty.** Účet 23 ušetřil na nákladech díky o jeden obchod menšímu počtu vstupů. Před poplatkem a rezervou na skluz dopadl o 0,07 USDT hůř.

| Varianta | Obchody | Ziskové | Před náklady¹ | Poplatek a rezerva | Čistý výsledek |
| --- | ---: | ---: | ---: | ---: | ---: |
| Účet 23 | 6 | 2 | −1,83 | 2,24 | −4,08 |
| Bez podmínky převahy kupujících | 7 | 1 | −1,76 | 2,62 | −4,38 |

¹ Částky jsou v USDT. Rozdíl nákupní a prodejní ceny a dostupné množství jsou už zahrnuté. Na každé straně přidáváme poplatek 0,10 % a rezervu na skluz 0,05 %. Čísla se zaokrouhlují samostatně.

Tři prodeje účtu 23 kvůli ztrátě vyšly celkem na −4,29 USDT. Tři prodeje po hodině přinesly dohromady +0,21 USDT. Žádná pozice nedosáhla cíle +1,5 % po nákladech. Pravidla živé simulace zůstala stejná.

## Jak jsme obchodovali

Každý úsek začíná s 10 000 virtuálními USDT a vlastním limitem tří vstupů. Jeden obchod využije nejvýše 1,25 % zůstatku. Součet v tabulce ukazuje rozdíl mezi výsledky dvou pravidel na stejných datech. Z těchto úseků nelze odhadnout roční výnos ani běžný počet obchodů za týden.

Po zhruba 15 minutách sběru hledáme pokles alespoň 0,8 % a odraz o 0,15 až 0,6 %. Nejlepší nákupní cena musí být výš než před 30 sekundami. U účtu 23 musí alespoň 60 % pozorování za poslední minutu vykázat nejméně 55% podíl nákupních objednávek na viditelné hodnotě knihy blízko středu rozpětí. Jde o vystavené objednávky, které lze zrušit. Kontrolní varianta vynechává pouze tuto podmínku. Obě respektují hloubku trhu a rozpětí cen. Vstupy se mohou časově lišit, proto nejde o dvojice totožných obchodů.

Používáme [archiv změn knihy Binance Spot od Tardis](https://docs.tardis.dev/historical-data-details/binance). Změny aplikujeme v pořadí příjmu. Pro každou měnu vyhodnocujeme nejvýše první čerstvý snímek za sekundu. Po ztrátě spolehlivého pokrytí prvních 100 úrovní nebo přerušení historie musíme znovu nasbírat data. Nákup se musí podařit 1 až 5 sekund po signálu. Prodej následuje nejdříve sekundu po rozhodnutí. K plnění používáme pět nejlepších úrovní. Posledních 65 minut před koncem krátké ukázky slouží k uzavření pozic.

## Pokrytí dat

Devět samostatných úseků SOL, XRP a DOGE začíná o půlnoci UTC v různých dnech mezi lednem 2022 a dubnem 2026. Celkem pokrývají 6 586 minut. Data byla vybraná pro dřívější pokus s půlnočními nákupy. Tento výběr může zkreslit závěry. Všechny obchody připadly na tři dny. Vynecháním XRP z 1. ledna 2023 a DOGE z 1. prosince 2024 s celkem 130 mezerami se součty nezmění. Pohyby během výpadků neznáme.

Samostatná zkouška od 00.00 do 03.00 UTC dne 1. prosince 2026 spojila osm měn podle času přijetí zpráv se společným zůstatkem pro každou variantu. Zpracovali jsme 81 161 snímků a 35 mezer v pokrytí BTC a ETH. V době, kdy šlo vyhodnotit vstup, nebyl zaznamenán požadovaný pokles. Obě varianty skončily bez obchodu. Počty v přehledech pokrytí zahrnují opakovaná pozorování během stejného pohybu.

## Druhá zkouška se třemi měnami současně

Před stažením dalších knih jsme pevně vybrali ADA, LINK a DOGE vůči USDT na 1. září, 1. října a 1. listopadu 2026. Volba dnů nezávisela na předchozím poklesu. Každý den pokrývá 1 439 minut od půlnoci UTC. Každá varianta na začátku dne dostala 10 000 virtuálních USDT společných pro tři měny. Zpracování používá stejnou dvojici simulací jako živý přenos. Data z archivu nahrazují připojení k burze. Nastavení strategie se mezi zkouškami nezměnilo.

| Den UTC | Účet 23, ziskové / uzavřené | Čistý výsledek v USDT | Kontrola, ziskové / uzavřené | Čistý výsledek v USDT |
| --- | ---: | ---: | ---: | ---: |
| 1. září | 0 / 3 | −2,34 | 0 / 3 | −2,61 |
| 1. října | 2 / 3 | −0,35 | 1 / 3 | −1,87 |
| 1. listopadu | 1 / 1 | +0,60 | 2 / 3 | +1,78 |
| Celkem před zaokrouhlením | 3 / 7 | −2,08 | 3 / 9 | −2,69 |

Účet 23 měl před poplatkem a rezervou na skluz +0,54 USDT a kontrola +0,68 USDT. Náklady činily 2,62 a 3,37 USDT. Při stejných plněních a nulové rezervě na skluz by i samotný modelový poplatek 0,10 % na každé straně znamenal čistou ztrátu 1,21 a 1,57 USDT. Pět obchodů účtu 23 skončilo po hodině a dva kvůli ztrátě. Ani jeden nedosáhl cíle. Vyšší čistý výsledek účtu 23 opět vysvětluje nižší součet nákladů.

Z 734 919 zpracovaných snímků byly zaznamenány tři mezery v pokrytí v zářijovém dni, po jedné na měnu. Bez celého zářijového dne vychází účet 23 na +0,26 USDT a kontrola na −0,09 USDT. Výsledek tedy závisí na jediném dni. Kvůli malému počtu dní a pouze třem z osmi párů zůstává četnost i ziskovost v běžném provozu otevřená.

Přepočet vstupních podmínek z historie uložené při signálu prošel u všech 16 vstupů. Další kontrola ocenila nákupy a prodeje ze samostatně sestavených knih. Jde o výsledky simulace.

[Denní výsledky](reports/websocket/replay/holdout/days.csv) · [Obchody](reports/websocket/replay/holdout/trades.csv) · [Signály](reports/websocket/replay/holdout/signals.csv) · [Pokrytí](reports/websocket/replay/holdout/coverage.csv) · [Kontrola](reports/websocket/replay/holdout/audit.csv)

```powershell
python ws_holdout.py --download
python ws_holdout.py
python ws_holdout.py --audit
```

## Silnější odraz a dřívější prodej

Zkouška z 19. prosince 2026 znovu přehrála první dny září až listopadu 2026. Potom stejná pravidla prověřila na dalších třech dnech, vždy prvního v červnu, červenci a srpnu 2026. Tuto druhou skupinu jsme zvolili před stažením knih. Jde o jiné dny ve stejném roce, časově předcházejí vývojovým datům. Živé účty se nezměnily.

Všechny čtyři varianty vyžadují převahu nákupních objednávek. Varianta se silnějším odrazem čeká na růst aspoň o 0,30 % od minima oproti původním 0,15 %. Horní hranice zůstává 0,60 %. Varianta s dřívějším prodejem si při signálu zapamatuje nejnižší nákupní cenu za předchozí tři minuty. Jakmile nejlepší nákupní cena klesne pod toto minimum, rozhodne se prodat. Plnění následuje na novějším snímku s odstupem nejméně jedné sekundy. Běžné výstupy mají přednost.

| Varianta | Září až listopad, čisté USDT | Červen až srpen, čisté USDT | Červen až srpen, ziskové / uzavřené |
| --- | ---: | ---: | ---: |
| Původní účet 23 | −2,08 | +2,71 | 4 / 7 |
| Silnější odraz | −1,81 | +1,29 | 2 / 5 |
| Dřívější prodej | +0,10 | −0,65 | 2 / 7 |
| Obě změny | +0,27 | −0,37 | 2 / 6 |

Na třech nových dnech vyšel původní účet 23 nejlépe každý den. **Obě změny proto zůstávají jen v historickém testu.** Původní pravidla na všech šesti dnech dohromady vydělala 0,63 USDT při 14 obchodech. Bez 1. července by výsledek byl −2,56 USDT. Tyto nesouvislé dny nestačí k závěru o pravidelné ziskovosti.

U šesti stejných vstupů na nových dnech zhoršil dřívější prodej výsledek o 2,58 USDT. Například 1. srpna v 18.32.01 UTC obě varianty koupily LINK. Dřívější prodej po 13 sekundách skončil ztrátou 0,63 USDT, původní prodej po hodině ziskem 0,46 USDT. Jeden další vstup na LINK se 1. června posunul kvůli dřívějšímu uvolnění pozice. Tato změna přidala dalších 0,78 USDT ztráty.

Kontrola ověřuje čas vstupu i výstupu, ocenění obchodů podle původních knih, sílu odrazu vůči uloženému minimu a důvod prodeje. V souboru `paired.csv` se řádky označené `matched` shodují v měně a čase nákupu. Sloupec `delta_usdt` porovnává skutečně simulované částky. Sloupec `same_cost_delta_usdt` přepočítává oba výsledky na stejnou vloženou částku při zachování průměrných cen. Řádky `added` a `omitted` ukazují, které obchody se kvůli dřívějšímu uvolnění kapitálu změnily.

U žádného z 51 simulovaných obchodů napříč čtyřmi variantami jsme během držení pozice nezaznamenali reset knihy držené měny. Sloupec `exposure_gaps` počítá tyto události v pořadí příjmu. Celkem jsme v šesti dnech napočítali 60 mezer, z toho 54 v červnu. Mezery mimo dobu držení mohly ovlivnit výběr vstupů. Část obchodů je u více variant stejná, takže počet nezávislých pozorování je menší.

[Srovnání po skupinách](reports/websocket/replay/bounce/comparison.csv) · [Dny](reports/websocket/replay/bounce/days.csv) · [Plnění](reports/websocket/replay/bounce/trades.csv) · [Párové srovnání](reports/websocket/replay/bounce/paired.csv) · [Kontrola](reports/websocket/replay/bounce/audit.csv)

Po vytvoření výsledků druhé zkoušky spusťte následující příkazy. První stáhne chybějící knihy. Druhý porovná původní obchody s předchozím testem a při odchylce skončí chybou.

```powershell
python ws_bounce.py --download
python ws_bounce.py
python ws_bounce.py --audit
```

## Jak často se na minutovém grafu objeví odraz

Samostatný experiment z 19. prosince 2026 měří, jak by dopadly dvě jednoduché minutové strategie na stejných osmi měnách od ledna 2022 do konce listopadu 2026. **Roční ani týdenní výsledky skutečné logiky účtu 23 z těchto dat neznáme.** Pro každou variantu používáme jeden průběžný virtuální účet s počátečními 10 000 USDT.

| Pravidlo | Dny s obchodem z 1 793 | Ziskové týdny z 254 | Ziskové obchody / všechny | Čistá změna za celé období | Propad po uzavření obchodů |
| --- | ---: | ---: | ---: | ---: | ---: |
| Odraz podle cen | 1 777 | 17 | 1 652 / 5 229 | −17,23 % | 17,25 % |
| Odraz s podílem aktivních nákupů | 1 774 | 18 | 1 660 / 5 197 | −16,66 % | 16,68 % |
| Podíl nákupů a skluz 0,20 % | 1 774 | 1 | 1 112 / 5 196 | −30,91 % | 30,91 % |
| Podíl nákupů a zpoždění tři minuty | 1 774 | 13 | 1 658 / 5 192 | −16,52 % | 16,54 % |

Každá varianta obchodovala v každém úplném týdnu. Výnosy jsou kumulativní. Týden počítáme od pondělí do neděle UTC. Týdny s neúplnými daty nepoužíváme v týdenních statistikách. Celkové výsledky zahrnují všechny dostupné dny. Roky v tabulce CSV zahrnují jen týdny ležící celé v daném roce. Propad mezi prodeji mohl být hlubší.

Filtr podílu nákupů vytvořil před náklady +64,21 USDT, poplatek a rezerva na skluz odebraly 1 730,08 USDT. V každém jednotlivém kalendářním roce včetně neúplného roku 2026 vznikla po nákladech ztráta. Při ponechání stejných obchodů a vypuštění rezervy na skluz by samotný poplatek 0,10 % na obou stranách znamenal čistý výsledek −1 089,17 USDT.

### Co simulace zachycuje

Prošli jsme 472 měsíčních souborů z veřejného archivu Binance s kontrolou součtu, posloupnosti minut a platnosti cen a objemů. Kvůli chybějícím datům vynecháváme 14. února a 24. března 2023 u všech měn. Od půlnoci UTC požadujeme 15 úplných minut s obchody. Pokles měříme od nejvyšší ceny prvních 12 minut k minimu posledních tří. Musí dosáhnout alespoň 0,8 %. Uzavírací cena musí být o 0,15 až 0,60 % nad minimem a výš než před minutou. Druhá varianta navíc vyžaduje, aby aktivní nákupy tvořily alespoň 55 % uskutečněného obratu poslední minuty.

Při souběhu má přednost pořadí BTC, ETH, BNB, SOL, XRP, ADA, LINK, DOGE. Nákup se modeluje za otevírací cenu po uplynutí jedné celé minuty od rozhodnutí. Objem objednávky před náklady je omezen 1 % obratu předchozí uzavřené minuty a celková cena včetně nákladů 1,25 % hotovosti. Chybí-li v minutě plnění obchody, nákup se vynechá. Platí limit tří nákupů denně a pauza 30 minut po prodeji.

Pokles minima o 0,8 % proti vstupu spouští prodej a má přednost před cílem +1,5 % po nákladech měřeným na závěru svíčky. O prodeji rozhodujeme až po uzavření minuty, nejpozději za hodinu nebo v 23.55 UTC. Plnění následuje po stejné prodlevě jako nákup na začátku první minuty s obchody. Model zahrnuje poplatek 0,10 % a rezervu na skluz 0,05 % na každé straně, pokud tabulka neuvádí vyšší hodnotu. Neznáme skutečné rozpětí ani dostupné množství na jednotlivých cenách.

U 726 obchodů s filtrem překročilo plnění při nákupu nebo prodeji 1 % obratu dané minuty. I když na stejném seznamu obchodů všechny ztráty z těchto případů nahradíme nulou a zisky zachováme, zbývá ztráta 1 395,27 USDT. Jde pouze o dodatečnou citlivost výpočtu. Skutečný obrat minuty plnění při rozhodování dopředu neznáme.

### Porovnání s historickou knihou

Na stejných šesti dnech se třemi měnami jako v testu silnějšího odrazu jsme pro každou variantu začínali den s 10 000 USDT. U původních 14 vstupů účtu 23 jsme hledali nákup stejné měny se signálem v rozmezí pěti minut před až pěti minut po původním signálu. Cenová varianta se shodla šestkrát a podíl aktivních nákupů pětkrát. Obě minutové varianty uskutečnily po 18 obchodech. Nízká shoda omezuje použitelnost těchto výsledků k předpovědi obchodů živého účtu 23.

[Výsledky](reports/websocket/minutes/summary.csv) · [Týdny](reports/websocket/minutes/weeks.csv) · [Dny](reports/websocket/minutes/days.csv) · [Obchody](reports/websocket/minutes/trades.csv) · [Kontrola](reports/websocket/minutes/audit.csv) · [Shoda s knihou](reports/websocket/minutes/overlap.csv)

Po předchozích zkouškách lze výpočet zopakovat. První příkaz doplní chybějící měsíční archivy.

```powershell
python minute_spot.py websocket
python ws_minutes.py
python ws_minutes_check.py
```

## Co brání dalším vstupům

[Živý přehled](reports/websocket/paper.html) zobrazuje pro každý pár poslední vyhodnocení poklesu, velikosti odrazu, růstu za 30 sekund a převahy kupujících. Stav účtu zohledňuje otevřenou pozici, čekající nákup, přestávku po obchodu i denní limit. Podmínky se vyhodnocují po pěti sekundách, před obchodem se ověří ještě na aktuálním snímku. Přehled se zapisuje přibližně po deseti sekundách.

Z historických změn knihy ADA, LINK a DOGE jsme sestavili společnou simulaci pro první den každého měsíce od června do listopadu 2026. Každý den začíná s 10 000 virtuálními USDT. Všech šest variant dostává stejné snímky v pořadí příjmu. Každá může nakoupit nejvýše třikrát za den, takže dřívější vstup může vytlačit pozdější obchod.

Před koncem doby pro vstup bylo 285 478 pětisekundových vyhodnocení s dostatečnou historií. Celkem 12 570 splnilo požadovaný pokles, 5 439 i velikost odrazu a 3 570 navíc růst za 30 sekund. Převaha kupujících z nich ponechala 1 221. Samotný pokles chyběl v 8 678 vyhodnoceních, ve kterých všechny ostatní podmínky platily. Tato čísla zahrnují opakovaná pozorování stejného pohybu i čas s otevřenou pozicí.

| Vynechaná podmínka | Obchodů | Ziskových | Čistě v USDT | Bez nejlepšího dne v USDT |
| --- | ---: | ---: | ---: | ---: |
| Žádná, účet 23 | 14 | 7 | +0,63 | −2,56 |
| Pokles alespoň 0,8 % | 18 | 9 | +1,45 | −0,06 |
| Odraz alespoň 0,15 % | 16 | 7 | −2,00 | −4,07 |
| Odraz nejvýše 0,60 % | 14 | 7 | −0,08 | −3,27 |
| Růst za 30 sekund | 14 | 7 | +0,24 | −2,95 |
| Převaha kupujících | 18 | 6 | −1,90 | −3,68 |

Bez podmínky poklesu se výsledek zlepšil ve dvou dnech a zhoršil ve čtyřech. Při jednom obchodu DOGE 1. června se přerušilo pokrytí knihy. Celkem jsme nezávisle přepočítali plnění 94 obchodů ze všech šesti variant z původních dat. Část obchodů je u více variant stejná.

Odděleně jsme porovnali čtyři dostupné celodenní archivy s jediným párem. Na dvou dnech SOL a dvou dnech XRP původní účet skončil s pěti obchody a ztrátou 4,23 USDT, varianta bez podmínky poklesu s jedenácti obchody a ztrátou 5,67 USDT. Pokrytí XRP z 1. ledna 2023 se přerušilo 73krát včetně obou otevřených pozic upravené varianty. I po vynechání tohoto dne vyšla upravená varianta na −4,59 USDT proti −4,23 USDT. Dny již byly použity v dřívějších testech. Vzorek je příliš malý pro závěr o dlouhodobé ziskovosti. Pravidla živého účtu zůstala stejná.

[Počty vyhodnocení](reports/websocket/replay/gates/counts.csv) · [Výsledky](reports/websocket/replay/gates/summary.csv) · [Deník](reports/websocket/replay/gates/trades.csv) · [Kontrola](reports/websocket/replay/gates/audit.csv) · [Samostatné páry](reports/websocket/replay/gates/single.csv)

Po přípravě původních archivů a deníků lze výpočet zopakovat lokálně.

```powershell
python ws_gates.py
python ws_gates_check.py
python ws_gates_single.py
```

## Jak záleží na zpoždění plnění

U stejných šesti dnů s ADA, LINK a DOGE jsme rozlišili čas burzy a čas přijetí každého snímku. V předchozích testech jsme vyžadovali alespoň sekundu na hodinách burzy. Když se zpoždění dat zkrátilo, mohl mezi příjmy dvou snímků uplynout kratší čas. U účtu 23 se to stalo při jednom nákupu a třech prodejích ze 14 obchodů. Obě strategie jsme přehráli s delším čekáním na každé straně. Ponechali jsme pětisekundovou platnost vstupu podle času burzy.

| Minimální čekání na nákup a prodej | Účet 23 čistě v USDT | Kontrola bez převahy kupujících čistě v USDT |
| --- | ---: | ---: |
| 1 s a 1 s podle času burzy | +0,63 | −1,90 |
| 1 s a 1 s podle obou časů | +0,58 | −2,15 |
| 3 s a 1 s podle obou časů | +0,45 | −2,04 |
| 1 s a 3 s podle obou časů | +0,59 | −2,15 |
| 3 s a 3 s podle obou časů | +0,52 | −1,97 |

Ve všech pěti scénářích měl účet 23 stejných 14 vstupních signálů a kontrola stejných 18. Kontrola všech 160 opakování znovu načetla původní knihy a ověřila obě časové podmínky, důvody prodeje a výsledek po nákladech. Při sekundovém čekání podle obou časů byl medián čekání na nákup 1,05 s a na prodej přibližně 1,30 s. Účet 23 vydělal ve dvou ze šesti dní. Bez nejlepšího dne ztratil 2,59 USDT.

Archiv obsahuje čas přijetí u poskytovatele dat. Místní prodlevu fronty mezi přijetím a zpracováním snímku na našem počítači z něj neznáme. Při průběžné simulaci obě varianty čekají na snímek přijatý alespoň sekundu po začátku místního zpracování signálu. Pokud hodiny ukazují pozdější přijetí, čekání začíná až od něj. Zároveň musí uběhnout sekunda na burze. Nákup po pěti sekundách na kterýchkoli hodinách propadne, pokyn k prodeji zůstává platný. Otevřený prodej uchová místní časovou hranici i po restartu. Dřívější historické výsledky v tomto dokumentu zachovávají původní způsob měření.

[Srovnání](reports/websocket/replay/latency/summary.csv) · [Stejné vstupní signály](reports/websocket/replay/latency/paired.csv) · [Jednotlivá plnění](reports/websocket/replay/latency/trades.csv) · [Události](reports/websocket/replay/latency/events.csv)

Po výpočtu předchozího srovnání podmínek lze test zopakovat lokálně.

```powershell
python ws_latency.py
python ws_latency_check.py
```

## Ověření a opakování první zkoušky

Kontrola znovu sestavila knihy jinou metodou z původních dat při signálu, nákupu, rozhodnutí o prodeji a prodeji. U všech 13 obchodů ověřila časové pořadí, důvod výstupu, ocenění podle knihy při zadaném rozpočtu i součty. Kontrola předpokládá jednorázové plnění a neověřuje celý průběh signálu. Historický přenos a latence živého spojení se mohou lišit.

[Výsledky jednotlivých úseků](reports/websocket/replay/summary.csv) · [Obchody](reports/websocket/replay/trades.csv) · [Kontrola](reports/websocket/replay/audit.csv) · [Pokrytí](reports/websocket/replay/coverage.csv) · [Společný účet](reports/websocket/replay/basket.csv) · [Pokrytí osmi párů](reports/websocket/replay/basket-coverage.csv)

První dva příkazy stáhnou jen chybějící soubory do `data/dynamic-l2`. Další příkazy pracují lokálně a nemění databázi běžící simulace.

```powershell
python -c "from dynamic_archive import download; from ws_replay import SAMPLES; [download(key,n) for key,n in SAMPLES]"
python -c "from dynamic_archive import download; from ws_basket_replay import ASSETS,DATE,SPAN; [download((DATE,a+'USDT'),SPAN) for a in ASSETS]"
python ws_replay.py
python ws_basket_replay.py
python ws_replay_audit.py
python -m unittest -q
```
