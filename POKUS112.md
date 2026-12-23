# Pokusy 112 až 136 · Noční hledání, jak zlepšit bota na Krakenu

Noc na 23. prosince 2026 · plány zapsané předem v [PLAN112.md](PLAN112.md) až [PLAN136.md](PLAN136.md)

Každý pokus měl pravidla i podmínky uložené dřív, než se spočítal první výnos. Roky 2025 a 2026 se otevíraly jen u toho, co prošlo vývojem.

## Jak je na tom dnešní bot po opravě nákladů

Kraken zveřejňuje historii nejlepších cen v knize pokynů. Dosavadní výpočty odhadovaly rozpětí z jediného odpoledne, teď se použilo skutečné rozpětí každé mince a dne (pokus 116). Zároveň se opravila chyba v datech o financování: veřejné sazby Krakenu začínají až 17. prosince 2025, výpočet s nimi ale počítal od října a několik týdnů účtoval nulu.

| Účet 97EU100C, bez násobku pozic | 2022 od dubna | 2023 | 2024 | 2025 | 2026 do listopadu | Ročně | Největší propad |
|---|---:|---:|---:|---:|---:|---:|---:|
| Se skutečnými náklady | +2,5 % | +1,4 % | +24,5 % | +23,9 % | −2,6 % | **+10,2 %** | 10,8 % |

**Dřívější výsledky byly nadhodnocené jen o 0,3 % ročně.** Slabé roky 2023 a 2026 nezpůsobují náklady. Před prosincem 2025 se pořád počítá se sazbami z Binance.

## Co se zkoušelo

| Pokus | Myšlenka | Výsledek | Závěr |
|---|---|---|---|
| 112 | Vybírat mince podle sazeb Krakenu | první pololetí 2026 +9 % ročně jako přísada a +22 % samostatně, druhé pololetí −1,6 % a −10,5 % | neprošel potvrzením |
| 113 | Limitní pokyny místo tržních | historie −11 bodů na pokyn (po opravě o přísnost metody asi −6), živě za celou noc +0,5 bodu, plán žádal +2 | neprošel |
| 114 | Krátká pozice po uvedení na Coinbase | +4,5 % ročně, ale náhoda 20 % | neprošel |
| 114 | Krátká pozice po zrušení na Coinbase | jen 10 událostí | neprošel |
| 115 | Stromy se všemi údaji najednou | proti verzi 97 −3,5 % ročně | neprošel |
| 116 | Obchodovat ve 3:13 UTC místo v 0:13 | o 0,7 bodu na obchod dráž | neprošel |
| 117 | Jen ta část sazeb, která je navíc na Krakenu | +2,1 % ročně, náhoda 31 % | neprošel |
| 118 | Převaha agresivních nákupů na Krakenu | −1,4 % ročně | neprošel |
| 119 | Krátká pozice po uvedení na Upbitu | 36 událostí, plán žádal 40 | nespočítáno |
| 120 | Vybírat mince podle rozpětí místo obratu | 71 mincí místo 45, −5,0 % ročně | neprošel |
| 121 | Zajištění přes BTC a ETH | −1,1 % ročně, větší propad | neprošel |
| 122 | Koše až do 160 mincí | Binance +1,3 % ročně, náhoda 16 %, Kraken +0,1 % | neprošel |
| 123 | Krátká pozice v nových mincích na Krakenu | vývoj +2,5 % ročně, roky 2025 a 2026 jen +0,4 % a bota by nezlepšila | neprošel potvrzením |
| 124 | Krátká pozice po otevření kontraktu na Krakenu u starší mince | −1,4 % ročně | neprošel |
| 125 | Rostoucí cena půjčení mince na OKX | +0,3 % ročně, náhoda 41 % | neprošel |
| 126 | Přeučovat model každý měsíc | Binance +0,7 % ročně, náhoda 24 %, Kraken −0,8 % | neprošel |
| 127 | Nahradit chybějící mince podobnými | −0,1 % ročně | neprošel |
| 129 | Počkat s tržním pokynem na chvíli, kdy je Kraken levnější | noční živá data, 658 pokynů: úspora 1,0 bodu na pokyn, plán žádal 1,5 | neprošel |
| 130 | Levné mince obchodovat rychleji, drahé pomaleji | vývoj +0,5 % ročně, roky 2025 a 2026 −0,3 % | neprošel potvrzením |
| 131 | Proti davu na Krakenu (poměr nakoupených a prodaných účtů) | +2,2 % ročně, náhoda 33 %, druhá varianta −1,2 % | neprošel |
| 132 | Osm vlastností z literatury, průměr pěti, které předpovídají | přesnost výborná, peníze ne: Binance +0,7 % ročně, náhoda 29 %, Kraken +0,3 % | neprošel |
| 133 | Těch pět vlastností přímo do modelu | přesnost z 0,065 na 0,071, Binance +0,1 %, Kraken +0,6 až +1,0 %, náhoda 19 až 33 % | neprošel |
| 134 | Učit model přímo výnos místo pořadí | Binance −4,5 % ročně, Kraken −0,6 až +0,8 % | neprošel |
| 135 | Vztah ceny a objemu, jen virtuálně na Binance | vývoj +3,4 % ročně, roky 2025 a 2026 +1,1 % (oba kladné), náhoda 23 % | neprošel potvrzením |
| 136 | Totéž jen u mincí s úzkým rozpětím | nová dopolední data, 496 pokynů: místo úspory ztráta 1,3 bodu; u všech mincí úspora jen 0,1 bodu | neprošel |

