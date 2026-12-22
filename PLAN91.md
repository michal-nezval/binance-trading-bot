# Plán pokusu 91 · Diverzifikovaný trend na širokém koši

Zapsáno 22. prosince 2026 před prvním výpočtem.

## Proč jiný směr

Pokusy 1 až 90 většinou předpovídaly pohyb na hodiny dopředu a držely jednu pozici. Hrubý výnos se pohyboval kolem nuly a náklady kolem 0,30 % na nákup s prodejem ho převážily. Účet 11 v historii vydělával, ale jeho osm měn bylo vybráno zpětně. Na jiné osmici vyšlo 1,53 % ročně.

Hypotéza: **Ceny kryptoměn mají na horizontu dnů až měsíců setrvačnost dost silnou na zaplacení nákladů. Rozložení mezi mnoho měn a délek trendu a velikost pozice podle kolísání zmírní propady.** Opora je v práci [Catching Crypto Trends](https://abarbon.com/papers/catching-crypto-trends) (Zarattini, Pagani, Barbon, 2025).

## Data

- Hodinové svíčky všech párů USDT a USDC z oficiálního archivu Binance včetně zrušených párů.
- Výběr měn smí použít jen obrat a historii známé v okamžiku rozhodnutí. Seznam vyřazuje stablecoiny, fiat, tokenizované zlato, pákové tokeny a obaly jiných měn.
- Vývoj: leden 2019 až prosinec 2024. **Kontrolní období: 1. ledna 2025 až 20. prosince 2026.** Ukládá se do samostatného souboru a otevře se jednou, až budou pravidla zapsaná v Gitu.

## Plnění

- Rozhodnutí z uzavřených svíček, nákup i prodej za průměrnou cenu následující hodiny.
- Běžné náklady: poplatek 0,10 % a skluz 0,05 % na každé straně. Horší: poplatek 0,10 % a skluz 0,20 %. Zpoždění: o dvě hodiny později.
- Nejvýše 1 % obratu dané hodiny. Bez páky, jen nákup a prodej vlastněných mincí. Začátek 10 000.
- Při zrušení páru prodej za poslední cenu s dodatečnou srážkou 2 %.

## Kdy uznat úspěch na kontrolním období

1. Čistý výsledek je kladný při běžných i horších nákladech i při zpoždění.
2. Výsledek je kladný i při obchodování na párech USDC.
3. Největší propad je menší než u držení BTC a menší než 25 %.
4. Účet obchoduje alespoň v polovině týdnů.
5. Uvést výsledek bez tří nejlepších dní, interval z převzorkování a srovnání s držením BTC i s hotovostí. Trendová strategie z velkých pohybů žije, záporný výsledek bez tří nejlepších dní proto sám nezamítá, ale musí být uveden.

Při nesplnění podmínek 1 až 4 se výsledek označí za neúspěch. Kontrolní období už pak nelze použít k ladění jako nedotčené.
