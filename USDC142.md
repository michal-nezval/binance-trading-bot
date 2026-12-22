# Rozdělení většího nákupu mezi čtyři měny

**Za 993 dní vydělaly čtyři měny dohromady 851,06 USDC. Při stejném rozpočtu vydělala jedna měna 1 156,94 USDC.** Koš využil větší část dostupných peněz a mírně snížil největší propad účtu. V novějších 539 dnech se mu dařilo lépe při pomalém plnění a nižší likviditě. [Podmínky studie](plan142.json) nesplnil. Běžící simulace se nemění.

## Srovnání při stejném rozpočtu

Test zahrnuje 55 prvních plošných poklesů ze [studie 110](USDC110.md) od 1. 4. 2024 do 19. 12. 2026. Alespoň čtyři z osmi měn klesly za 15 minut nejméně o 3 %. Účet začíná s 10 000 USDC. Na první takovou událost dne vyhradí nejvýše 2 000 USDC nebo 20 % hotovosti, podle toho, která částka je nižší. Jedna varianta nakoupí nejvíce zasaženou měnu. Druhá rozdělí tutéž částku rovným dílem mezi čtyři nejvíce zasažené měny. Nevyužité peníze zůstávají na účtu.

Model ze [studie 134](USDC134.md) rozhoduje na základě vlastního nákupu každé měny po pěti minutách, nejdéle do hodiny. Model se učil na nejvíce zasažené měně. Použití pro další tři měny je experiment. Zachováváme vlastní 3% ochranný prodej každé pozice. Propad účtu počítáme po minutách z hodnoty všech pozic společně. Po uzavření všech obchodů platí zastavení dalších vstupů při propadu účtu alespoň o 2 % nebo zůstatku v měně. Plnění, náklady a zátěžové scénáře odpovídají [studii 135](USDC135.md).

| Ukazatel za 993 dní v běžném scénáři | Jedna měna | Čtyři měny |
|---|---:|---:|
| Čistý výsledek v USDC | +1 156,94 | +851,06 |
| Složený roční přepočet | 4,11 % | 3,05 % |
| Největší propad účtu | 0,541 % | 0,490 % |
| Nejhorší den v USDC | −24,47 | −19,41 |
| Dny s nákupem | 54 | 55 |
| Provedené nákupy | 54 z 55 | 219 z 220 |
| Skutečně použito v USDC | 67 085,08 | 78 254,15 |
| Využití rozpočtu | 60,99 % | 71,14 % |
| Čistý zisk na 1 000 USDC nákupů | 17,25 | 10,88 |
| Čistý výsledek po vynechání tří nejlepších dní v USDC | +601,84 | +512,53 |

Při shodném pevném limitu 500 USDC by první měna vydělala 326,36 USDC a další tři v součtu 524,70 USDC. Zvýšení limitu samotné první měny z 500 na 2 000 USDC přineslo navíc 830,58 USDC. Čtyřměnová varianta byla výnosnější ve 26 z 55 dnů. Orientační 95% interval rozdílu při párovém převzorkování 28denních bloků vychází od −787,17 do +104,74 USDC. Historii jsme používali v předchozích studiích.

## Odlišné výsledky v novější části

Každé období začíná znovu s počátečním kapitálem. Kombinovaná zátěž předpokládá tříminutové zpoždění na obou stranách, nejvýše 0,5 % skutečného směrového objemu a skluz 0,15 % na každé straně. Poplatek činí vždy 0,1 % na každé straně.

| Období | Jedna měna | Čtyři měny | Jedna v zátěži | Čtyři v zátěži |
|---|---:|---:|---:|---:|
| Starších 454 dní | +804,14 | +476,50 | +404,06 | +244,51 |
| Novějších 539 dní | +352,80 | +374,56 | −41,19 | +45,38 |
| Celých 993 dní | +1 156,94 | +851,06 | +362,95 | +290,02 |

V novější části byl koš lepší v 7 z 20 běžných případů. K rozdílu +21,76 USDC přispěl samotný 22. srpen 2026 částkou +69,94 USDC. Při odečtení tohoto dne od součtu denních rozdílů zbývá −48,18 USDC. V kombinované zátěži byl lepší ve 13 z 20 případů. Výhoda +86,56 USDC klesne po odečtení největšího příspěvku na +57,38 USDC. Samotný koš však při opakovaném přehrání bez svých tří nejlepších dní v novější zátěži ztratil 53,58 USDC.

Při běžném provedení na celém období vydělal koš s pevným prodejem za deset minut 817,50 USDC. Rozdíl ve prospěch modelu je 33,55 USDC s orientačním intervalem od −80,07 do +164,86 USDC. Hodinová varianta skončila se ziskem 77,63 USDC po zastavení dalších vstupů kvůli propadu účtu 10. října 2025.

## Ověření

V projektovém prostředí spustit `score142.py` a `audit142.py`. Výpočet použil 44 096 691 transakcí z celých 220 denních záznamů vybraných měn. Nezávislý výpočet oceňoval účet podle změn hodnoty jednotlivých pozic. Kontrola ověřila 224 simulací a 19 536 obchodů včetně opakování. Celkem 120 kontrol reprodukuje dřívější varianty studií 110 a 135.

[Výsledky](reports/markets142/result.json) · [Přehled obchodů](reports/markets142/orders.csv) · [Kontrola příspěvků jednotlivých dní](reports/markets142/audit.json)
