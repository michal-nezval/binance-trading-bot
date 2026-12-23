# Plán pokusu 163 · Inkaso financování na OKX u středně velkých mincí

Zapsáno 23. prosince 2026 v 15:45 UTC, před stažením spotových cen a před výpočtem.

## Myšlenka

Mince se koupí na spotu OKX Europe a stejné množství se prodá nakrátko jako X-Perp. Stačí jediná burza a koupená mince slouží jako záloha. [Pokus 162](POKUS160.md) to zkusil u BTC, ETH a SOL a neprošel, protože jejich sazba kolísá. U středně velkých mincí drží sazba většinu času na základní úrovni vzorce, asi 11 % ročně ([pokus 159](POKUS159.md)).

## Pravidlo, jediná varianta

- **Mince:** ty, které jsou na OKX i na Krakenu (pro jiné nemám sazby), se spotovým párem USDC, s polovičním rozpětím na spotu i na kontraktu nejvýš 10 bodů a spotovým obratem aspoň 100 tisíc USD denně. Bez BTC, ETH a SOL.
- **Na začátku:** z mincí se sazbou za 14 dní aspoň 8 % ročně se vezme pět s nejnižšími náklady na výměnu. Každá pětinou kapitálu, bez páky.
- **Každé pondělí:** mince, jejíž sazba za 14 dní klesla pod 5 % ročně, se nahradí nejlevnější mincí se sazbou aspoň 8 %. Jinak se nic nemění.
- **Náklady:** spot 0,10 %, kontrakt 0,05 %, k tomu poloviční rozpětí obou trhů, při vstupu i výstupu.
- **Ocenění:** denní závěry spotu i kontraktu, započte se tedy i kolísání rozdílu mezi nimi.

## Data a rozhodnutí

5. října až 22. prosince 2026, starší sazby OKX nevydává. Rozpětí a obrat jsou dnešní, jiné nemám.

**Postoupí,** když je čistý výnos v ročním přepočtu aspoň 6 % (stablecoin v Auto Earn dává 4,25 až 4,5 %), kladných je aspoň 9 z 11 celých týdnů a největší propad nepřesáhne 1 %.

Postup znamená virtuální účet. Jedenáct týdnů nic nedokazuje a pravidlo vzniklo se znalostí toho, že sazby v tomto období byly vysoké. Jestli koupená mince opravdu slouží jako záloha pro krátký kontrakt, musí před skutečnými penězi ověřit uživatel na svém účtu.
