# Má smysl prodat dřív?

**První naučený výstup ze čtyřhodinových obchodů výsledek nezlepšil.** V hlavním testu na 14 obchodech model žádný prodej neuspíšil. Když jsme dodatečně vypustili požadavek na pravděpodobnost nad 50 %, uspíšil jich 12 a čistý výsledek klesl z +20,53 na −2,52 USDC. Dosavadní pravidla na virtuálních účtech zůstávají beze změny.

## Co se model učil

Každých pět minut se ptá, zda by okamžitý pokyn k prodeji vynesl víc než čekání na původní výstup za čtyři hodiny od nákupu nebo na dřívější ochranný prodej při poklesu o 3 %. Pokud zbývají třeba dvě hodiny, porovnává prodej teď s čekáním po tuto zbývající dobu. I ztrátový prodej může být správnou volbou, pokud čekání ztrátu prohloubí.

Pro každou hypotetickou nákupní příležitost jsme předem vylosovali jednu kontrolu po 5 až 235 minutách. Do učení vstoupily jen pozice stále otevřené v danou chvíli. Hodnotou příkladu je rozdíl čistých částek za stejné množství měny dělený skutečně zaplacenou částkou. Vstupy obsahují 107 tržních ukazatelů včetně knihy objednávek a osm údajů o pozici včetně stáří, naplněné části objednávky, vývoje od nákupu a vzdálenosti od ochranné hranice.

V každé z pěti časových etap jsme natrénovali dva modely. Jeden odhaduje pravděpodobnost, že prodej teď vyjde lépe, druhý očekávaný rozdíl. Mezi tréninkem, 60 dny kalibrace a pozdějším testem je vždy den odstupu. Nejnovější dvojice využila 703 569 tréninkových příkladů. Podle [plánu](plan123.json) musí být pro dřívější prodej současně pravděpodobnost nad 50 % a očekávaný rozdíl kladný. Variantu jen s kladným rozdílem jsme přidali po zjištění, že poslední etapa přes 50 % neprošla.

## Stejné nákupy, různé prodeje

Od 1. listopadu 2025 do 19. prosince 2026 jsme zachovali nákupy z [pokusu 122](USDC122.md), vždy včetně času, rozpočtu a skutečně nasimulovaného množství. Při dřívějším prodeji se uvolněné peníze znovu nepoužijí na další nákup navíc. Každý sloupec ukazuje součet čistých výsledků v USDC při běžném plnění včetně poplatků a skluzu. Prodej při poklesu o 3 % má vždy přednost.

| Nákupy | Vyplněno | Za 4 h | Za 1 h | Za 5 min | Obě podmínky | Jen očekávaný rozdíl |
|---|---:|---:|---:|---:|---:|---:|
| 107 ukazatelů, přísné | 14 | +20,53 | +2,91 | −5,14 | +20,53 | −2,52 |
| 107 ukazatelů, běžné | 16 | +17,67 | +2,06 | −4,11 | +17,67 | −1,84 |
| 62 ukazatelů, přísné | 20 | +2,76 | −3,71 | −4,55 | +2,76 | −4,18 |
| 62 ukazatelů, běžné | 26 | +3,20 | −9,50 | −8,02 | +3,20 | −9,09 |
| Samostatná kontrola v poledne UTC | 398 | −41,94 | −55,79 | −67,96 | −57,25 | −56,03 |

U 62 ukazatelů zahrnujeme i společné dny před dubnem. V běžné variantě tehdy proběhl jeden ztrátový obchod. Čtyři sady nákupů se překrývají. Hlavní přísná varianta se 107 ukazateli obchodovala pouze v šesti dnech. Při tříminutovém zpoždění zde přinesly obě podmínky +14,87 a samotný očekávaný rozdíl −4,38 USDC. Při menší likviditě a vyšším skluzu byly výsledky +15,95 a −3,82 USDC.

## Kde se zisk ztratil

Během 543 kontrol hlavních 14 pozic se odhadovaná pravděpodobnost výhodnějšího prodeje pohybovala mezi 47,68 a 49,08 %. Při použití pouze druhého modelu klesl medián doby od nákupního signálu do rozhodnutí o prodeji z 240 na 10 minut. Ze 12 urychlených prodejů čtyři pomohly. Zpětně lze ztrátu rozdělit podle toho, jak by dopadlo původní pravidlo.

| Původní výstup | Obchodů | Původní výsledek | Jen očekávaný rozdíl | Změna |
|---|---:|---:|---:|---:|
| Ochranný prodej | 4 | −13,87 | −5,22 | +8,64 |
| Uplynutí čtyř hodin | 10 | +34,40 | +2,70 | −31,69 |

Rozdíly vycházejí z nezaokrouhlených částek. Důvod budoucího ukončení obchodu v okamžiku rozhodnutí neznáme. Dělení proto slouží pouze k vysvětlení výsledku.

## Širší kontrola

- Z 721 429 testovacích příkladů držených pozic by pravidlo doporučilo prodej 210 231krát. Výhodnější by byl v 49,76 % těchto případů. Průměrná kvadratická chyba pravděpodobnosti činila 0,25052 proti 0,25045 při použití samotné četnosti z kalibračního období. Příklady se časově překrývají.
- Samostatně jsme každý den ve 12.00 UTC simulovali pokus o nákup nejslabší měny za poslední hodinu za 125 USDC. Z 414 pokusů se vyplnilo 398. Jde o kontrolu prodejů napříč trhem. Použití obou podmínek uspíšilo 284 prodejů. Pomohlo ve 139 případech. Proti čtyřem hodinám vyšel rozdíl −15,30 USDC s 95% intervalem od −62,46 do +29,69 při 5 000 výběrech 28denních bloků. Výsledek je nejistý.
- Při původním výstupu v polední kontrole připadalo −69,67 USDC na 37 ochranných prodejů a +27,72 na 361 zbývajících obchodů. Samotný odhad rozdílu změnil výsledky na −10,72 a −45,32 USDC. I tady se ztrácí příliš mnoho z případných zotavení.

**Další otázka** — Lze už během držení z dosud známých dat odhadnout riziko ochranného prodeje i hodnotu případného zotavení? Případné nové pravidlo musí zlepšit celkový výsledek se stejnými nákupy. Samotný počet odvrácených ochranných prodejů by odměňoval i okamžité uzavření všech obchodů.

## Ověření

V prostředí projektu postupně spustit `seller123.py`, `replay123.py`, `ev123.py`, `score123.py` a `audit123.py`. Při přehrání kontrolujeme plnění druhým průchodem jednotlivých transakcí. Ze známých cen a nákupů jsme nezávisle sestavili vstupy pro všech 30 420 dosažených rozhodnutí a zopakovali předpovědi. Celkem bylo 1 471 pokusů o nákup napříč různými scénáři a překrývajícími se sadami, včetně nevyplněných pokusů. Podmínky pro nasazení nebyly splněny.

[Modely](reports/seller123/fit.json) · [Výsledky](reports/seller123/result.json) · [Plnění](reports/seller123/replay.csv) · [Rozhodnutí](reports/seller123/decisions.csv) · [Ověření](reports/seller123/audit.json)
