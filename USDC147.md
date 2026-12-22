# Jak zpoždění nákupu a prodeje mění výsledek

Při nákupu do 500 USDC a prodeji řízeném modelem klesl čistý zisk z 326,36 USDC při přesně minutové prodlevě na medián 208,46 USDC při proměnlivých prodlevách od jedné do tří minut. Většina rozdílu souvisela s nákupem. **Strategie nesplnila [předem stanovené podmínky](plan147.json).** Virtuální účty se nemění.

## Stejných 55 příležitostí za 993 dní

Od 1. 4. 2024 do 19. 12. 2026 jsme zopakovali [studii 135](USDC135.md) na účtech s počátečním vkladem 10 000 USDC. Při prvním společném poklesu alespoň čtyř z osmi měn o 3 % za 15 minut bot vybere měnu s největším propadem. Prodává podle [modelu 134](USDC134.md) nebo pro srovnání po deseti minutách. Model jsme znovu netrénovali.

| Prodleva při nákupu | Prodleva při prodeji | Čistý zisk při limitu 500 USDC |
|---|---|---:|
| 60 s | 60 s | +326,36 |
| 60 až 180 s | 60 s | +209,94 |
| 60 s | 60 až 180 s | +314,91 |
| Tatáž pro všechny nákupy | Stejná jako při nákupu | +192,22 |
| Mění se u každého signálu | Mění se nezávisle | +208,46 |

Kromě prvního řádku jde o mediány 121 simulací. Ve druhém až čtvrtém řádku se prodleva mezi simulacemi prodlužuje vždy o sekundu. V posledním řádku pro každý signál zvlášť promícháme hodnoty od 60 do 180 sekund nezávisle pro obě strany se semenem 147. Každá prodleva se vyskytne na každé straně jednou pro daný signál. Nepokrýváme všechny dvojice. Stejné prodlevy používáme pro srovnávané strategie. Rozsah je hypotetický. Skutečné zpoždění systému tímto testem nezměříme.

## Proměnlivá prodleva u každého signálu

Částky jsou mediány v USDC po nákladech. V běžných podmínkách počítáme na každé straně s poplatkem 0,1 %, skluzem 0,05 % a nejvýše 1 % skutečného objemu obchodů příslušného směru. V zátěži se skluz zvyšuje na 0,15 % a podíl na objemu klesá na 0,5 %. Vstup trvá nejvýše 60 sekund od začátku plnění. Při částečném nákupu se rozhoduje podle skutečně simulovaného množství a jeho průměrné ceny. Ochranný prodej při ztrátě 3 % ruší zbytek nákupu.

| Limit a pravidlo prodeje | 993 dní | Roční přepočet | 993 dní v zátěži | Novějších 539 dní | 539 dní v zátěži |
|---|---:|---:|---:|---:|---:|
| 500, model | +208,46 | 0,76 % | +163,53 | +57,10 | +39,40 |
| 500, po deseti minutách | +200,67 | 0,73 % | +154,62 | +52,89 | +34,56 |
| 2 000, model | +749,07 | 2,69 % | +558,34 | +200,12 | +122,50 |

U modelu s limitem 500 skončilo v běžných podmínkách za celé období všech 121 simulací v plusu. Všechny ale využívají stejnou historii. Průměrný rozdíl proti desetiminutovému prodeji byl +12,26 USDC. Po převzorkování denních průměrů po 28denních blocích vyšel 95% interval od −36,44 do +68,42 USDC. Přínos modelu tedy zůstává nejistý.

V novějším období po vyřazení tří nejlepších dní každé simulace klesl pátý percentil výsledku modelu na −5,18 USDC v běžných podmínkách a −20,88 v zátěži. V zátěži zůstalo ziskových jen 67 ze 121 simulací. Dalším krokem je změřit čas dostupnosti vstupních dat a rozhodnutí a zjistit, jak velkou část odrazu ceny do té doby ztrácíme.

## Kontrola

Spustit postupně `score147.py` a `audit147.py` v projektovém prostředí. [Výsledky](reports/delay147/result.json), [jednotlivé účty](reports/delay147/paths.csv), [denní příspěvky](reports/delay147/days.csv), [prodlevy](reports/delay147/clocks.csv) a [kontrola](reports/delay147/audit.json).

Kontrola prošla pro 5 808 řádků, každý zahrnuje i nový běh bez tří nejlepších dní. Na okrajích intervalu se shodovalo 72 výsledků se studií 135. Při první kontrole jsme odhalili chybu v porovnání denních příspěvků. Výřez z delšího účtu mohl mít jiný počáteční zůstatek než samostatně spuštěný účet. Po opravě exportujeme denní příspěvky pro každé období zvlášť. Kontrolní součet souboru výsledků jednotlivých účtů se nezměnil.
