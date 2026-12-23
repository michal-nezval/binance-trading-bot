# Plán pokusu 140 · Hodnota mince podle skutečného používání

Zapsáno 23. prosince 2026 v 8:49 UTC, před výpočtem prvního výnosu.

**Hypotéza:** mince levná vzhledem k počtu lidí, kteří ji používají, a k poplatkům, které na ní platí, předčí ty drahé. Akademické práce (Cong, Karolyi, Tang a Zhao) to pro celý trh potvrzují, pro velké mince po nákladech to neukázal nikdo. Pokus 109 měřil jen růst používání, ne poměr k ceně.

**Pravidlo, jediná varianta:**

1. Adresy = 30denní průměr aktivních adres ÷ 30denní průměr tržní hodnoty (Coin Metrics).
2. Poplatky = 30denní součet poplatků ÷ tržní hodnota (DefiLlama).
3. Data aspoň dva dny stará. Pořadí zvlášť mezi mincemi s vlastním řetězcem a zvlášť mezi tokeny, signál je průměr dostupných pořadí. Levnější je plus.
4. Očištění o dosavadní skóre, výnos za 30 dní a obrat. Mince bez údajů má neutrální hodnotu, čtvrtina skóre. Když má údaj méně než 20 mincí koše, signál se ten den nepoužije.

**Vývoj:** Binance 2021 až 2024 proti verzi 97 a Kraken duben 2022 až prosinec 2024 proti 97EU100C. Postoupí při rozdílu aspoň +1,5 % ročně na Binance při stejném kolísání, kladném aspoň ve třech letech ze čtyř, při horších nákladech i bez tří nejlepších mincí a s náhodou pod 10 %. Kraken se vypíše a musí být kladný, jinak se úspěch týká jen Binance.

**Potvrzení:** leden 2025 až listopad 2026 jednou, aspoň +1,5 % ročně a oba roky kladné.

## Oprava dat po neúspěšném vývoji, zapsáno v 9:20 UTC před otevřením let 2025 a 2026

První výpočet vývojem **neprošel**: +0,4 % ročně, náhoda 40 %. Nezávislý oponent potom našel chybu ve vstupních datech. Tabulka z pokusu 109 obsahuje u mincí s vlastním řetězcem jen poplatky aplikací a chybí v ní poplatky za samotné převody. Bitcoin v ní má 8 tisíc dolarů denně místo 768 tisíc, Tron 26 dolarů místo 1,2 milionu. Plán přitom mluví o poplatcích, které lidé na minci platí.

**Oprava, jediná verze:** poplatky mince s vlastní sítí = poplatky aplikací + poplatky sítě za převody (DefiLlama). Mince, která dosud žádnou řadu neměla, dostane poplatky své sítě. Všechno ostatní zůstává. Pravidlo oponent zapsal před výpočtem opraveného výnosu.

**Opravený vývoj na Binance:** +2,2 % ročně, roky +8,0 / +1,1 / +1,4 / −1,5 %, při horších nákladech +2,3 %, bez tří nejlepších mincí +0,1 %, náhoda 9 %. Všech pět podmínek splnil, dvě z nich jen těsně. Na Krakenu zůstává ztráta −1,7 % ročně, případný úspěch se tedy týká jen virtuálního účtu na Binance.

Nápad se měřil dvakrát, podruhé až po neúspěchu. Podmínky potvrzení se proto **zpřísňují**. Leden 2025 až listopad 2026 se na Binance otevře jednou a musí platit všechno:

1. rozdíl aspoň +1,5 % ročně při stejném kolísání, kladný i při horších nákladech,
2. rok 2025 i 2026 kladný,
3. náhoda pod 15 %,
4. kladný výsledek i bez tří nejlepších mincí.

Nové mince z let 2025 a 2026 se přiřadí stejným pravidlem: symbol v seznamu řetězců DefiLlama znamená vlastní síť, jinak jde o token.
