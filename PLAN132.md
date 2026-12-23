# Plán pokusu 132 · Osm vlastností z literatury naráz

Zapsáno 23. prosince 2026 ve 2:20 UTC před výpočtem.

Model zná výnos, sílu, kolísání, nejvyšší denní výnos, betu, financování, stáří a objem. Odborné práce o akciích a kryptoměnách popisují i jiné vlastnosti. Směr každé je určený předem, žádná se nesmí otočit.

| | Vlastnost ke konci dne D−1 | Očekávání |
|---|---|---|
| 1 šikmost | šikmost hodinových výnosů za 7 dní | vyšší šikmost, nižší výnos |
| 2 pády | beta v hodinách, kdy trh klesá, minus beta v ostatních hodinách, 60 dní | vyšší, vyšší výnos |
| 3 nelikvidita | logaritmus průměru (velikost denního výnosu / obrat) za 30 dní | vyšší, vyšší výnos |
| 4 den v týdnu | průměrný relativní výnos ve stejný den týdne za 8 týdnů | vyšší, vyšší výnos |
| 5 plynulost | podíl kladných minus podíl záporných relativních hodin za 30 dní | vyšší, vyšší výnos |
| 6 velikost obchodu | průměrný obchod za 7 dní proti 56 dnům | větší, vyšší výnos |
| 7 cena a objem | korelace hodinového výnosu se změnou obratu za 7 dní | vyšší, nižší výnos |
| 8 vlastní síla | relativní výnos očištěný o betu za 28 dní bez posledního dne / jeho kolísání | vyšší, vyšší výnos |

## Dvě síta

1. Pořadí vlastnosti v koši 100 se každý den očistí o skóre verze 97, výnos za 7 a 30 dní, kolísání a obrat. Zbytek se porovná s relativním výnosem dalšího dne. Projde vlastnost, která má v letech 2021 až 2024 v předem daném směru t aspoň **2,5** (náhoda 5 % děleno osmi) a správné znaménko aspoň ve třech letech ze čtyř.
2. Kdo projde, dostane čtvrtinu skóre verze 97. Musí být při stejném kolísání lepší na Binance i na Krakenu při běžných i horších nákladech, s náhodou pod 10 %.

Potom oponent, zmrazení a jediný výpočet let 2025 a 2026. Když sítem 1 neprojde nic, pokus končí.

## Doplněk po prvním sítu, před výpočtem jakéhokoli výnosu portfolia (2:22 UTC)

Prvním sítem prošlo pět vlastností: šikmost (t 6,3), den v týdnu (4,0), plynulost (6,7), cena a objem (10,7) a vlastní síla (3,5). Čísla jsou podezřele vysoká, proto proběhla kontrola: zarovnání času sedí na nulu, nezávislý přepočet souhlasí a signál po posunu o den slábne pozvolna.

Aby se nevybíral nejhezčí z pěti:

- **Hlavní varianta K:** průměr pořadí všech pěti vlastností (stejné váhy), čtvrtina skóre verze 97. Podmínky síta 2 platí pro ni, náhoda pod 10 %.
- Jednotlivé vlastnosti jsou přehled. Samostatně by některá mohla postoupit jen s náhodou krát pět pod 10 %.
- Podíly 15 % a 50 % slouží jen ke kontrole stability.
- Na Krakenu se měří i proti 97EU100C se skutečnými rozpětími × 1 a × 1,5, duben 2022 až prosinec 2024.
