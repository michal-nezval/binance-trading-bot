# Má cenu kupovat při propadu jediné měny?

**Přidáním 14 nových obchodních dní klesl čistý výsledek hodinové strategie o 128,35 USDC.** Nákup při propadu jedné měny se ve dvou případech uskutečnil deset minut před výrazně výhodnějším nákupem po propadu celého trhu. Ani zbývající nové dny v součtu nevydělaly. Pravidla virtuálních účtů se nemění.

## Podmínky

Od 29. 6. 2025 do 19. 12. 2026 proběhla každých pět minut od 00.20 do 22.15 UTC kontrola osmi měn na Binance USDC. [Plán](plan140.json) požaduje pokles za 15 minut nejméně o 2 % a zaostávání za mediánem ostatních sedmi nejméně o dva procentní body. V dané čtvrthodině musí být na páru obrat alespoň 50 000 USDC. Každý pár musí mít v obou krajních pětiminutových úsecích kladný obrat. Nejvýše tři měny smějí klesnout o 1 % nebo více. Taková situace v okamžiku rozhodnutí nesplňuje ani mírnější podmínku ze [studie 132](USDC132.md).

Při prvním splnění pravidla v daném dni vítězí nejvíce zaostávající měna. Na samostatném kontrolním účtu se ve stejném okamžiku nakupuje BTC. Společný účet přijme první ze dvou signálů, izolovaný nebo plošný propad ze [studie 104](USDC104.md). Všechny účty začaly s 10 000 USDC. Limit je menší z 500 USDC a 5 % hotovosti. Počítáme s jednotlivými transakcemi, poplatkem 0,1 % na každé straně, skluzem a prodlevou podle [studie 135](USDC135.md). Hlavní varianta prodává za hodinu nebo po 3% poklesu. Vedlejší test používá již naučený prodej ze studie 134, trénovaný na plošných propadech.

## Výsledky za 539 dní

Čistý výsledek v USDC. Počet nákupů a výsledek bez tří nejlepších dní platí pro běžné podmínky. Kombinovaná zátěž zahrnuje tříminutovou prodlevu, poloviční dostupný objem a skluz 0,15 % na každé straně.

| Vstup a prodej | Nákupy | Běžně | Bez tří nejlepších dní | Kombinovaná zátěž |
|---|---:|---:|---:|---:|
| Samostatný propad, hodina | 17 | −79,38 | −107,85 | −83,49 |
| BTC ve stejnou chvíli, hodina | 17 | −24,64 | −34,43 | −40,17 |
| Plošný propad, hodina | 20 | +99,43 | +1,96 | −21,33 |
| První z obou, hodina | 34 | −28,92 | −112,62 | −98,68 |
| Samostatný propad, model | 17 | −43,46 | −73,84 | −48,74 |
| Plošný propad, model | 20 | +96,81 | +48,85 | −9,43 |
| První z obou, model | 34 | +7,93 | −40,02 | −44,03 |

Ze 17 samostatných nákupů skončilo při hodinovém prodeji v zisku sedm. Hrubá ztráta činila 63,05 USDC. Dalších 16,34 USDC stály poplatky a skluz. Do 31. 3. 2026 vyšlo +1,63 USDC, od 1. 4. 2026 vyšlo −81,00 USDC. Každé období začalo znovu s počátečním kapitálem.

## Proč společný účet zaostal

Ze 34 obchodních dní jich 14 nově přibylo. Na společném účtu přinesly −38,98 USDC. Při dalších 17 původních signálech se vlivem rozdílné hotovosti změnil výsledek o −0,23 USDC. Zbývající tři dny s oběma signály přinesly rozdíl −89,14 USDC.

| Den | První signál | Společný účet | Čekání na plošný propad |
|---|---|---:|---:|
| 10. 10. 2025 | Plošný propad o 40 minut dříve | −36,47 | −36,52 |
| 22. 8. 2026 | SOL o 10 minut dříve | −47,58 | +24,10 |
| 15. 9. 2026 | XRP o 10 minut dříve | −16,37 | +1,13 |

U SOL vyšla 22. srpna průměrná nákupní cena před náklady na 99,41 USDC. Minutové uzavření na 95,50 vyvolalo v 05.10 UTC ochranný prodej. Plnění od 05.11 vyšlo v průměru na 90,22 USDC. Ztráta po nákladech dosáhla 9,52 % z pozice 500 USDC, tedy přibližně 0,48 % počátečního účtu. Hranice 3 % určuje okamžik rozhodnutí. Konečnou ztrátu ovlivní i další pohyb ceny a dostupný objem.

## Míra jistoty

Orientační 95% interval při společném převzorkování 28denních bloků pro samostatné propady vyšel od −236,24 do +46,70 USDC a pro přidání k plošným propadům od −324,37 do −0,56 USDC. Pouhých 14 nových dní je pod požadovanými 30. Historii jsme používali i v předchozích studiích. Výsledek nedokazuje, že všechny izolované propady budou ztrátové.

V projektovém prostředí spustit `score140.py` a poté `audit140.py`. Výběr kontrolují dva výpočty a přehrání pouze do času signálu. Obě původní varianty plošného propadu souhlasí se studií 135. [Signály](reports/isolated140/signals.csv) · [Výsledky](reports/isolated140/result.json) · [Rozklad a kontrola největší ztráty](reports/isolated140/audit.json)
