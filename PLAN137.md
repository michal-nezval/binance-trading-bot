# Plán pokusu 137 · Krátká pozice před velkým uvolněním tokenů

Zapsáno 23. prosince 2026 v 8:31 UTC, před výpočtem prvního výnosu z tohoto kalendáře.

## Odkud nápad je

Sedm průzkumníků hledalo na internetu nové nápady, tři z nich nezávisle přinesli tentýž. Zakladatelům a investorům se tokeny uvolňují v předem známý den. Kdo je dostane, prodává nebo se zajišťuje už před tímto dnem, a mince proto zaostává. Naše dosavadní data o plánu uvolnění nic nevědí. Pokus 109 zkoušel jen přírůstek mincí za posledních 90 dní, tedy pohled zpátky.

Vzorem je [veřejná studie](https://github.com/nvinnikov/token-unlock-study) 786 uvolnění z let 2023 až 2026. U těch, která přidala aspoň 10 % dosud uvolněných tokenů, vydělala krátká pozice zajištěná bitcoinem po nákladech 6,3 % na obchod (86 obchodů). Rok 2026 sám už průkazný není: +2,6 %, 15 obchodů. Autor přiznává, že týden i hranici 10 % vybral na stejných datech.

## Co už víme předem

Oponent při posuzování nápadu přepočítal 33 zveřejněných událostí z let 2023 a 2024 na našich cenách, vyšlo +6,0 % na obchod. **Tyto události proto nejsou zkouška, jen opakování studie.** Zkouškou jsou jen události, které ve studii nejsou.

## Událost

- Jednodenní skok v plánu DefiLlama aspoň o 10 % všeho, co se uvolnilo dřív, a zároveň aspoň pětinásobek mediánu pěti dnů před ním a po něm. Části mimo oběh se nepočítají, z událostí do 14 dní od sebe zůstává největší. Je to detektor studie beze změny.
- Mince je v den rozhodnutí v koši 100 (bez BTC, ETH, SOL, BNB, LTC, DOGE, BCH, ETC, XMR a ZEC) a k uvolnění se obchoduje aspoň 45 dní.
- Přejmenování MKR na SKY se nepočítá, není to uvolnění.

Kalendář je zmrazený: 88 událostí, SHA-256 `fe681e26fe7c836ffab2721390fa3f8fc33e534364a7a426e536b020b111721d`. Do repozitáře se nedává, DefiLlama stejná data i prodává.

| Část | Období | Událostí | Mincí |
|---|---|---:|---:|
| A | leden 2021 až únor 2023, před začátkem studie | 16 | 8 |
| B | březen 2023 až prosinec 2024, ve studii chybí | 11 | 5 |
| S | 2023 a 2024, ve studii jsou | 33 | 16 |
| P | leden 2025 až listopad 2026 (20 z nich ve studii) | 28 | 19 |

## Obchod

Sedm dní před uvolněním po půlnoci UTC krátká pozice, konec první půlnoc v den uvolnění nebo po něm. Rozdíl proti běžné pozici vyrovnají ostatní mince koše tak, aby se nezměnil součet vah ani citlivost na trh.

## Krok 1: jen neviděné události A a B

Výnos krátké pozice zajištěné košem 60 mincí podle citlivosti, s financováním a náklady 0,4 %. Postoupí, když platí všechno:

1. průměr aspoň +2 % na obchod a jednostranná náhoda pod 5 %, chyba počítaná po měsících,
2. lepší než tatáž mince v jiných dnech (do 90 dnů, aspoň 20 dnů od každého uvolnění),
3. kladné v části A i B, kladné bez tří nejlepších obchodů a kladné, když se každá mince počítá jen jednou.

## Krok 2: přísada k verzi 97 a k účtu na Krakenu

Váha mince −5 % účtu najednou, nejvýš tři události současně, největší mají přednost. Binance 2021 až 2024, Kraken duben 2022 až prosinec 2024 se skutečným rozpětím. Žádá se aspoň +1,5 % ročně při stejném kolísání, kladný rozdíl i při horších nákladech a lepší výsledek než 95 % z 1 000 pokusů se stejnými mincemi v náhodných dnech. Tento krok obsahuje i události S, je proto nadhodnocený.

## Krok 3: jediný pohled na leden 2025 až listopad 2026

Oba účty. Žádá se aspoň +1,5 % ročně při stejném kolísání za celé období, kladný rozdíl na Krakenu i při dvojnásobném rozpětí a rok 2026 ne horší než −0,5 %. Zvlášť se vypíše osm událostí mimo studii.

## Co potom

Úspěch vede jen k novému virtuálnímu účtu. Plán uvolnění se dá dodatečně opravovat, proto by se u živého účtu kalendář ukládal aspoň 14 dní předem. O skutečném přínosu by rozhodlo až dvacet živých událostí.

## Oprava po prvním výpočtu

Kód nejdřív obchodoval o den dřív, než žádá tento plán. Pravidla se nezměnila, opravil se jen výpočet. Oba výsledky jsou v [POKUS137.md](POKUS137.md).
