# Plán pokusu 138 · Čekající pokyny v knize Binance

Zapsáno 23. prosince 2026 v 8:40 UTC, před stažením dat i před výpočtem prvního výnosu.

## Proč

Dosavadní údaje z Binance popisují obchody, které už proběhly. Archiv `bookDepth` ukazuje opak: kolik nákupních a prodejních pokynů v okolí ceny teprve čeká. Snímek je každých asi 30 vteřin od 1. ledna 2023, zadarmo a včetně zrušených kontraktů. V projektu ho zatím nikdo nepoužil.

**Hypotéza:** když u mince čeká víc nákupních pokynů než obvykle, někdo ji trpělivě kupuje a v dalších dnech předčí ostatní. Žádná studie to pro denní portfolio neukazuje. Oponent dal nápadu šanci jen 7 %. Zkouší se, protože jde o jediný nevyzkoušený druh dat, který máme hned k dispozici.

## Pravidlo

1. Denní průměr logaritmu: čekající nákupy do 2 % od ceny ÷ čekající prodeje do 2 % od ceny, v dolarech. Den platí, když má aspoň polovinu obvyklých snímků (1 440).
2. Signál = průměr za 7 dní (aspoň 5 platných) minus průměr předchozích 56 dní (aspoň 28 platných). Víc nákupů než obvykle je plus, znaménko se nesmí otočit.
3. Očištění o výnos za 7 a 30 dní a růst obratu, pořadí v koši a čtvrtina skóre. Přesně jako u signálu Coinbase v [pokusu 109](PLAN109.md).

Jediná varianta. Jiná pásma ani okna se nepočítají.

## Vývoj: 6. března 2023 až 31. prosince 2024

Binance proti verzi 97 a Kraken proti účtu 97EU100C se skutečným rozpětím. Postoupí, když je při stejném kolísání:

1. na Binance lepší aspoň o 1,5 % ročně, kladný i při horších nákladech, kladný v roce 2023 i 2024 a náhoda je pod 5 %,
2. na Krakenu kladný při rozpětí × 1 i × 1,5. Když tohle nesplní, týká se případný úspěch jen Binance.

## Potvrzení: leden 2025 až listopad 2026, jednou

Data se stáhnou až po úspěšném vývoji. Žádá se aspoň +1,5 % ročně při běžných nákladech, kladný rozdíl při horších, kladný rok 2025 i 2026 a náhoda pod 15 %.

Úspěch vede jen k novému virtuálnímu účtu.
