# Ověření opakovaného signálu na dalších 453 dnech

**Čekání na opakovaný signál ve starších datech ztratilo 15,51 USDC.** Nápad ze [studie 129](USDC129.md) neprošel [předem stanoveným testem](plan130.json). Zůstává pouze v historické simulaci.

V období od 29. 4. 2024 do 25. 7. 2025 jsme zachovali výpočet obvyklé reakce altcoinů na společný růst BTC a ETH z předchozích 28 dní. Tyto starší dny jsme již používali v jiných studiích. Pravidlo vzniklo na pozdějších 512 dnech. Chybějících 66 denních archivů jsme doplnili z Binance. U všech 136 potřebných archivů jsme ověřili kontrolní součty a shodu 19 060 314 transakcí s minutovými daty.

Každých pět minut se při splnění podmínek objeví návrh. Varianta s čekáním vyžaduje předchozí návrh ve stejném dni UTC nejvýše 60 minut zpět. Měna se může změnit. Z celkem 170 starších návrhů se jich 74 opakovalo během 31 dní. Každý účet začal s 10 000 USDC a měl nejvýše jednu otevřenou pozici do 125 USDC. Prodej následoval hodinu po signálu nebo při ochranném poklesu o 3 %. V běžném scénáři je prodleva minuta, poplatek 0,1 % a skluz 0,05 % na každé straně.

## Čistý výsledek v USDC

| Pravidlo | Starších 453 dní | Původních 512 dní | Souvislých 965 dní | 965 dní bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Zaostávající měna při každém volném vstupu | −3,42 | −6,22 | −9,65 | −36,07 |
| Zaostávající měna po opakování | −15,51 | +22,66 | +7,13 | −6,68 |
| Nejsilnější měna vůči obvyklé reakci po opakování | −29,52 | +37,43 | +7,84 | −24,07 |

Souvislý účet přenáší kapitál, což mírně ovlivňuje částku nákupu. Po vyřazení tří nejlepších dní každého účtu jsme celou simulaci zopakovali. Výsledky původních dvou pravidel na 512 dnech se přesně shodují se studií 129 ve všech třech scénářích i po vyřazení dní.

Ve starší části vydělalo 15 ze 48 nákupů zaostávající měny po opakování. Hrubá ztráta 5,12 USDC se prohloubila o 6,93 na poplatcích a 3,46 na skluzu. Po vyřazení tří dní činila ztráta 26,58 USDC a zbývalo 28 aktivních dní při požadovaných 30. Při tříminutové prodlevě vyšel celý starší úsek na −0,25 USDC a při horší likviditě na −19,99 USDC.

Za 965 dní od 29. 4. 2024 do 19. 12. 2026 proběhlo 91 obchodů v 66 dnech, z toho 40 ziskových. Maximální propad účtu byl 0,222 %. Čistý výnos +0,071 % za celé období má při 5 000 převzorkováních 28denních bloků orientační 95% interval od −27,79 do +42,87 USDC. Interval nezohledňuje množství zkoušených strategií. Při tříminutové prodlevě vyšlo +14,72 USDC, při horší likviditě −3,09 USDC.

Při samostatném posouzení všech 148 opakovaných návrhů včetně překryvů se stejnou částkou 125 USDC vychází rozdíl mezi zaostávající a nejsilnější měnou +0,134 USDC na návrh s orientačním intervalem od −0,153 do +0,423. Ani výběr měny nemá přesvědčivou výhodu.

## Reprodukce

Spustit v pořadí `history130.py`, `archives130.py`, `tape130.py`, `score130.py` a `audit130.py` v projektovém prostředí po studii 129. [Výsledky](reports/confirm130/result.json) a [kontrola](reports/confirm130/audit.json) jsou lokální. Kontrola samostatně přepočítala signály jinou metodou regrese, ověřila přiřazení 296 alternativ a porovnala denní výsledky s obchody všech 54 simulací.
