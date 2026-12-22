# Předpovědi s nejvyšší pravděpodobností růstu

**Výběr podle historického pořadí prodělal ve všech pěti etapách.** Dodatečná podmínka společného signálu na čtyřech měnách přinesla kladné výsledky, které po vynechání několika dní zmizely. Žádné pravidlo z této studie nenasazujeme.

## Předem zvolený test

Pět již natrénovaných klasifikátorů [studie 116](USDC116.md) odhaduje pravděpodobnost, že růst za čtyři hodiny překoná běžné náklady. Každých pět minut vybereme nejvyšší pravděpodobnost mezi osmi měnami. Pro každý model jsme stejným postupem získali 14 100 maxim na předchozích 60 kalibračních dnech. Na test zbývá po kalibraci celý den odstupu. Nakupujeme při překročení 99. percentilu historických maxim a volném účtu. Hranice se po celou etapu nemění. Podíl návrhů v testu tak může být jiný než 1 %.

| Etapa | Hranice | Návrhy | Dny se signálem | Čistý výsledek účtu v USDC |
|---|---:|---:|---:|---:|
| Listopad a prosinec 2025 | 46,68 % | 327 | 29 | −4,60 |
| Leden až březen 2026 | 45,89 % | 141 | 16 | −9,83 |
| Duben až červen 2026 | 47,12 % | 77 | 3 | −5,61 |
| Červenec až září 2026 | 43,29 % | 91 | 12 | −8,80 |
| Říjen až 19. prosinec 2026 | 58,41 % | 765 | 16 | −9,18 |

Dvě časová období začínají každé s 10 000 virtuálními USDC. Při limitu 125 USDC, ochranném výstupu při propadu o 3 % a nejvýše jedné otevřené pozici se do konce března provedlo 71 obchodů za −14,43 USDC. Od dubna se uskutečnilo 61 obchodů za −23,59 USDC. Při tříminutovém zpoždění vyšlo −6,38 a −11,72 USDC, při menší likviditě −17,13 a −25,69 USDC. V obou obdobích 95% interval čistého výsledku při běžném plnění zahrnuje nulu.

V novějším období vycházela vybraná měna u 61 pokynů při pevném limitu v průměru na −0,387 USDC. Ostatních sedm měn ve stejný čas mělo průměr −0,085 USDC. Nejvyšší skóre tedy v tomto vzorku nepřineslo lepší výběr.

## Proč 70,3 % neznamená úspěšnost účtu

Hranici alespoň 60 % jsme začali zkoumat až po výsledcích studie 116. Všechna její překročení jsou soustředěna do 12 dní poslední etapy. Za úspěch cenové předpovědi se zde považuje růst mezi dvěma minutovými cenami o více než 0,30045 %. Výsledek obchodu dále ovlivňuje plnění, ochranný výstup a náklady.

| Co počítáme | Překročení cenové hranice |
|---|---:|
| Každá kvalifikovaná měna a okamžik samostatně | 1 613 z 2 294 (70,31 %) |
| Každý okamžik jednou, v něm průměr kvalifikovaných měn | 53,00 % |
| Jen měna s nejvyšší předpovědí v daný okamžik | 326 z 627 (51,99 %) |
| Jen pokyny při volném účtu | 15 z 31 (48,39 %) |

Většina rozdílu vznikla tím, že původní statistika dávala více váhy okamžikům, kdy podmínku splnilo více měn současně. Po započtení všech podmínek účtu skončilo ziskem 14 z 31 obchodů. Hrubý zisk 5,17 USDC se po nákladech změnil na čistou ztrátu 2,64 USDC.

## Dodatečný průzkum společných signálů

Po zjištění koncentrace jsme zopakovali oba postupy s požadavkem, aby hranici současně splnily alespoň čtyři měny z osmi. K nákupu se dál vybírá jedna měna. Výběr tohoto pravidla už ovlivnily dřívější výsledky.

| Pravidlo a období | Aktivní dny | Obchody | Běžně | Po 3 minutách | Slabší likvidita | Běžně bez 3 nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| Historická hranice do března | 8 | 10 | +0,65 | −0,30 | −0,14 | −14,55 |
| Historická hranice od dubna | 12 | 24 | +3,68 | +9,61 | −2,28 | −12,34 |
| Alespoň 60 % do března | 0 | 0 | 0 | 0 | 0 | 0 |
| Alespoň 60 % od dubna | 7 | 16 | +17,67 | +16,64 | +12,40 | −1,89 |

Výsledky jsou čisté v USDC. Při hranici 60 % bylo osm ze šestnácti obchodů ziskových. Opakování bez 5. prosince přineslo +18,70 USDC. Nejlepšími třemi dny byly 3. prosinec, 30. říjen a 15. listopad. Jen jeden ze sedmi dní se shodoval s daty signálu [strategie 104](USDC104.md). To samo o sobě nedokazuje nezávislost obou strategií.

Další otázkou je, zda je v datech přínos společného signálu i po srovnání s jednoduchým ukazatelem rozkolísanosti a pohybu trhu. Vývojové testy použily stejná data opakovaně. Pro potvrzení je třeba nezávislé období.

## Reprodukce

Na místních datech po studii 116 postupně spustit ve virtuálním prostředí `rank117.py`, `score117.py`, `audit117.py` a `breadth117.py`. Původní plán obsahuje `plan117.json`. Výstupy v `reports/rank117` zahrnují `thresholds.json`, `result.json`, `orders.csv`, `daily.csv`, `audit.json`, `breadth.json` a `breadth.csv`. Každé provedení se ověřuje druhým výpočtem ze záznamů obchodů. Testy spustí `python -m unittest test_rank117`.
