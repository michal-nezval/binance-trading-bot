# Větší nákupy při plošném poklesu o 3 %

**Při předem zvoleném limitu 500 USDC vydělal účet s průběžným prodejem 326,36 USDC za 993 dní.** To odpovídá 3,26 % celkem a 1,19 % ročně při přepočtu složeným růstem. Za novějších 539 dní při současném zpoždění a zhoršené likviditě účet ztratil 9,43 USDC. [Podmínky studie](plan135.json) proto nesplnil. Účty 86 a 105 zůstávají beze změny.

## Srovnání velikosti objednávek

Stejné první plošné poklesy o 3 % na osmi párech USDC jako ve [studii 104](USDC104.md), stejný naučený prodej jako ve [studii 134](USDC134.md). Historická simulace od 1. 4. 2024 do 19. 12. 2026, počáteční kapitál každého účtu 10 000 USDC. Nejvýše jedna pozice denně. Při poklesu hotovosti pod počáteční stav se limit úměrně sníží. Ochranný prodej při 3% poklesu pozice. Po uzavření pozice se nové vstupy zastaví, pokud průběžný propad účtu dosáhl 2 % nebo zůstal neprodaný zůstatek.

| Limit v USDC | Čistý výsledek | Roční přepočet | Největší propad | Využití objemu | Čistý výsledek v kombinované zátěži |
|---:|---:|---:|---:|---:|---:|
| 125 | +87,51 | 0,32 % | 0,066 % | 87,6 % | +26,48 |
| 250 | +169,27 | 0,62 % | 0,132 % | 82,4 % | +54,86 |
| **500** | **+326,36** | **1,19 %** | **0,160 %** | **76,6 %** | **+109,18** |
| 1 000 | +622,07 | 2,24 % | 0,259 % | 70,4 % | +209,91 |
| 2 000 | +1 156,94 | 4,11 % | 0,541 % | 61,0 % | +362,95 |

Částky jsou v USDC. První čtyři metriky platí pro běžné provedení. Každý účet vychází z jednotlivých transakcí. Při limitu 500 USDC se provedlo 54 nákupů z 55, z toho 16 částečně. Celkem 37 obchodů vydělalo. Hrubý zisk 390,04 snížily poplatky 42,45 a skluz 21,23 USDC. U 19 prodejů trvalo provedení od začátku plnění nejméně minutu. Změna vstupní ceny proti limitu 125 USDC změnila ve třech případech dobu prodeje. Výsledek byl o 23,70 USDC nižší než prostý čtyřnásobek výnosu nejmenšího účtu.

## Porovnání prodejů při limitu 500 USDC

| Scénář | Model | Za 10 min | Za hodinu | Model bez tří nejlepších dní | Model na novějších 539 dnech | Novější bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| Běžně | +326,36 | +298,74 | +242,93 | +191,12 | +96,81 | +48,85 |
| Prodleva 3 min | +150,51 | +135,01 | +69,73 | +64,76 | +9,90 | −21,06 |
| Nižší likvidita | +271,76 | +253,55 | +194,87 | +136,49 | +75,47 | +31,55 |
| Kombinovaná zátěž | +109,18 | +90,93 | +28,86 | +26,67 | −9,43 | −36,55 |

Obvyklá prodleva je jedna minuta na obou stranách. Účet využije nanejvýš 1 % skutečného objemu ve směru objednávky a počítá s 0,05% skluzem. Nižší likvidita znamená 0,5 % objemu a 0,15% skluz. Kombinovaná zátěž spojuje nižší likviditu s tříminutovou prodlevou na obou stranách. Vždy účtujeme 0,1 % na každé straně. Prodeje mohou trvat více minut. Přesná pravidla odpovídají [studii 111](USDC111.md).

Zisk proti hodinovému prodeji v běžném scénáři pochází ze starší části historie. Ve starších 454 dnech byl rozdíl +86,07 USDC. V novějších 539 dnech dosáhl model +96,81 proti +99,43 USDC za hodinu. V kombinované zátěži skončily v novější části všechny velikosti modelového účtu ve ztrátě.

Orientační 95% interval čistého výsledku při 5 000 převzorkováních 28denních bloků byl v běžném scénáři od +153,49 do +526,57 USDC. Interval rozdílu proti hodinovému prodeji je od −51,76 do +235,90 USDC, proti desetiminutovému od −19,08 do +91,10 USDC. Přínos modelu oproti pevnému prodeji je nejistý. Historie byla opakovaně použita při vývoji.

## Kniha objednávek a kontrola

Z novějších 20 obchodů při limitu 500 USDC bylo dostupných 16 snímků při vstupu a všech 20 při rozhodnutí o prodeji. V prvních pěti cenových úrovních byl v okamžiku rozhodnutí vidět dostatek nabídek pro celý rozpočet ve 14 ze 16 vstupů a dostatek poptávky pro skutečně nakoupené množství ve 20 ze 20 výstupů. Objem se během prodlevy může měnit. Snímky slouží pouze ke kontrole a nenahrazují transakce při výpočtu zisku.

V projektovém prostředí spustit postupně `scale135.py`, `audit135.py` a `depth135.py`. Ověřeno 480 simulací, 4 307 různých kombinací pokynů a 16 188 provedených obchodů včetně opakování. Samostatný výpočet kontroloval jednotlivé transakce, výstup modelu a průběh hodnoty pozice. Všechny hodinové kontroly reprodukují studii 111 a společné varianty s limitem 125 USDC reprodukují studii 134. Lokální [výsledky](reports/size135/result.json), [kontrola účtů](reports/size135/audit.json) a [hloubka trhu](reports/size135/depth.json).
