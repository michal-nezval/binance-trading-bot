# Jak vydělávají (a nevydělávají) jiní obchodní boti

Průzkum internetu 23. prosince 2026 · šest směrů a kritik · asi 150 hledání

**Ověřeno** = kritik nebo průzkumník stránku otevřel nebo údaj sám změřil. **Jen z hledání** = známe jen shrnutí z vyhledávače, stránka odsud nešla otevřít.

## Hlavní závěr

Nenašel se žádný bot, u kterého by byl doložený trvalý zisk na malém účtu. Peníze na trhu tečou od ručních obchodníků k tvůrcům trhu a k burzám na poplatcích. Boti, kteří jen přijímají cizí nabídky, jsou jako skupina zhruba na nule.

## Druhy botů

| Druh | Jak vydělává | Co se zjistilo | Zdroj |
|---|---|---|---|
| Grid a dokupování v poklesu | mnoho malých zisků z kolísání | Oblíbená strategie NostalgiaForInfinity ukazovala propad 0 %. Se započtením otevřených ztrát to bylo 35 a 26 %. Sám o sobě grid výhodu nemá. | [zkouška 13 strategií](https://github.com/Daniel766hi/kaggle-compe/pull/23) ověřeno, [grid 58 měsíců](https://dev.to/walid_koussa_0941941b1fdb/grid-trading-bot-backtest-a-fresh-bitcoin-grid-every-month-for-58-months-3n7a) jen z hledání |
| Tvorba trhu | rozdíl mezi nákupem a prodejem | Malí tvůrci žili hlavně z odměn, ne z obchodů. Na Krakenu vydělá průměrný čekající pokyn 0,15 bodu a zaplatí poplatek 2 body. | [Hummingbot](https://raw.githubusercontent.com/hummingbot/hummingbot-site/main/docs/blog/posts/hummingbot-miner-year-1-recap/index.md) ověřeno, Kraken vlastní měření za 3 dny |
| Arbitráž | rozdíly cen mezi trhy | Trojúhelník uvnitř burzy: mezery 2 až 4 body, poplatky kolem 30. Na blockchainech berou zisk velcí hráči. | vlastní měření, [Flashbots](https://collective.flashbots.net/t/to-wait-or-to-probe-arbitrage-competition-on-high-throughput-blockchains/5759) jen z hledání |
| Jazykové modely | model sám rozhoduje o obchodech | V soutěži se skutečnými penězi prodělala většina modelů a velkou část vzaly poplatky. | [Alpha Arena](https://tradingagentstack.com/alpha-arena-results/) jen z hledání |
| Kopírování úspěšných | napodobení nejlepších účtů | Na OKX byli kopírující v zisku jen u 34 % vedoucích obchodníků. | [OKX](https://www.okx.com/api/v5/copytrading/public-lead-traders?instType=SWAP) vlastní měření |
| Rychlé návraty k průměru | stovky malých obchodů denně, držení půl hodiny | Growi HF běží naživo od července 2024. Podle zdroje vychází 21 až 60 % ročně, propad až 32 %. S poplatky malého účtu to nejspíš nevychází. | [sledování účtu](https://tradingstrategy.ai/vaults/growi-hf) jen z hledání |

Velká studie všech obchodů na burze Hyperliquid (březen 2025 až červen 2026): převážně drobní obchodníci ztratili 1,11 miliardy USD, tvůrci trhu získali 208 milionů a automaty přijímající cizí nabídky byly na nule. [Studie](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.AFT.2026.36), jen z hledání.

## Co si z toho vzít pro našeho bota

1. **Každý den porovnat bota s přehráním téhož dne.** [Dokumentace Freqtrade](https://raw.githubusercontent.com/freqtrade/freqtrade/stable/docs/backtesting.md) výslovně píše, že zpětný výpočet zkoušku nanečisto nenahradí. Ověřeno. Od 23. prosince to boti v počítači dělají sami (`kontrola.py`).
2. **Propad počítat i s otevřenými pozicemi.** Děláme, přehrání jde po hodinách.
3. **Hlídat, jestli financování ještě vydělává.** Podle [otevřené studie](https://github.com/OctopusTakopi/funding-rate-alpha) portfolio jen podle sazeb v posledních letech ztrácelo. Ověřeno. Našemu botovi financování v roce 2026 přineslo +6,8 % a ceny +2,0 %, před náklady.
4. **Méně obchodovat je jistější než chytřeji obchodovat.** Úspora nákladů je jistá, předpověď ne.
5. **Jazykový model smí číst a označovat zprávy, ne obchodovat.** A nikdy nesmí mít klíč k burze.

## Čtyři nápady, které se dají rozhodnout rychle

| Nápad | Šance podle kritika | Za jak dlouho | Co by přinesl |
|---|---:|---|---|
| Denní kontrola bota proti přehrání | užitečná odpověď téměř jistá | 14 dní na pozadí | nový zisk ne, odhalí chyby a skutečné náklady |
| Kdo na Krakenu platí tvůrcům trhu | 7 až 10 % | 2 až 3 dny | při úspěchu malý zisk, jinak definitivní konec tématu |
| Hlídač oznámení o rušení mincí a o útocích | 40 % | 2 až 3 dny | **zamítnuto téhož dne:** bot takové mince skoro nedrží ([pokus 149](POKUS149.md)) |
| Dvě knihy na OKX Europe (euro a USDC) | 10 % | 8 dní | nejvýš asi 0,25 až 3,70 EUR denně |

U rušení mincí na Binance podle [jedné zkoušky](https://github.com/allengchour-glitch/aban-news-landing/pull/2638) klesla cena během minuty o 4 % a během půl hodiny o 17 %. Prodej nakrátko přesto neprošel, protože některé mince vyletěly na několikanásobek. Ověřeno, jde ale o zpětný výpočet jednoho autora.

## Čemu se vyhnout

- placeným botům, signálům a videonávodům, které chtějí nasadit cizí kontrakt,
- vkladům do cizích fondů na Hyperliquid a tokenům „AI agentů“,
- závodům v rychlosti,
- plánování skutečných obchodů na Binance: podle zpráv nemá od 1. července 2026 evropskou licenci a v části EU zastavila i spot. Pro Česko se nenašlo nic určitého. Bot odtud jen čte veřejné ceny.
