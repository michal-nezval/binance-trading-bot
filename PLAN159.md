# Plán pokusu 159 · Každou pozici držet na burze s lepším financováním

Zapsáno 23. prosince 2026 v 15:14 UTC, před stažením sazeb Krakenu a před jakýmkoli výpočtem za září až prosinec.

## Odkud nápad je

Při měření [pokusu 157](POKUS157.md) se ukázalo, že kontrakty OKX X-Perps platily u šesti velkých mincí od jara 2026 financování 7 až 9,5 % ročně, Binance 2 až 7 %. Vzorec OKX má pevnou úrokovou složku asi 11 % ročně, kterou krátké pozice dostávají. Kraken ji nemá a jeho sazby byly za poslední rok kolem nuly nebo záporné. Portfolio bota je napůl krátké. Kdyby krátké pozice držel na OKX a dlouhé na Krakenu, dostával by víc a platil míň, **aniž by změnil jedinou sázku**.

Poplatky jsou na obou burzách stejné, 0,02 a 0,05 % ([OKX](https://www.okx.com/en-eu/help/okx-x-perps-eea-fees-overview)). Rozpětí je na OKX u společných mincí asi dvakrát širší.

## Pravidlo, jediná varianta

Portfolio účtu 97EU2C beze změny. Pro minci, která se obchoduje na obou burzách:

1. R = průměrná denní sazba na OKX minus na Krakenu za předchozích 14 dní, známá v okamžiku rozhodnutí.
2. Krátká pozice patří na OKX, když R > +2 body za den, a na Kraken, když R < −2 body. Dlouhá naopak. Mezi tím zůstává, kde je. Nová pozice začíná na Krakenu.
3. Držená pozice se stěhuje, až když pravidlo ukazuje jinam tři dny po sobě. Stěhování stojí poplatek a rozpětí na obou burzách za celou pozici.

## Měření

Ceny jsou pro obě varianty stejné, liší se jen financování a náklady. Financování skutečné z obou burz. Rozpětí Krakenu skutečné z daného dne, OKX změřené 23. prosince, poplatek 5 bodů. Bez násobku pozic.

- **Vývoj:** od uvedení kontraktů do 31. srpna 2026, jen pro popis.
- **Rozhodnutí:** 1. září až 21. prosince 2026, jednou.

**Projde,** když je účet za rozhodné období lepší aspoň o 1,5 % v ročním přepočtu, kladný aspoň ve třech ze čtyř měsíců a kladný i při dvojnásobném rozpětí OKX.

Úspěch změní pravidlo virtuálního účtu 97EU2C. Výhoda stojí na vzorci jedné burzy a může kdykoli zmizet, proto se pravidlo řídí vždy posledními 14 dny a ne tím, co platilo dnes.
