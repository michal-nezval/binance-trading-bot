# Pokusy 112 až 125 · Noční hledání, jak zlepšit bota na Krakenu

Noc na 23. prosince 2026 · plány zapsané předem v [PLAN112.md](PLAN112.md) až [PLAN125.md](PLAN125.md)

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
| 114 | Krátká pozice po uvedení na Coinbase | +4,5 % ročně, ale náhoda 20 % | neprošel |
| 114 | Krátká pozice po zrušení na Coinbase | jen 10 událostí | neprošel |
| 115 | Stromy se všemi údaji najednou | proti verzi 97 −3,5 % ročně | neprošel |
| 116 | Obchodovat ve 3:13 UTC místo v 0:13 | o 0,7 bodu na obchod dráž | neprošel |
| 117 | Jen ta část sazeb, která je navíc na Krakenu | +2,1 % ročně, náhoda 31 % | neprošel |
| 118 | Převaha agresivních nákupů na Krakenu | −1,4 % ročně | neprošel |
| 119 | Krátká pozice po uvedení na Upbitu | 36 událostí, plán žádal 40 | nespočítáno |
| 120 | Vybírat mince podle rozpětí místo obratu | 71 mincí místo 45, −5,0 % ročně | neprošel |
| 121 | Zajištění přes BTC a ETH | −1,1 % ročně, větší propad | neprošel |
| 124 | Krátká pozice po otevření kontraktu na Krakenu u starší mince | −1,4 % ročně | neprošel |

## Co stojí za zapamatování

- **Financování je past na krátké období.** Šest měsíců vypadalo skvěle s t-statistikou 2,7. Oponent ukázal, že totéž pravidlo v letech 2022 až 2025 škodilo, a potvrzovací období mu dalo za pravdu.
- **Víc mincí na Krakenu nepomáhá.** Mince pod hranicí obratu 100 000 USD denně výsledek zhoršily, i když jejich skutečné rozpětí bylo přijatelné.
- **Prázdná kniha je větší riziko než rozpětí.** V prosinci 2025 několik dní chyběla v knize XPL jedna strana a účet by na tom ztratil 1,4 %. Bot proto od 23. prosince 2026 do knihy s rozpětím nad 2 % neobchoduje a pokyn zkouší znovu.
- **Kraken kontrakty ruší.** V roce 2026 jich zrušil asi 165. Bot teď pozici zavře tři dny před ohlášeným koncem.
- Půlnoc zůstává dobrou dobou obchodování.
