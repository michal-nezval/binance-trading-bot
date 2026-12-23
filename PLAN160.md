# Plán pokusu 160 · Rozdíl financování mezi OKX a Krakenem jako samostatný bot

Zapsáno 23. prosince 2026 v 15:18 UTC, před stažením cen a před výpočtem.

## Myšlenka

Stejná mince se koupí na Krakenu a prodá nakrátko na OKX X-Perps. Pohyb ceny se vyruší, zůstane rozdíl financování. V [pokusu 159](POKUS159.md) byl v mediánu 13 % ročně. Není to předpověď, jen inkaso rozdílu ve vzorcích dvou burz. Výsledek je vidět každý den, protože Kraken platí každou hodinu a OKX každých 4 až 8 hodin.

Podobá se to inkasu financování na Binance (pokus 92 B), které v letech 2025 a 2026 přestalo vynášet. Tam šlo o výši jedné sazby, tady o rozdíl dvou burz se stejnou cenou.

## Pravidlo, jediná varianta

- **Mince:** na obou burzách, medián obratu na Krakenu za 30 dní aspoň 1 milion USD denně a dnešní poloviční rozpětí na OKX nejvýš 10 bodů.
- **Každé pondělí v 0:00 UTC:** R = průměr denního rozdílu sazeb (OKX minus Kraken) za 14 dní. Drží se nejvýš 5 mincí s nejvyšším R, každá pětinou. Nová se bere jen s R nad 5 % ročně. Držená zůstává, dokud je mezi deseti nejlepšími a R má nad 2 % ročně.
- **Velikost:** kapitál napůl na obou burzách, na každé pozice ve výši celého kapitálu (dvojnásobná páka).
- **Náklady:** vstup i výstup na obou burzách, poplatek 5 bodů a poloviční rozpětí.
- **Ocenění:** denní závěry kontraktů obou burz v 0:00 UTC, takže se započte i kolísání rozdílu cen mezi burzami.

## Data a rozhodnutí

Sazby OKX existují jen od 22. září 2026. Měří se 5. října až 22. prosince 2026, jedenáct týdnů. Vývojové období není, pravidlo je dané předem.

**Postoupí,** když je čistý výnos v ročním přepočtu aspoň 6 % kapitálu (stablecoin v Auto Earn dává 4,25 až 4,5 %), kladných je aspoň 9 z 11 týdnů a největší propad nepřesáhne 2 %.

Postup znamená jen virtuální účet. Jedenáct týdnů je málo a rozdíl může zmizet, jakmile ho začne vybírat víc lidí nebo některá burza změní vzorec. Skutečné peníze by navíc potřebovaly účty na dvou burzách a hlídání zálohy, protože při prudkém pohybu ceny jedna strana prodělává a druhá vydělává jinde.
