# Nákupy až po plošném propadu trhu

**Za 414 dní vydělal samostatný účet 94,60 USDC.** Bez tří nejsilnějších dní by ztratil 11,82 USDC. Obchodoval jen ve 14 dnech z požadovaných 30. [Podmínky studie](plan153.json) nesplnil. Jde o vývojovou simulaci na stejné historii, na níž jsme si této souvislosti všimli v [předchozí studii](USDC152.md).

## Pravidlo a postup

Od 1. 11. 2025 do 19. 12. 2026 jsme každých pět minut od 00.20 do 22.15 UTC sledovali osm párů USDC. Když za posledních 15 minut nejméně čtyři aktivní měny klesly alespoň o 2 %, otevřela se možnost nakupovat do konce daného dne. Už při první takové kontrole mohl bot vybrat nejlepší kladný opravený odhad ze studie 152. Po prodeji mohl vybírat znovu. K půlnoci UTC se pravidlo vynulovalo. Žádné modely jsme znovu netrénovali.

Počáteční účet 10 000 USDC. Jeden nákup nejvýše za 500 USDC a 5 % hotovosti. Nejvýše jedna současná pozice. Ochranný prodej při poklesu pozice o 3 %, jinak rozhodnutí o prodeji hodinu od signálu. Prodleva na každé straně jedna minuta, poplatek 0,1 %, skluz 0,05 % a dostupný objem do 1 % skutečných obchodů daného směru. Průběžný propad účtu o 2 % zastaví další vstupy.

## Co přidal model

Každá varianta má vlastní hotovost a pozice. Čisté výsledky v USDC po nákladech.

| Pravidlo | Aktivní dny | Nákupy | Výsledek | Bez 3 nejsilnějších dní |
|---|---:|---:|---:|---:|
| Model 152 bez podmínky výprodeje | 18 | 62 | +39,57 | −66,58 |
| Nejvíce zasažená měna hned při prvním plošném propadu | 45 | 45 | +58,47 | −44,37 |
| Jen první kladný návrh modelu po propadu | 14 | 14 | +67,30 | −37,79 |
| Návrhy modelu po propadu, vždy BTC | 14 | 43 | −4,64 | −47,26 |
| Návrhy modelu po propadu, vždy měna nejvíc zasažená při propadu | 14 | 45 | +87,87 | −10,00 |
| **Návrhy modelu po propadu, měnu volí model** | **14** | **45** | **+94,60** | **−11,82** |

Modelové varianty se změněnou měnou používají stejné časy návrhů. Skutečné vstupy se mohou lišit kvůli časům dokončení prodejů. Při výběru měny přidal model oproti nejvíce zasažené měně v běžných podmínkách 6,73 USDC. Při tříminutové prodlevě naopak zaostal o 29,67 USDC.

Plošný pokles o 2 % nastal ve 45 dnech. V hlavní variantě měl první nákup medián prodlevy od počátku výprodejního signálu přibližně šest minut. Do této doby se započítává i čekání na kladný návrh. Ve dvou etapách od dubna do září 2026 účet neobchodoval vůbec. V ostatních etapách získal postupně 51,33, 23,83 a 19,44 USDC.

## Rozdíl oproti prvnímu odhadu

Při dodatečném rozdělení již provedených obchodů studie 152 připadalo na 44 vstupů po propadu +114,79 USDC. Samostatný účet neotvírá dřívější pozice, takže je ve stejných okamžicích jinak dostupný. Zůstalo 40 společných nákupů, čtyři se neuskutečnily a pět přibylo. Výsledný rozdíl je −20,19 USDC.

## Odolnost výsledku

Hlavní simulace získala před náklady 161,03 USDC, poplatky činily 44,28 a skluz 22,14 USDC. Ze 45 obchodů bylo 24 ziskových, tři nákupy částečné a pět prodejů ochranných. Čistě jde o 0,95 % za celé období, při složeném přepočtu 0,83 % ročně. Největší propad hodnoty účtu při minutovém oceňování byl 0,91 %.

| Změna oproti běžnému provedení | Čistý výsledek | Bez 3 nejsilnějších dní |
|---|---:|---:|
| Tříminutová prodleva | +36,96 | −46,67 |
| Poloviční objem a trojnásobný skluz | +64,48 | −33,86 |
| Obě zhoršení současně | +9,80 | −67,97 |
| Hranice propadu 1,75 % | +84,52 | −21,91 |
| Hranice propadu 2,25 % | +83,75 | −25,49 |
| Hranice propadu 3 % | +79,07 | −5,03 |

Po vynechání 6. 2. 2026, 3. 11. 2025 a 14. 11. 2025 jsme hlavní běh přepočítali od začátku. Ostatní varianty vynechávají vždy své vlastní nejlepší dny. Při převzorkování 28denních bloků vyšel 95% interval rozdílu proti účtu 152 od +7,98 do +129,15 USDC. Proti hotovosti činil −32,97 až +264,31 USDC a proti jednoduchému nákupu po propadu −127,93 až +199,25 USDC. Historie byla použita k návrhu hypotézy. Čtrnáct aktivních dní nestačí pro rozhodnutí o nasazení.

## Reprodukce

Spustit `shock153.py`, `score153.py` a `audit153.py`. První signál jsme ověřili i na datech zkrácených k okamžiku jeho vzniku a porovnali hranice 2 a 3 % se studií 132. Kontrola zopakovala výběr a přepočítala plnění, náklady, propady a zůstatky 56 účtů s 2 028 pokyny včetně opakování.

[Časy propadů](reports/shock153/triggers.csv) · [Pokyny](reports/shock153/orders.csv) · [Denní výsledky](reports/shock153/daily.csv) · [Souhrn](reports/shock153/result.json) · [Kontrola](reports/shock153/audit.json)
