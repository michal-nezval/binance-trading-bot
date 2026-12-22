# Plán pokusu 112 · Vlastní financování Krakenu

Zapsáno 22. prosince 2026 před výpočtem jakéhokoli výnosu.

## Proč

Bot pro Kraken vybírá mince i podle financování, ale jen podle sazeb z Binance. Na Krakenu se přitom platí jeho vlastní sazby. Od října 2025 se mezi mincemi liší s ročním rozptylem kolem 265 %, desetina mincí má průměr pod −110 % a desetina nad +67 % ročně. Pořadí mincí podle denní sazby drží i další den (korelace 0,59) a po týdnu (0,34). To je všechno, co je před pokusem známé. Výnosy s tím spojené nikdo neviděl.

Otázka: dá se inkasovat financování, aniž ho cena mince vezme zpět?

## Data a období

Hodinové ceny a sazby Krakenu z `data/kraken`, stejný výběr mincí jako účet 97EU (medián obratu za 30 dní nad 100 000 USD, obchodovalo se předchozí den). Sazby existují až od 24. října 2025.

- Vývoj: 28. října 2025 až 30. června 2026.
- Potvrzení: 1. července až 20. prosince 2026, otevře se jednou a jen u varianty, která projde.

Období je krátké. I dobrý výsledek je proto jen důvod k virtuálnímu účtu.

## Varianty

| | Varianta | Popis |
|---|---|---|
| J1 | **hlavní, přísada** | čtvrtina skóre účtu 97EU podle součtu sazeb Krakenu za poslední 3 dny, nízká sazba = vyšší skóre |
| J2 | **hlavní, samostatně** | celé skóre jen podle téhož součtu, stejné portfolio (neutralita, vyhlazení 0,2, strop 5 %) |
| sousedé | jen pro stálost | součet za 1 a 7 dní, podíl 15 a 50 % |

Rozhodnutí v 0 UTC z údajů známých předtím, plnění a náklady jako u účtu 97EU, vždy i s dvojnásobným skluzem. Vypíše se zvlášť zisk z ceny, z financování a náklady.

## Kdy varianta postoupí

1. J1: lepší než 97EU při stejném kolísání při obou skluzech, v obou polovinách vývoje, náhoda po vynásobení dvěma pod 10 %. J2: čistý zisk při obou skluzech a v obou polovinách, stejná náhoda.
2. Přínos nestojí na třech mincích ani na jednom měsíci.
3. Přepočet oponentem, hlavně jednotky a okamžik sazeb.
4. Potvrzení: kladný rozdíl (J1) nebo kladný čistý zisk (J2) při obou skluzech.
