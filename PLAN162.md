# Plán pokusu 162 · Inkaso financování na jedné burze: spot proti X-Perp na OKX

Zapsáno 23. prosince 2026 v 15:26 UTC, před stažením spotových cen a před výpočtem.

## Myšlenka

Mince se koupí na spotu OKX Europe a stejné množství se prodá nakrátko jako X-Perp. Cena se vyruší, krátká strana inkasuje financování. Je to klasické inkaso financování, které na Binance v letech 2025 a 2026 přestalo vynášet (pokus 92 B). U X-Perps má ale sazba pevnou úrokovou složku asi 11 % ročně a v [pokusu 160](POKUS160.md) vyšlo za poslední čtvrtletí u BTC 8,9 %, u ETH 6,3 % a u SOL 6,5 % ročně, přestože trh klesal.

Proti pokusu 160 odpadá druhá burza i hlídání dvou záloh: koupená mince a krátký kontrakt jsou na jednom účtu a navzájem se kryjí.

## Pravidlo, jediná varianta

- BTC, ETH a SOL, každá třetinou kapitálu, bez páky.
- Každé pondělí v 0:00 UTC: mince se drží, když její sazba na X-Perps za posledních 14 dní přesahuje 3 % ročně. Jinak zůstává třetina v hotovosti bez úroku.
- Náklady při vstupu i výstupu: spot 0,10 % a kontrakt 0,05 %, k tomu poloviční rozpětí obou trhů.
- Ocenění denními závěry spotu i kontraktu, započte se tedy i kolísání rozdílu mezi nimi.

## Data a rozhodnutí

Sazby OKX existují jen od 22. září 2026, měří se 5. října až 22. prosince 2026.

**Postoupí,** když je čistý výnos v ročním přepočtu aspoň 5 %, kladných je aspoň 9 z 11 celých týdnů a největší propad nepřesáhne 1 %.

Postup znamená virtuální účet. Jedenáct týdnů nic nedokazuje, jde o popis toho, co burza skutečně vyplatila. Jestli koupená mince opravdu slouží jako záloha pro krátký kontrakt, musí před skutečnými penězi ověřit uživatel na svém účtu.
