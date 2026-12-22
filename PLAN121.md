# Plán pokusu 121 · Zajištění přes BTC a ETH

Zapsáno 23. prosince 2026 kolem půlnoci UTC před výpočtem.

## Proč

Bot drží stejně velkou koupenou i prodanou stranu a obojí hledá uvnitř dostupného výběru. Na Krakenu tím vzniká potíž: když tam chybí třeba dobré mince na prodej, musí prodat horší. BTC a ETH přitom mají na Krakenu téměř nulové rozpětí. Trh jde zajistit jimi a zbytek portfolia sestavit jen podle síly signálu.

## Pravidlo

1. Váha mince = skóre ÷ kolísání, sečteno přes čtyři koše jako dosud, celkem 1násobek účtu, jedna mince nejvýš 5 %. Koupená a prodaná strana už nemusí být stejně velké.
2. Zbylá citlivost na trh se vyrovná pozicí v BTC a ETH půl na půl. Na ty se strop 5 % nevztahuje.
3. Potom se vše zmenší tak, aby součet pozic včetně zajištění byl 1násobek.
4. Skóre, vyhlazení i výběr mincí beze změny podle účtu 97EU100C.

## Měření

Kraken, vývoj duben 2022 až prosinec 2024, náklady skutečné rozpětí (před červnem 2023 dosavadní odhad × 1,5). Potvrzení leden 2025 až listopad 2026 jednou. Podmínky jako u [pokusu 120](PLAN120.md), jen ve všech třech letech aspoň dva kladné a propad nejvýš o 2 procentní body horší.
