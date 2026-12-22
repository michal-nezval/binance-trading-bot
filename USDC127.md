# Pomůže rychlejší reakce při propadu?

**Po nákupu 15 sekund od prvního prodeje pod hranicí propadu skončil účet za 539 dní ve ztrátě 26,76 USDC.** Nákup minutu po konci pětiminutového úseku vydělal 67,53 USDC. Po vyřazení tří nejlepších dní obě varianty ztrácely. Zatím nemáme podklad pro změnu provozních pravidel.

## Stejné příležitosti, odlišné načasování

Zachovali jsme 119 událostí z běžného scénáře [pokusu 126](USDC126.md) na osmi měnách od 29. června 2025 do 19. prosince 2026. Podle [plánu 127](plan127.json) jsme porovnali dva okamžiky vzniku signálu.

- **První prodej pod hranicí** využívá čas první transakce iniciované prodávajícím pod cenou přibližně o 3 % nižší než poslední známá cena na začátku pětiminutového úseku. Platí původní podmínka aktivace po minutě. Na celkový objem ani konec minuty se nečeká.
- **Konec úseku** vyhodnocuje stejnou událost až na následující pětiminutové hranici.

Od příslušného signálu se odpočítá prodleva. Během následujících 60 sekund se na nákup využívá nejvýše 1 % skutečného nákupního obratu, do 125 USDC na měnu. Při překročení hranice minuty se ochranný prodej vyhodnocuje pouze z dosud vyplněného množství a jeho průměrné ceny. Pokles zavírací ceny o 3 % ruší zbytek nákupu a vyvolá prodej. Nejzazší rozhodnutí o prodeji zůstává hodinu od začátku původního úseku. Simulujeme stejný účet s 10 000 USDC, náklady a souběžnými pozicemi jako ve studii 126.

## Výsledky po nákladech v USDC

| Signál | Prodleva nákupu | Prodleva prodeje | Ochranné prodeje | Celkem | Bez 3 nejlepších dní |
|---|---:|---:|---:|---:|---:|
| První prodej pod hranicí | 15 s | 60 s | 26 | −26,76 | −99,80 |
| První prodej pod hranicí | 15 s | 15 s | 26 | −13,50 | −84,70 |
| První prodej pod hranicí | 60 s | 60 s | 24 | −17,74 | −78,00 |
| Konec úseku | 15 s | 60 s | 22 | −26,73 | −78,46 |
| Konec úseku | 60 s | 60 s | 13 | +67,53 | −23,35 |
| Konec úseku | 60 s | 15 s | 13 | +74,48 | −15,33 |
| Konec úseku | 180 s | 60 s | 16 | −23,90 | −55,73 |
| Konec úseku | 60 s | 180 s | 13 | +25,81 | −68,21 |
| Konec úseku | 180 s | 180 s | 16 | −17,66 | −53,42 |

Hlavní varianta v prvním řádku uzavřela 71 ze 119 obchodů se ziskem. Před náklady vydělala 17,51 USDC. Poplatky vyšly na 29,52 a skluz na 14,76 USDC. Maximální propad účtu byl 0,75 %. Do konce března 2026 činil výsledek +14,55 USDC, od dubna −41,32 USDC. Při snížené likviditě a vyšším skluzu činila celková ztráta 55,80 USDC.

Při stejných prodlevách 15 sekund na nákup a 60 sekund na prodej změnil samotný dřívější signál celkový výsledek o −0,04 USDC. Rozdíl proti původnímu nákupu minutu po konci úseku byl −94,30 USDC. Hlavní varianta dopadla lépe ve 25 ze 42 obchodních dní. Dne 22. srpna 2026 však zaostala o 92,16 USDC. Bez tohoto dne činí rozdíl −2,13 USDC. Přibližný 95% interval celého rozdílu při párovém výběru 28denních bloků je −311,62 až +55,44 USDC.

Prodloužení prodlevy z jedné na tři minuty u původního nákupu po konci úseku zhoršilo výsledek o 91,43 USDC, pokud se zpomalil jen nákup, a o 41,73 USDC, pokud se zpomalil jen prodej. Zpomalení obou stran současně znamenalo změnu −85,20 USDC. Jiná vstupní cena mění i okamžik ochranného prodeje, takže jednotlivé vlivy nelze jednoduše sčítat.

## Dodatečná kontrola citlivosti na sekundy

Po hlavním testu jsme pro nákup po konci úseku vyzkoušeli každou celou sekundu prodlevy od 30 do 90 sekund. Prodleva prodeje zůstala 60 sekund. Všechny varianty používají stejné události a v každém běhu stejnou prodlevu po celou historii.

| Rozsah nákupní prodlevy | Ziskové varianty | Průměrný výsledek | Ziskové po vynechání vlastních 3 nejlepších dní |
|---|---:|---:|---:|
| 55 až 65 sekund | 11 z 11 | +58,54 | 0 z 11 |
| 45 až 75 sekund | 31 z 31 | +61,52 | 0 z 31 |
| 30 až 90 sekund | 58 z 61 | +59,88 | 0 z 61 |

Posun ze 60 na 61 sekund snížil čistý výsledek z +67,53 na +36,03 USDC. Dne 6. února 2026 se na LINK změnil výsledek z +10,13 na −3,11 USDC a na DOGE z +8,97 na −3,35 USDC. V obou případech se zvýšila vstupní cena a s ní i ochranná hranice. Rozhodnutí o prodeji se posunulo z 1.10 na 0.20 UTC. Jde o zpětné vysvětlení citlivosti, nikoli odhad optimální sekundy. Průměr přes 61 variant má 95% interval od −96,10 do +210,67 USDC a po vynechání nejlepších dní jednotlivých variant dosáhl −29,57 USDC.

## Reprodukce

Spustit `score127.py`, `audit127.py` a `jitter127.py` v projektovém prostředí. Výpočet nad jednotlivými transakcemi jsme porovnali s vyhledáváním v kumulovaných objemech. Zkontrolovali jsme 1 785 pokusů o obchod, 90 účetních simulací a dalších 7 259 pokusů při ověřování citlivosti. Původní běžný i zpomalený účet odpovídají studii 126. Jde o opakovaně použitá historická data. Žádné skutečné pokyny nevznikly.

[Výsledky](reports/seconds127/result.json) · [Časy transakcí](reports/seconds127/alternatives.csv) · [Kontrola](reports/seconds127/audit.json) · [Citlivost](reports/seconds127/jitter.csv)
