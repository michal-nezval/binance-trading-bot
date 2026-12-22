# Jak citlivý je model 81 na přesnou minutu nákupu?

21. 12. 2026 · Binance Spot USDC · vývojová simulace 29. 6. 2025 až 19. 12. 2026

**Rozhodování každých pět minut vyšlo v plusu, ale celý výsledek závisí na jediném dni.** Po vynechání 10. října 2025 nové přehrání účtu ztratilo 10,34 USDC. Pravidla živého virtuálního účtu 86 zůstávají stejná.

## Metoda

V [plánu 102](plan102.json) jsme předem stanovili hlavní variantu s rozhodováním po pěti minutách a kontrolu po čtvrthodině. Další dvě varianty jen posunuly původní čtvrthodinovou mřížku. Každý výpočet používá posledních 24 hodin rozdělených na 96 již uzavřených patnáctiminutových svíček. Všechny varianty pracují s již uloženými modely platnými pro dané čtvrtletí. Předpovědi od 1. do 19. prosince 2026 vznikly podle říjnových vah. Tyto dny už byly použity v jiných vývojových pokusech.

V původní čtvrthodinové mřížce se do konce listopadu shodovalo všech 391 040 předpovědí i 165 návrhů na nákup ve společném období. Při novém přehrání odpovídalo také 136 původních obchodů napříč třemi podmínkami plnění. Počáteční hotovost 10 000 USDC je stejná pro všechny varianty. Celý starší pokus 81 pokrýval 699 dní od ledna 2025 a vydělal 65,84 USDC. Tady porovnáváme 539 stejných dní na novém archivu transakcí.

Při odhadu čistého výnosu nad 0,30 % plánované částky smí účet zvolit jeden pár. Maximální rozpočet činí 125 USDC a 1,25 % hotovosti. Běžné plnění předpokládá minutové zpoždění, nejvýše 1 % z objemu každé odpovídající transakce, poplatek 0,1 % a skluz 0,05 % na každé straně. Ochranný výstup kontrolujeme každou minutu. Výstup po dvou klesajících čtvrthodinách se řídí časem původního rozhodnutí o nákupu. Uzavření do konce dne má přednost.

## Stejné období a stejné náklady

| Rozhodnutí | Návrhy | Obchody | Dny s obchodem | Čistý výsledek | Bez tří nejlepších dní | Z toho 1.–19. 12. 2026 v původním běhu |
|---|---:|---:|---:|---:|---:|---:|
| Každých 5 minut | 667 | 75 | 22 | +28,68 | −30,59 | −24,66 |
| Každých 15 minut | 228 | 62 | 19 | −0,87 | −23,65 | −20,29 |
| Každých 15 minut s posunem 5 minut | 211 | 52 | 18 | +82,55 | −27,40 | −20,05 |
| Každých 15 minut s posunem 10 minut | 228 | 54 | 18 | +53,56 | −25,92 | −19,99 |

Částky jsou v USDC. Sloupec za prosinec je součástí celkového výsledku. V každém účtu vybíráme pro opakované přehrání jeho vlastní tři nejlepší dny. Hlavní varianta dosáhla při tříminutovém zpoždění +11,39 a při horší likviditě +11,27 USDC. Po vynechání tří nejlepších dní vyšlo −20,66 a −45,17 USDC. Od 1. dubna 2026 do konce testu ztratila při běžném plnění 23,51 USDC.

Orientační 95% interval čistého výsledku hlavní varianty při 5 000 výběrech 28denních bloků sahá od −54,15 do +132,58 USDC. Interval rozdílu proti původnímu čtvrthodinovému účtu sahá od −26,87 do +127,28 USDC. Výsledky nepodporují přechod na rychlejší rozhodování.

## Dodatečný rozbor 10. října 2025

Pětiminutový účet ztratil na XRP 23,80 USDC, vydělal na ADA 57,54 a při pozdějším návratu do XRP dalších 5,27 USDC. Celkem za den +39,01 USDC. Při samostatném posunu čtvrthodinové mřížky o pět minut vyšel jediný obchod dne na XRP na +86,43 USDC, více než celý zisk této varianty za 539 dní.

Po zjištění koncentrace jsme dodatečně přehráli všechny účty bez tohoto dne. Změnili jsme také způsob simulace nákupu uvnitř již zpožděné minuty. Všechny případy používají stejná prodejní pravidla. Jde o kontrolu citlivosti, nikoli odhad skutečné dosažitelné ceny.

| Plnění pětiminutového účtu | Celé období | Nový běh bez 10. 10. 2025 |
|---|---:|---:|
| Od začátku plánované minuty | +28,68 | −10,34 |
| Až po prvních 10 sekundách této minuty | +33,16 | −8,22 |
| Poměrně podle nákupního objemu v celé minutě | +24,56 | −9,63 |

Nezávislé přehrání jednotlivých transakcí ověřilo 1 378 obchodů ve 24 hlavních a kontrolních simulacích včetně vynechání tří nejlepších dnů. Posuny nejsou nezávislé vzorky. Výběr nejziskovějšího posunu zpětně by nadhodnotil očekávání.

[Modely a vstupy](reports/clocks102/verified.json) · [Výsledky](reports/clocks102/result.json) · [Obchody](reports/clocks102/trades.csv) · [Kontrola](reports/clocks102/audit.json) · [Citlivost](reports/clocks102/sensitivity.json)