## Co prošlo: vyrovnané zaokrouhlování (pokus 128)

Účet se 100 USD drží pozice za 1 až 7 USD a nejmenší kus některých mincí stojí i několik dolarů. Bot dosud každou změnu zaokrouhlil dolů. Teď zaokrouhlí celé portfolio najednou tak, aby se chyby mincí navzájem vyrovnaly.

| Účet 100 USD, duben 2022 až listopad 2026 | Odchylka od ideálu, ročně | Nechtěná sázka na trh | Hrubá expozice (ideál 0,93) | Náklady ročně |
|---|---:|---:|---:|---:|
| Dosud | 5,0 % | 3,7 % účtu | 0,86 | 3,2 % |
| **Vyrovnané** | **3,3 %** | **0,8 % účtu** | **0,90** | 3,6 % |

Je to menší riziko, ne vyšší zisk. U účtu od 1 000 USD už rozdíl prakticky zmizí. Používají ho účty 97EU100 a 97EU100C v cloudu i bot v počítači. Stejně zaokrouhluje i zamčený modul skutečných pokynů `obchod.py`, údaje o riziku bere ze zapsaného denního rozhodnutí.

## Co stojí za zapamatování

- **Financování je past na krátké období.** Šest měsíců vypadalo skvěle s t-statistikou 2,7. Oponent ukázal, že totéž pravidlo v letech 2022 až 2025 škodilo, a potvrzovací období mu dalo za pravdu.
- **Víc mincí na Krakenu nepomáhá.** Mince pod hranicí obratu 100 000 USD denně výsledek zhoršily, i když jejich skutečné rozpětí bylo přijatelné.
- **Prázdná kniha je větší riziko než rozpětí.** V prosinci 2025 několik dní chyběla v knize XPL jedna strana a účet by na tom ztratil 1,4 %. Bot proto od 23. prosince 2026 do knihy s rozpětím nad 2 % neobchoduje a pokyn zkouší znovu.
- **Kraken kontrakty ruší.** V roce 2026 jich zrušil asi 165. Bot teď pozici zavře tři dny před ohlášeným koncem.
- Půlnoc zůstává dobrou dobou obchodování.
- **Přesnější pořadí mincí znovu nepřineslo peníze.** Pět nových vlastností zlepšilo předpověď ve všech čtyřech letech, zlepšil se ale hlavně medián, ne průměr. Učit model přímo velikost výnosu je ještě horší, velké pohyby jsou příliš náhodné. Totéž ukázaly neuronové sítě v [pokusu 108](POKUS108.md): hranicí jsou denní cenová data, ne model.
- **Vztah ceny a objemu** sám přidal na Binance 3,6 % ročně ve všech čtyřech letech, na Krakenu ale nic. V letech 2025 a 2026 z toho i na Binance zbyla třetina a od náhody se nedá odlišit ([pokus 135](PLAN135.md)). Žádaných +1,5 % ročně nesplnil, účet proto nedostal.
- **Limitní pokyn nešetří.** Vyplní se 91 % pokynů, ale hlavně tehdy, když jde cena proti nim. Nevyplněné se pak musí dokoupit dráž. Živá část má devět začátků z jedné noci: úspora +0,5 bodu s chybou 1,7. První čtyři začátky dávaly −2,7, jedna noc tedy kolísá víc, než kolik se dá ušetřit. Zamítnutí stojí hlavně na šedesáti nocích historie.
- U asi šesti největších mincí (obrat nad 10 milionů USD denně) limitní pokyn prodělečný nebyl: historie −1,0 bodu přísnou metodou, živě +5,5 bodu. Je to pozorování až po výsledku a týká se malé části obchodů. Účtu by přineslo nejvýš desetiny procenta ročně, proto z něj nový pokus není.
- **Stromy jsou citlivé na zaokrouhlení.** Pouhé přidání sloupců do tabulky změnilo naučený model tak, že se výsledek pohnul o 0,3 % ročně. Rozdíly několika desetin procenta mezi verzemi proto nic neznamenají.
- **V roce 2026 prodělaly na Krakenu hlavně náklady.** Bez násobku pozic: ceny −1,3 %, financování +2,3 %, náklady −3,6 %. Ceny na Krakenu se přitom od Binance neliší.

## Mimo signály: peníze ležící jako záloha

Průzkum oficiálních stránek Krakenu k 22. prosinci 2026. Týká se až případných skutečných peněz.

- Záloha v peněžence futures pro klienty z EHP **žádný úrok nenese**.
- Od 16. prosince 2026 nabízí česká stránka Krakenu program [Auto Earn](https://support.kraken.com/cz/articles/360044886311-overview-of-opt-in-rewards-on-kraken): USDC 4,25 %, USDG 4,50 % ročně. Peníze se tím ale přesunou mimo zálohu a jejich vrácení může trvat až sedm dní.
- Bot potřebuje jako zálohu jen asi 15 % expozice. Teoreticky by polovina účtu mohla ležet v Auto Earn a vynést kolem 2 % ročně navíc.
- Proti tomu: jde o půjčku firmě Kraken bez pojištění a [jiná stránka Krakenu](https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated) tvrdí, že v EHP je program jen pro bitcoin. Jestli ho český účet opravdu má, ukáže jen přihlášený uživatel.
- Zálohu je lepší držet v USD nebo USDC než v eurech. Ztráta nekrytá dolary stojí 0,0025 % za hodinu, tedy asi 22 % ročně z té nekryté části.
