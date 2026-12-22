# Plán pokusu 120 · Mince podle skutečného rozpětí, ne podle obratu

Zapsáno 23. prosince 2026 kolem půlnoci UTC před výpočtem.

## Proč

Pokus 102 ukázal, že krakenský bot zaostává za verzí na Binance hlavně kvůli užšímu výběru mincí. Dnešní pravidlo pustí jen mince s mediánem obratu nad 100 000 USD denně. To je hranice pro velké účty. Se 100 USD se posílají pokyny za pár dolarů a rozhoduje jen to, jak široké je rozpětí. Pokus 116 zjistil, že Kraken historii rozpětí zveřejňuje.

## Pravidlo

Mince se smí obchodovat, když

1. má kontrakt na Krakenu a v každém z posledních tří dnů se s ní obchodovalo,
2. medián polovičního rozpětí za posledních 30 dní (poslední snímek před půlnocí UTC, aspoň 20 hodnot) je nejvýš **15 bazických bodů**,
3. včerejší snímek má obě strany knihy a poloviční rozpětí nejvýš 50 bodů (ochrana před prázdnou knihou, viz XPL v prosinci 2025).

Hranice obratu se ruší. Všechno ostatní zůstává podle účtu 97EU100C. Sousedé jen pro stálost: 10 a 25 bodů.

## Měření

- Náklad je skutečné poloviční rozpětí mince toho dne a poplatek 0,05 %. Srovnání je dnešní pravidlo se stejnými náklady.
- Vývoj červenec 2023 až prosinec 2024. Dřív historie rozpětí není.
- Potvrzení leden 2025 až listopad 2026, jednou.

Postoupí, když je při stejném kolísání lepší než dnešní pravidlo, v obou letech, i se skluzem o polovinu vyšším, náhoda pod 10 % po vynásobení dvěma (spolu s pokusem 121) a přínos nestojí na třech mincích ani na jednom měsíci.
