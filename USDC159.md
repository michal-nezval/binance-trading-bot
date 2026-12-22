# Rozdělení nákupu podle dostupného objemu

**Při běžném plnění vydělala jedna měna po výběru podle vývoje trhu 1 187,66 USDC. Rozdělení podle objemu přineslo 1 141,12 USDC a rovnoměrné rozdělení 857,42 USDC.** Podmínky [plánu 159](plan159.json) nebyly splněny. Virtuální provoz se nemění.

## Co jsme rozhodovali před nákupem

Z 55 prvních plošných poklesů o 3 % na osmi párech USDC vybral [model 157](USDC157.md) 36 událostí. Použili jsme stejné předpovědi i stejný naučený prodej jako ve [studii 158](USDC158.md). Model prodeje se učil na nejvíce zasažené měně. Použití pro další tři měny je experiment.

Virtuální účet začal s 10 000 USDC. Při signálu vyhradil nižší z částek 2 000 USDC a 20 % hotovosti. Vedle nákupu jediné nejvíce zasažené měny a rovnoměrného rozdělení mezi čtyři jsme předem stanovili následující postup.

1. Z posledních pěti uzavřených minut na nejvíce zasaženém páru vezmeme medián minutového objemu agresivních nákupů v USDC. Jedno procento použijeme jako odhad dostupné částky.
2. První měně vyhradíme tento odhad v rozsahu od čtvrtiny do celého rozpočtu. Pokud zbývá méně než 375 USDC, připadne jí celý rozpočet.
3. Jinak zbytek rovnoměrně rozdělíme mezi další tři nejvíce zasažené měny. Všechny pokyny se simulují současně. Po zjištění plnění už rozpočet nepřerozdělujeme.

Každá pozice má vlastní okamžik prodeje a ochranu při poklesu o 3 %. Propad účtu počítáme ze součtu ocenění po jednotlivých minutách. Po ukončení pozic zastavujeme další vstupy při dosažení 2% propadu účtu nebo neprodaném zůstatku. Poplatek je 0,1 % na každé straně. Běžně počítáme s minutovou prodlevou, účastí do 1 % skutečného objemu daného směru a skluzem 0,05 %. V zátěži používáme tři minuty, 0,5 % objemu a skluz 0,15 %. Rozhodnutí o rozdělení zůstává stejné bez ohledu na simulované budoucí podmínky.

## Výsledky po nákladech v USDC

Historická simulace od 1. 4. 2024 do 19. 12. 2026. Každé časové období začíná s vlastním počátečním kapitálem.

| Výběr a rozdělení | Celkem 993 dní | Celkem v zátěži | Novějších 539 dní | Novější část v zátěži |
|---|---:|---:|---:|---:|
| Všechny signály, jedna měna | 1 156,94 | 362,95 | 352,80 | −41,19 |
| Všechny signály, čtyři rovnoměrně | 851,06 | 290,02 | 374,56 | 45,38 |
| Všechny signály, podle objemu | 1 130,31 | 337,87 | 331,10 | −37,86 |
| Model, jedna měna | 1 187,66 | 409,51 | 379,97 | −15,45 |
| Model, čtyři rovnoměrně | 857,42 | 339,12 | 389,30 | 63,55 |
| Model, podle objemu | 1 141,12 | 413,27 | 358,62 | −8,74 |

Pravidlo podle objemu rozdělilo 16 z 36 nákupů. Pomohlo v sedmi. U omezených nákupů první měny ubylo v součtu 41,21 USDC a dodatečné pozice ztratily 5,33 USDC. Celkový rozdíl −46,54 USDC má při párovém převzorkování ve 28denních blocích orientační 95% interval od −118,92 do +22,42 USDC. Součet zaplacených částek vzrostl ze 47 008,94 na 56 244,24 USDC. Největší průběžný propad při běžném provedení se zvýšil z 0,536 % na 0,568 %.

## Co znamená výsledek čtyř měn v novější části

V této části máme pouze 14 dní s nákupem po výběru modelem. Za běžných podmínek čtyři stejně velké pozice překonaly jednu jen ve čtyřech dnech, souhrnně o 9,33 USDC. Při zátěži byly lepší v devíti dnech, celkem o 79,00 USDC. Největší propad v zátěži klesl z 1,074 % na 0,701 %.

Dodatečný 95% interval rozdílu v zátěži je +5,19 až +168,57 USDC. Pro samotný zisk čtyř měn interval sahá od −94,75 do +250,78 USDC. Po vynechání tří nejlepších dní zůstal výsledek −35,47 USDC. Toto období jsme zkoumali už při výběru hypotézy ve [studii 142](USDC142.md). Zisk na dalších datech zůstává neověřený.

## Reprodukce

Spustit `score159.py` a `audit159.py`. Všech 220 denních souborů pokrývá 44 096 691 transakcí. Přepočet potvrdil 88 dřívějších výsledků. Zkontrolováno 192 simulací účtu a 13 776 provedení včetně opakovaných scénářů. Lokální [výsledky](reports/allocate159/result.json), [obchody](reports/allocate159/orders.csv) a [kontrola](reports/allocate159/audit.json).
