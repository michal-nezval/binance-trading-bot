# Pokus 104 · Tvorba trhu a rychlé obchody na Krakenu

22. prosince 2026 · [plán zapsaný předem](PLAN104.md) · výpočet `trh104.py`, živé nahrávání `nahravac104.py`

**Neprošlo. Z domácího počítače se na rozpětí Krakenu vydělat nedá.** Zkušební období se neotevřelo.

## Tvorba trhu

Bot nabízel nákup i prodej kolem ceny ze spotu Binance. Simulace použila všechny veřejné obchody Krakenu na milisekundu, 127 mincí a 12 náhodných dní z ledna až září 2026. Účet 10 000 USD.

| Rozpětí na každou stranu | Zpoždění | Zisk za 12 dní | Ziskových dní | Vyplnění denně |
|---:|---:|---:|---:|---:|
| 5 bodů | 2 s | −19 375 USD | 0 | 20 637 |
| 10 bodů | 2 s | −10 166 USD | 0 | 9 663 |
| 20 bodů | 2 s | −4 233 USD | 0 | 3 740 |
| 40 bodů | 2 s | −1 076 USD | 4 | 1 227 |
| 5 bodů | 5 s | −22 235 USD | 0 | 22 745 |
| 10 bodů | 5 s | −12 458 USD | 0 | 11 215 |
| 20 bodů | 5 s | −5 709 USD | 0 | 4 462 |
| 40 bodů | 5 s | −1 779 USD | 3 | 1 446 |

Kdo na Krakenu přijímá nabídky, bývá rychlejší než my. Obchod přijde často právě tehdy, když se cena na velkém trhu už pohnula a naše nabídka je o pár vteřin pozadu. Do minuty je proto vyplněný pokyn při rozpětí do 20 bodů průměrně 6 až 9 bazických bodů ve ztrátě. Při 40 bodech je po minutě ještě mírně v plusu, zásoby se ale nedaří včas prodat a dny končí ztrátou. Úzké rozpětí by za 12 dní prodělalo víc než celý účet.

## Opačná strana: brát zaostalé nabídky

Čtvrthodina živého nahrávání po třech vteřinách ukázala, že nabídky Krakenu za velkým trhem občas zaostanou o víc než 10 bazických bodů. Vydělat se na tom nedalo: než přijde další snímek, zůstane po rozpětí a dvou poplatcích průměrně 26 až 54 bodů ztráty. Vzorek je krátký a z klidné doby, rozdíl je ale příliš velký na to, aby ho delší měření otočilo.

## Závěr

Rychlé strategie patří firmám se servery přímo u burzy. Verze pro EU musí stát na pomalejším zdroji zisku, kde na vteřinách nezáleží.
