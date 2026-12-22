# Pokusy 95 až 98 · Hledání lepší verze než 94

22. prosince 2026 · výběr jen na letech 2021 až 2024 · plány [95](PLAN95.md), [96](PLAN96.md), [97](PLAN97.md), [98](PLAN98.md) · 67 variant, úplný registr v [registr95.csv](registr95.csv)

**Nejlepší verze zůstává 94.** Z devíti směrů splnil podmínky jediný, společné učení (verze 97). Na letech 2021 až 2024 přidalo 2,7 % ročně, na letech 2025 a 2026 už jen 0,2 %, tedy prakticky nic. Podle předem zapsaného pravidla dostane verze 97 vlastní virtuální účet vedle verze 94. Důkaz, že je lepší, nemáme.

Všechna čísla jsou rozdíly proti verzi 94 při stejném kolísání, po nákladech a za rok. Kladné číslo znamená lepší výsledek. Náhoda je podíl blokových výběrů, ve kterých přínos zmizel, před opravou na počet pokusů.

## Co se zkoušelo

| Směr | Myšlenka | Variant | Nejlepší varianta | Náhoda | Závěr |
|---|---|---:|---:|---:|---|
| 95 A | Otevřené pozice, poměr davu a velkých obchodníků | 7 | +1,1 % | 17 % | neprošel, v roce 2024 bez přínosu |
| 95 B | Tok tržních pokynů, prémie, velikost obchodu | 6 | +1,5 % | 22 % | neprošel, stojí na jednom měsíci |
| 95 C | Limitní pokyny, méně časté obchody | 12 | +1,5 % | – | neprošel, zisk vznikl jen nižším předpokladem nákladů |
| 95 D | Jiné učení ze stejných údajů | 12 | +1,6 % | 13 % | neprošel, ale společné učení kladné každý rok |
| 95 E | Kovariance, cílování kolísání, skupiny | 6 | −0,9 % | 75 % | neprošel, každé zmenšení rizika stálo víc výnosu |
| 96 F | Rozhodování čtyřikrát denně | 5 | +2,0 % | 6 % | neprošel, přínos jen v roce 2022 |
| 96 G | Samostatný signál na 4 až 24 hodin | 12 | −1,4 % ve složení s 94 | 66 % | neprošel, náklady převyšují zisk |
| 97 H | Společné učení ze všech košů a fází dne | 1 | +2,7 % | 0,5 % | splnil podmínky, na letech 2025 a 2026 ale bez přínosu |
| 98 L | Krátké pozice v nových kontraktech | 6 | +0,8 % ve složení s 94 | 40 % | neprošel, sám ale vydělal 8,1 % ročně |

## Co jsme se dozvěděli

- **Skutečné náklady jsou nižší než předpoklad.** Tržní pokyn chvíli po půlnoci stál v letech 2021 až 2024 v průměru 6,9 bazického bodu včetně poplatku, výzkum počítá s 10. První živý průchod ve Windows ukázal 6,6. Rozdíl odpovídá asi 1,3 % ročně. V tabulkách se nepoužívá.
- **Limitní pokyny jistou úsporu nepřinášejí.** Nižší poplatek z velké části sebere to, že se vyplní hlavně tehdy, když jde cena proti nám.
- **Méně obchodovat nepomáhá.** Přeskočené obchody nesou část signálu.
- **Prémii perpetualu verze 94 už zná** z financování. Další údaj o ní nic nepřidal.
- **Rozhodující hodina není důležitá.** Odložení o hodinu nebo dvě nemá měřitelný vliv.
- **Krátkodobý návrat cen neplatí pro velké pohyby.** Pořadově vypadá silně, výnos ale nese jen část měn a náklady ho převýší.
- **Víc příkladů při učení pomáhá.** Vyšlo to z více košů i z více hodin dne.
- **Nové kontrakty** za trhem opravdu zaostávají, ale nerovnoměrně. Zisk složení s verzí 94 stál na pěti obchodech.

## Pokus 97

Jediná varianta bez ladění. Stromy se učí z asi dvanáctkrát víc řádků než u verze 94: ze všech čtyř košů a ze dnů končících v 0, 6, 12 a 18 hodin UTC. Obchoduje se dál jen po půlnoci. Rozhodnutí do srpna 2022 se nezměnila ani tehdy, když pozdější data nahradil šum.

| Denní výpočet, běžné náklady | 94 | 97 |
|---|---:|---:|
| 2021 až 2024, ročně | +26,6 % | +30,7 % |
| 2021 až 2024, největší propad | 8,9 % | 7,6 % |
| 2025 | +25,6 % | +24,5 % |
| 2026 do 30. 11. | +5,3 % | +6,0 % |
| 2025 a 2026, největší propad | 5,7 % | 5,7 % |
| 2025 a 2026, rozdíl při stejném kolísání | | +0,16 % ročně |
| 2025 a 2026, rozdíl při horším skluzu | | +0,07 % ročně |

Pro roky 2025 a 2026 to byl osmý pohled. Podmínky z PLAN97.md jsou splněné jen těsně: rozdíl je kladný při obou nákladech a propad není horší. Náhoda je 42 %, takže jde o hod mincí. Silný výsledek z vývojových let byl zřejmě z velké části náhoda nebo efekt, který mezitím zeslábl.

Účet verze 97 má přesto smysl. Verze se od 94 liší jen málo (korelace denních výnosů 0,99), takže se na nových datech pozná i malý rozdíl. Navíc potřebuje jen tři modely místo dvanácti. Pravidla zkoušky jsou v [plan97b.json](plan97b.json): nahradit verzi 94 může nejdřív 23. prosince 2027.

Živý kód dává stejné váhy jako výzkum (korelace 0,9996 za 42 dní). V přehrání od 1. do 21. prosince 2026 skončil účet na 10 217,09 USDT, verze 94 na 10 255,99 USDT.

## Odložené nápady

Tyto postřehy vznikly až při prohlížení výsledků. Bez nového, předem zapsaného pokusu nejsou důkazem.

- Načasování obchodů verze 94 podle čtyřhodinového signálu: +1,9 % ročně, z toho 80 % v roce 2021. Za roky 2022 až 2024 jen +0,5 %.
- Signál téměř nepředpovídá pohyb mezi půlnocí a šestou hodinou UTC.

## Zopakování

| Soubor | Účel |
|---|---|
| `nova95.py` | Stažení otevřených pozic, toku obchodů, prémie a minutových cen, asi 3 GB tabulek v `data/lab95` |
| `lab95.py`, `grid96.py` | Společné měření variant na denní a hodinové síti, zápis do registru |
| `spolecne97.py` | Pokus 97, s `--open` roky 2025 a 2026 |

Jednorázové skripty jednotlivých směrů v repozitáři nejsou. Registr obsahuje každou variantu, jejíž výsledek jsme viděli.
