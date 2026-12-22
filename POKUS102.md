# Pokusy 102 a 103 · Verze 94 na Krakenu

22. prosince 2026 · [plán zapsaný předem](PLAN102.md) · výpočet `kraken102.py`

**Verze 94 se na Kraken přenést nedá.** Od dubna 2022 by vydělala 5,7 % ročně místo 15 % na Binance a rok 2026 by skončila ztrátou 4,3 %. Podmínka kladného roku 2026 není splněná.

| Po naměřených nákladech | Kraken | Binance, verze 94 |
|---|---:|---:|
| Duben 2022 až listopad 2026, ročně | +5,7 % | +15,1 % |
| Leden až listopad 2026 | −4,3 % | +5,3 % |
| Největší propad | 12,5 % | 8,9 % |
| Mincí ve výběru, 2026 | 60 | asi 100 |

Po letech na Krakenu: 2022 −3,7 %, 2023 −3,1 %, 2024 +22,4 %, 2025 +17,8 %, 2026 −4,3 %.

## Proč

Na vině není Kraken, ale užší výběr mincí. Stejně omezený výběr by na cenách, financování i nákladech Binance dopadl téměř stejně (2026 −3,3 %). Strategie žije z drobných rozdílů mezi desítkami mincí a nejlepší obchody má často v malých a nových, které Kraken nenabízí. V roce 2026 přinesly chybějící mince asi třetinu hrubého zisku.

Naopak příjemné překvapení jsou náklady. Pokyn za 100 USD stojí na Krakenu včetně půlky rozpětí podle obratu mince asi 2 až 8 bazických bodů a poplatek 0,05 % je stejný jako na Binance.

## Co to znamená

- **Virtuálních účtů se výsledek netýká.** Běží dál beze změny.
- **Pro skutečné peníze v EU zatím verze 94 není použitelná.** Na Binance tam podle sekundárních zdrojů perpetualy nejdou obchodovat a na Krakenu nestačí výběr.
- Je to i varování o verzi 94 samotné: s užším výběrem prodělala ve třech letech z pěti. Její výsledek na šířce trhu závisí víc, než ukázaly zkoušky s náhodnou polovinou koše.

## Pokus 103: dá se bot na užší výběr naučit?

Zkusili jsme dvě předem zapsané úpravy ([plán](PLAN103.md)), výběr jen na dubnu 2022 až prosinci 2024. Postoupit mohla jen varianta v zisku v každém z těchto let.

| Na Krakenu po naměřených nákladech | Ročně | 2022 | 2023 | 2024 | Propad |
|---|---:|---:|---:|---:|---:|
| Verze 94 | +5,1 % | −3,7 % | −3,1 % | +22,4 % | 11,0 % |
| 1. Společné učení (verze 97) | +7,7 % | +0,3 % | −1,8 % | +23,9 % | 8,5 % |
| 2. Pořadí jen mezi dostupnými mincemi | +4,1 % | −4,2 % | −5,1 % | +22,5 % | 14,3 % |

**Neprošla žádná**, roky 2025 a 2026 se proto neotevřely. Společné učení pomohlo i tady, rok 2023 ale zůstal ve ztrátě. Hlavní hypotéza, že pomůže řadit mince jen uvnitř dostupného výběru, se nepotvrdila. Porovnání s celým trhem je naopak užitečné. Úzký výběr tedy nespraví drobná úprava bota, chtělo by to jiný zdroj zisku. Výpočet je v `uzky103.py`.

## Pomohly by jiné burzy?

Kolik z portfolia verze 94 (100 mincí k 21. prosinci 2026) nabízejí burzy dostupné v EU, podle veřejných seznamů z 22. prosince 2026:

| Burza | Kryptoměnových kontraktů | Mincí z portfolia 94 | Podíl expozice |
|---|---:|---:|---:|
| Kraken | asi 150 | 72 | 87 % |
| OKX, X-Perp | 171 | 74 | 87 % |
| Coinbase | 24 | 23 | 36 % |
| Všechny tři dohromady | | 78 | 90 % |

Spojení burz tedy přidá jen šest mincí. OKX má navíc málo obchodů: denní obrat nad 100 000 USD mělo 56 kontraktů ze 171, nad milion 21. X-Perpy běží teprve od dubna 2026, takže je na historii nejde ověřit. U Coinbase jde o veřejný seznam její regulované burzy, nabídka pro EU se může lišit. O Binance si zdroje odporují. Licenci MiCA nemá a část [přehledů z druhé ruky](https://www.zyphe.com/resources/news/binance-mica-licence-eu-lockout-july-2026) tvrdí, že od 1. července 2026 v EU nepřijímá nové obchody. [Hospodářské noviny](https://ai.hn.cz/kontext/698c84619e96e9195eaae54d/regulace-kryptofirem-v-cr-pod-mica) naopak uvádějí, že českým uživatelům obchodovat dovoluje. Pro perpetualy to neplatí: aplikace Binance v Česku 22. prosince 2026 při aktivaci futures hlásila, že v regionu dočasně nejsou dostupné.

## Podmínky pro obyvatele EU

Kraken nabízí deriváty klientům v EHP přes společnost Payward Europe Digital Solutions (CY) Limited s licencí CySEC 342/17. Vyžaduje ověření účtu a dotazník vhodnosti ([stránka Krakenu, 11. prosince 2026](https://support.kraken.com/gb/articles/derivatives-offerings-for-eea-clients)). Evropský regulátor ESMA v únoru 2026 uvedl, že perpetualy pravděpodobně spadají pod pravidla pro CFD, tedy s omezenou pákou pro drobné klienty ([shrnutí CMS](https://cms.law/en/int/regulatory-news/esma-statement-on-identifying-derivatives-within-the-scope-of-the-national-product-intervention-measures-on-cfds)). Dostupnost přímo v Česku jsme neověřili. OKX má v EHP podobný produkt X-Perps, jeho nabídku mincí jsme nezkoumali.

## Omezení

Rozpětí jsme změřili jednou, 22. prosince 2026 kolem 16:20 UTC, a na starší roky se přepočítalo podle obratu. Skutečné sazby Krakenu jsou jen od října 2025, dřív se počítalo se sazbami Binance. Zrušené kontrakty ve výpočtu jsou.
