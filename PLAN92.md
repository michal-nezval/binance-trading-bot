# Plán pokusu 92 · Výnos nezávislý na směru trhu

Zapsáno 22. prosince 2026 po neúspěchu pokusu 91 na kontrolním období, před stažením dat o financování.

## Co ukázal pokus 91

Trend na 30 měnách vydělával ve vývojovém období 28 % ročně, v kontrolním období od ledna 2025 ztratil 9,7 % na párech USDT a 11,8 % na USDC. Podmínky z [plánu 91](PLAN91.md) nesplnil. V letech 2022, 2025 a 2026 klesal celý trh včetně měn s rostoucím signálem. Pouhé nákupy na spotu na to nemají odpověď.

## Hypotéza B · Inkaso financování

Pákoví kupci platí držitelům shortů na perpetualech každých 8 hodin (u části párů po 4 hodinách nebo častěji) sazbu financování. Bot koupí minci na spotu a ve stejné hodnotě otevře short na perpetualu. Pohyb ceny se vyruší, zůstává financování minus náklady a změna rozdílu cen. Sazby v čase přetrvávají, proto lze podle posledních dnů odhadnout nejbližší týdny.

- Signál: průměrná sazba za posledních L dní v ročním vyjádření. Vstup nad E, výstup pod X. Jen kladné financování, protože spot nelze prodat bez vlastnictví.
- Náklady: spot 0,10 % + 0,05 % skluz, perpetual 0,05 % + 0,05 % skluz, na každé straně. Horší scénář: skluz 0,15 % na obou trzích.
- Kapitál: spot a zajištění shortu se dělí o stejný účet. Součet spotových nákupů nejvýše 65 % účtu, zbytek slouží jako zajištění. Rebalance při rozdílu nohou nad 2 % pozice.
- Měny: spot i perpetual s dostatečným obratem podle předchozích 30 dní, včetně zrušených párů. Bez pohledu do budoucnosti.
- Výpočet zahrnuje skutečné ceny obou nohou po hodinách a skutečně vyplacené sazby.

Vývoj: leden 2020 až prosinec 2024. **Kontrola: leden 2025 až listopad 2026, pro tuto hypotézu dosud neotevřená.** Otevře se jednou po zmrazení.

## Hypotéza A · Trend na obě strany

Beze změny parametrů 91 doplnit zrcadlové shorty na perpetualech. Rozbor denních výnosů v kontrolním období už byl vidět, výsledek 2025–2026 proto **není nezávislý důkaz** a bude tak označen.

## Podmínky úspěchu na kontrolním období pro B

1. Kladný čistý výsledek při běžných i horších nákladech.
2. Kladný výsledek i s nákupem spotové nohy na párech USDC.
3. Největší propad do 10 %.
4. Kladný výsledek i bez tří nejlepších dní.
5. Uvést srovnání s hotovostí i četnost obchodů.

## Omezení předem

Perpetualy vyžadují povolený účet pro deriváty. Dostupnost pro obyvatele EHP je nutné ověřit před jakýmkoli použitím skutečných peněz. Bot zůstává virtuální.
