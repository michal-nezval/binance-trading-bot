# Má bot při plošném propadu koupit hned, nebo počkat?

**Model zvolil rychlý nákup ve všech 55 situacích.** Ve 33 případech by tak vydělal víc než čekáním, ve 22 méně. Na celém účtu za 993 dní rychlejší vstup snížil čistý zisk z 326,36 na 270,50 USDC. [Podmínky experimentu](plan149.json) nesplněny. Virtuální provoz se nemění.

## Jak vzniklo rozhodnutí

Na osmi párech USDT od 1. 1. 2022 do 30. 3. 2024 jsme každých pět minut hledali pokles alespoň čtyř měn za posledních 15 minut nejméně o 0,5 %. Pro nejvíce zasaženou měnu jsme spočítali rozdíl mezi výsledky dvou nákupů. První má okno od 15. do 60. sekundy, druhý od 60. do 120. sekundy od signálu. Trénink použil minutový odhad ceny vážené objemem, u prvního okna tři čtvrtiny dostupného minutového nákupního objemu. U obou možností následuje rozhodnutí o prodeji po deseti minutách nebo při poklesu o 3 % a minutová prodleva prodeje. Počítáme s poplatkem, skluzem a omezením objemu jako ve [studii 148](USDC148.md).

Získali jsme 12 072 příkladů za 759 dní. Některé příklady se časově překrývají, proto má každý den celkem stejnou váhu. Trénink zahrnuje 608 případů s poklesem vybrané měny alespoň o 3 %. Pouze 52 dní obsahuje shodný první plošný propad čtyř měn o 3 %. Medián poklesu vybrané měny byl v tréninku 1,22 %, v hlavním testu 4,92 %.

Modely využívají 14 ukazatelů včetně vývoje ceny vůči trhu, obratu a převahy kupujících. Vidí pouze uzavřené minuty do signálu. První regrese odhaduje rozdíl čistých zisků dělený limitem 500 a velikostí poklesu. Při kladné hodnotě nakupuje rychle. Druhá odhaduje pravděpodobnost, že rychlejší nákup dopadne lépe. **Ani vysoká pravděpodobnost výhody proti čekání nezaručuje zisk z obchodu.**

## Simulace jednotlivých transakcí USDC

Počáteční účet 10 000 USDC. Test od 1. 4. 2024 do 19. 12. 2026 využívá stejné signály jako [studie 132](USDC132.md), prodej podle [modelu 134](USDC134.md) a minutovou prodlevu prodeje. Každé období začíná s vlastním účtem. Všechny výsledky jsou čisté v USDC. Obě úrovně propadu se překrývají a jejich výsledky nelze sčítat.

| První plošný pokles | Období a podmínky | Čekat minutu | Koupit po 15 s | Rozhoduje model |
|---|---|---:|---:|---:|
| 3 % | 993 dní | +326,36 | +270,50 | +270,50 |
| 3 % | Novějších 539 dní | +96,81 | +78,63 | +78,63 |
| 3 % | 993 dní v zátěži | +271,76 | +195,72 | +195,72 |
| 2 % | 993 dní | −29,62 | +24,13 | +19,33 |
| 2 % | Novějších 539 dní | +36,42 | +6,68 | +6,68 |
| 2 % | 993 dní v zátěži | −89,87 | −58,12 | −66,70 |

Při 3% poklesu se odhady pravděpodobnosti pohybovaly od 54,76 do 65,10 %. Brierovo skóre 0,2413 bylo o něco horší než 0,2408 při stálé tréninkové četnosti 57,10 %. Střední kvadratická chyba odhadu rozdílu dosáhla 0,08686 oproti 0,08609 při předpokladu nulového rozdílu. Pro 2% pokles čekal model jediný den ze 144. Při třech časově oddělených kontrolách na starších USDT zvolil rychlý nákup u 4 096 ze 4 398 případů. Vždy se učil jen na předcházejících datech.

## Jak zavádějící může být trénink na minutách

Dodatečně jsme na 55 hlavních situacích porovnali minutový odhad s jednotlivými transakcemi při **stejném pevném limitu 500 USDC a stejném desetiminutovém prodeji** s ochranou při poklesu. Minutový odhad připsal rychlejšímu vstupu výhodu +17,85 USDC. Jednotlivé transakce ukázaly −34,89 USDC. V šesti případech se obrátilo pořadí obou variant. Velký vliv měla také velikost ztrát. Na ETH 5. 8. 2024 byl rozdíl podle minut −46,20 USDC, podle transakcí −91,04 USDC.

To ukazuje omezení tréninkových dat pro načasování v sekundách. Příčinu chyby samotného modelu tím nelze jednoznačně určit. Další test má smysl s přesným průběhem transakcí už při sestavování tréninkových příkladů. Při tomto srovnání jsme model znovu neladili.

## Reprodukce a kontroly

V projektovém prostředí postupně spustit `timing149.py`, `score149.py` a `audit149.py`. Kontrola zopakovala trénink, ověřila nabídky, časy, výsledky a 3 160 řádků obchodů napříč variantami. Shodovalo se 48 kontrolních výsledků se studií 148 včetně běhů bez tří nejlepších dní.

[Trénink](reports/timing149/fit.json) · [Předpovědi](reports/timing149/predictions.csv) · [Porovnání při stejném limitu](reports/timing149/comparisons.csv) · [Účty](reports/timing149/result.json) · [Kontrola](reports/timing149/audit.json) · [Minuty a transakce](reports/timing149/proxy.csv)
