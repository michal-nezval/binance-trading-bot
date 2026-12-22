# Kde z Česka obchodovat krypto futures

22. prosince 2026 · veřejné zdroje a vlastní měření, dvanáct hlavních tvrzení prošlo druhou kontrolou · nejde o právní ani daňovou radu

**Pro tohoto bota vychází nejlépe Kraken, druhá je OKX.** Obě mají licenci v EU, obchody na vzestup i pokles, rozhraní pro boty a stejné poplatky: 0,02 % za limitní a 0,05 % za tržní pokyn. Kraken má u malých mincí výrazně levnější obchodování.

| Burza | Použitelná pro bota | Kryptoměn | Hlavní důvod |
|---|---|---:|---|
| **Kraken** | ano | asi 147 | nejnižší náklady, pokyny párují klienti mezi sebou |
| **OKX** (X-Perp) | ano, záloha | 171 | mělčí trh, protistranou je sama OKX |
| Backpack EU | možná | 40 až 70 | uvádí Česko, přístup k perpetualům nepotvrzený |
| Revolut X | ne | 4 až 10 | málo mincí, rozhraní pro futures nepotvrzené |
| Coinbase, Bitstamp | zatím ne | asi 24 a 17 | málo mincí, přístup botů z EU nepotvrzený |
| XTB | ne | desítky | bez rozhraní, držení BTC asi 35 % ročně |
| CME přes brokera | ne | asi 9 | jeden kontrakt za stovky až tisíce dolarů |
| Bybit EU, Bitget, Gate | ne | 0 | v EU futures nenabízejí |
| Binance | ne | | aplikace v Česku aktivaci odmítla |

## Náklady na živých knihách

Šest snímků během 40 minut, 22. prosince 2026 kolem 18:40 UTC. Polovina rozpětí a dopad pokynu na jedné straně, bez poplatku:

| | Kraken | OKX |
|---|---:|---:|
| Pokyn za 500 USD, střední mince | 10,4 bodu | 28,5 bodu |
| Mincí s nákladem do 10 bodů | 71 | 34 |
| Levnější z 90 společných mincí | 79 | 11 |
| Portfolio verze 94 obchodovatelné do 10 bodů | 76 % | 52 % |

Bod je setina procenta. Portfolio bota by na Krakenu stálo průměrně 4,8 bodu, což odpovídá předpokladu výzkumu (5). Druhá burza by přidala jen málo. O půlnoci UTC, kdy bot obchoduje, měření zatím chybí.

## Na co pozor

- **Páka.** Burzy dnes dovolují 10×. Evropský úřad ESMA ale v únoru 2026 uvedl, že perpetualy pravděpodobně spadají pod pravidla pro CFD, v Česku tedy nejvýš 2×. Bot potřebuje 1,5×.
- **Ochrana peněz.** Kyperský i maltský garanční fond kryje nejvýš 20 000 eur a jen selhání firmy, ne ztráty z obchodů.
- **Rušení mincí.** Kraken 30. prosince 2026 ruší RUNE, LUNA2, CTSI, CATI, GPS, YFI a MOG.
- **Daně.** Zisk z futures se nejspíš daní jako ostatní příjem (§ 10). Osvobození po třech letech ani do 100 000 Kč se na něj nejspíš nevztahuje. Oficiální české stanovisko jsme nenašli, potvrdit to má daňový poradce.

## Než na Kraken pošlete peníze

1. Dostupnost futures z Česka je ověřená přímo v účtu (22. prosince 2026). Zkontrolujte ještě, že smlouva je s Payward Europe Digital Solutions (CY) Limited, licence CySEC 342/17.
2. Vytvořte klíč pro rozhraní futures s povoleným obchodováním a **zakázaným výběrem**. Klíč nikomu neposílejte ani nevkládejte do chatu.
3. Používejte Kraken Pro, ne jednoduchou aplikaci. V té stojí obchod 0,25 % na každé straně.
4. Nechte vypnutou sjednocenou peněženku, aby ztráta z futures nemohla sáhnout na ostatní peníze.
5. Pošlete malou částku, zkuste nejmenší nákup i prodej a peníze zase vyberte.

Hlavní zdroje: [licence Krakenu](https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated), [podmínky pro EHP](https://support.kraken.com/articles/derivatives-eligibility-requirements-eea), [páka na Krakenu](https://support.kraken.com/articles/derivatives-margin-schedule-and-maximum-leverage-eea), [aplikace a poplatek 0,25 %](https://support.kraken.com/articles/futures-on-the-kraken-app-eea), [OKX X-Perps](https://www.okx.com/en-eu/x-perps), [registr CySEC](https://www.cysec.gov.cy/en-GB/entities/investment-firms/cypriot/45914/). Stránky regulátorů a Coinbase, Bitstamp, Backpack a Revolutu jsme viděli jen jako výtahy z vyhledávače.
