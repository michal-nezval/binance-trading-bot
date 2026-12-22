# Plán pokusu 109 · Data, která nejsou z Binance

Zapsáno 22. prosince 2026 před výpočtem prvního výsledku.

## Proč

Všech 117 dosavadních variant vycházelo z obchodování na Binance a z cen Krakenu. Pokus 108 ukázal, že na druhu modelu nezáleží. Zlepšit bota mohou jen údaje, které v těchto cenách nejsou.

## Směry

U každého je předem dané znaménko i výpočet. Hlavní varianta je jedna na směr, vybírat se nesmí.

| | Směr | Hlavní signál | Čekáme |
|---|---|---|---|
| R | Kde se kupuje: USA | podíl Coinbase na obratu za 7 dní proti předchozím 56 dnům | roste podíl, roste cena |
| K | Kde se kupuje: Korea | totéž pro burzu Upbit | roste podíl, cena se vrátí dolů |
| S | Přibývání mincí | růst množství mincí v oběhu za 90 dní | víc nových mincí, nižší výnos |
| F | Skutečné využití | růst poplatků a obratu protokolů a stablecoinů na řetězci, 14 dní proti předchozím 56 | roste využití, roste cena |
| W | Zájem lidí | návštěvy článku na Wikipedii za 7 dní proti mediánu předchozích 56 | roste zájem, roste cena |

Ke směrům R a K patří po jedné vedlejší variantě: cenová prémie na dané burze proti Binance (průměr 7 dní, bez společné složky dne), se stejným znaménkem jako hlavní signál.

Nakonec varianta **„vše“**: průměr hlavních signálů všech směrů, u kterých jsou data, bez ohledu na jejich výsledek.

## Výpočet

- Obrat na jiné burze se dělí obratem perpetualu na Binance. Podíly a růsty se logaritmují.
- Každý signál se v každém dni očistí o to, co bot už zná: pořadí výnosu za 7 a 30 dní a růst obratu na Binance (regrese pořadí v koši). Zkouší se jen zbytek.
- Mince bez údaje dostane střed pořadí, tedy žádný názor.
- Data ze směrů S, F a W se použijí nejdřív za dva dny po skončení dne, kterého se týkají. Burzovní svíčky jsou známé hned po půlnoci.
- Signál tvoří čtvrtinu skóre verze 94, stejně jako v pokusech 95 A a B. Portfolio, neutralita, vyhlazení i náklady zůstávají.

## Kdy varianta postoupí

1. V letech 2021 až 2024 je při stejném kolísání lepší než verze 94 při běžných i horších nákladech a aspoň ve třech letech ze čtyř.
2. Náhoda po vynásobení počtem hlavních variant (nejvýš šest) je pod 10 %.
3. Přínos nestojí na jednom měsíci ani na třech mincích.
4. Přepočet nezávislým oponentem včetně kontroly, jestli se údaje zpětně nepřepisují.

Potom zmrazení a jediný pohled na roky 2025 a 2026. Do té doby se data po 31. prosinci 2024 nestahují.

## Co výsledek předem oslabuje

- Mince zrušené na jiné burze v jejích datech často chybějí. Srovnává se tedy jen mezi přeživšími.
- Tržby protokolů a množství mincí se zpětně doplňují. Dobrý výsledek je proto horní odhad a potvrdit ho může jen vlastní sběr od dneška.
- Průzkum literatury našel jen slabé nebo rozporné důkazy. Čekám spíš, že neprojde nic.
