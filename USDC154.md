# Přenos časů nákupů na dalších osm párů USDC

**Časování modelu vydělalo na společném účtu 41,25 USDC. Nákup hned po plošném propadu vydělal 39,18 USDC.** Rozdíl 2,07 USDC je při tomto počtu nezávislých dní neprůkazný. Po vyřazení tří nejlepších dní by obě varianty prodělaly. [Podmínky experimentu](plan154.json) nebyly splněny a pravidla běžících účtů se nemění.

## Co jsme přenesli

Použili jsme časové signály [modelu 153](USDC153.md) počítané z původních osmi měn. Po prvním poklesu alespoň čtyř z nich o 2 % za 15 minut mohl model ve zbytku dne každých pět minut rozhodnout o nákupu. Okamžiky kladných návrhů jsme přenesli na osm dalších párů USDC vybraných podle obratu z června 2025 ve [studii 145](USDC145.md). Na nových měnách jsme model netrénovali. Test od 1. 11. 2025 do 19. 12. 2026 probíhá ve stejném časovém období jako předchozí studie.

Začínáme s 10 000 USDC. Při každém návrhu rozdělíme nejvýše 500 USDC a 5 % hotovosti rovnoměrně mezi osm měn. Nevyužitou částku nepřesouváme. Každá pozice má vlastní ochranný prodej při 3% poklesu, nejpozději hodinu od signálu padne rozhodnutí o prodeji. Další nákup je možný po dokončení posledního prodeje. Průběžný propad sledujeme po minutách na součtu všech pozic a hotovosti. Při poklesu o 2 % od maxima se nové nákupy zastaví. Kontrolní účet kupuje stejný koš jednou při prvním plošném propadu dne.

## Výsledky po nákladech v USDC

| Podmínky | Časy modelu | Bez tří nejlepších dní | První plošný propad | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Běžné | +41,25 | −24,30 | +39,18 | −25,35 |
| Tříminutová prodleva | +23,50 | −21,82 | +38,92 | −6,16 |
| Poloviční objem, trojnásobný skluz | +29,20 | −26,38 | +17,98 | −40,17 |
| Obě zhoršení současně | +9,70 | −26,40 | +17,25 | −18,97 |

Běžně vstup i výstup začíná s minutovou prodlevou, poplatkem 0,1 %, skluzem 0,05 % na každé straně a podílem nejvýše 1 % skutečného objemu ve směru objednávky. Každá varianta se po vyřazení svých tří nejsilnějších dní přehrává od začátku.

Model nakupoval ve 14 dnech ze 45, kdy nastal signál. Uskutečnilo se 43 společných nákupů. Z 344 jednotlivých pokynů bylo 234 částečných a 5 se neprovedlo. Využili jsme 53,1 % nabízeného rozpočtu. Hrubý zisk 75,55 USDC snížily poplatky 22,86 a skluz 11,43 USDC. Největší propad hodnoty účtu byl 0,39 %. Výnos při složeném přepočtu činil 0,36 % ročně.

Při převzorkování 28denních bloků vyšel 95% interval rozdílu proti okamžitému nákupu od −63,84 do +71,76 USDC a proti hotovosti od −18,25 do +123,27 USDC. Na původních měnách s výběrem jediné měny modelem činil zisk +94,60 USDC. U obou skupin byly nejlepší stejné tři dny 6. 2. 2026, 3. 11. 2025 a 14. 11. 2025. Závislost na několika výprodejích přetrvává.

## Kontrola po jednotlivých měnách

Každá měna má také vlastní simulovaný účet s limitem 500 USDC na měnu a vlastní dostupností pro další pokyny. Výsledky těchto účtů nelze sčítat jako výnos společného účtu. Výběr nejúspěšnější měny podle této tabulky by využíval budoucí informace.

| Měna | Samostatně | Samostatně bez tří nejlepších dní | Příspěvek ve společném účtu |
|---|---:|---:|---:|
| AAVE | +53,33 | −5,27 | +0,26 |
| LTC | +75,57 | +1,83 | +3,93 |
| NEAR | +121,65 | +21,28 | +11,82 |
| AVAX | +89,66 | +1,27 | +7,23 |
| BCH | +29,81 | −2,50 | +4,59 |
| UNI | +20,19 | +2,81 | +7,44 |
| TRX | −6,01 | −9,60 | −1,65 |
| DOT | +52,61 | −0,97 | +7,63 |

## Data a ověření

Veřejný archiv Binance poskytl 360 denních souborů transakcí a 24 prosincových souborů minutových svíček. Po započtení dříve stažených souborů přibylo přibližně 191 MB včetně kontrolních součtů. U 15 969 822 transakcí jsme ověřili návaznost identifikátorů v rámci dne, časy, počty, objem, ceny a shodu s minutami. Všechny potřebné páry a dny byly dostupné. Časové období je společné, proto více měn nenahrazuje ověření na novějších datech.

Pro zopakování postupně spustit `source154.py`, `basket154.py`, `audit154.py`. První skript stáhne jen chybějící veřejná data. Kontrola zopakovala 32 simulací s 5 923 pokyny včetně opakování. Přepočítala každou jednotlivou pozici a součet hodnoty účtu po minutách.

[Archiv](reports/transfer154/manifest.json) · [Výsledky](reports/transfer154/result.json) · [Pokyny](reports/transfer154/orders.csv) · [Denní výsledky](reports/transfer154/daily.csv) · [Kontrola](reports/transfer154/audit.json)
