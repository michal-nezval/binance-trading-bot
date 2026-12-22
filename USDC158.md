# Větší nákupy po výběru podle vývoje trhu

**Při limitu 2 000 USDC přinesl rozšířený filtr za 993 dní čistý zisk 1 187,66 USDC.** Bez filtru to bylo 1 156,94 USDC. V novější části při zhoršeném plnění obě varianty ztratily. [Podmínky studie](plan158.json) zůstávají nesplněné. Simulace nevedla ke změně virtuálních účtů.

## Srovnání se stejnou částkou na jeden nákup

Rozhodnutí ze [studie 157](USDC157.md) jsme ponechali beze změny. Každý účet začíná s 10 000 USDC, nakupuje do výše 10 % nebo 20 % hotovosti s absolutním limitem 1 000 nebo 2 000 USDC. Opakujeme naučený prodej, provedení proti jednotlivým transakcím a ochranu účtu ze [studie 135](USDC135.md). Znovu počítáme skutečnou vstupní cenu, objem, čas rozhodnutí o prodeji a jeho plnění pro každou větší pozici. Historie od 1. 4. 2024 do 19. 12. 2026 byla používána i při vývoji dřívějších variant.

| Limit a pravidlo | Čistý zisk | Bez nejlepších tří dní | Prodleva 3 min | Nižší likvidita | Obojí |
|---|---:|---:|---:|---:|---:|
| 1 000, všechny signály | 622,07 | 344,97 | 292,70 | 510,35 | 209,91 |
| 1 000, vývoj trhu | 632,64 | 355,54 | 289,76 | 545,73 | 237,95 |
| 2 000, všechny signály | 1 156,94 | 601,84 | 548,46 | 880,68 | 362,95 |
| 2 000, jen hloubka | 733,56 | 277,59 | 223,61 | 629,26 | 192,99 |
| 2 000, vývoj trhu | 1 187,66 | 632,56 | 563,47 | 967,49 | 409,51 |

Vše v USDC po nákladech. Při nižší likviditě omezujeme účast na 0,5 % objemu ve směru objednávky a zvyšujeme skluz na 0,15 % na každé straně. Běžně počítáme s účastí 1 %, skluzem 0,05 % a minutovým zpožděním. Poplatek v každé variantě činí 0,1 % na každé straně.

Při 2 000 USDC klesl součet nákupů z 67 085,08 na 47 008,94 USDC. Model vydělal ve 26 z 36 obchodů. Roční přepočet vzrostl ze 4,11 % na 4,21 %, největší průběžný propad při běžném provedení činil po zaokrouhlení v obou případech 0,54 %. Odhad zlepšení +30,72 USDC má při párovém převzorkování v 28denních blocích orientační 95% interval od −36,20 do +109,05 USDC. Výhoda oproti samotné hloubce byla +454,10 s intervalem od +101,24 do +965,03 USDC.

Ve starších 454 dnech vydělal filtrovaný účet 807,69 USDC a v novějších 539 dnech 379,97 USDC. Při současné změně prodlevy a likvidity vyšla novější část na −15,45 USDC proti −41,19 bez výběru. Po vynechání tří nejlepších dní klesla na −91,10 USDC.

## Dodatečné srovnání při stejném součtu nákupů

Pouze pro rozklad výsledku jsme zpětně našli jednotnou velikost objednávky pro všechny signály, která dohromady využije stejnou částku jako výběr se stropem 2 000 USDC. V tomto rozkladu držíme pevnou částku bez úpravy podle zůstatku a bez zastavení účtu. Obě strany znovu simulujeme proti skutečným transakcím. Velikost objednávky vypočtená z celého období by při prvním signálu nebyla známá.

| Podmínky | Limit bez filtru | Zisk bez filtru | Zisk s filtrem | Rozdíl |
|---|---:|---:|---:|---:|
| Běžné | 1 281,21 | 775,38 | 1 187,66 | +412,28 |
| Prodleva 3 min | 1 213,85 | 347,52 | 563,50 | +215,97 |
| Nižší likvidita | 1 144,66 | 568,44 | 967,49 | +399,05 |
| Obojí | 1 140,75 | 235,12 | 409,53 | +174,41 |

Za běžných podmínek připadá z rozdílu 412,28 USDC na větší pozice v ponechaných obchodech 397,41 USDC. Vynechané obchody by při menším limitu dohromady ztratily 14,87 USDC. Při posuzování samotného filtru je směrodatný rozdíl 30,72 USDC při shodném limitu.

## Kontrola

Spustit `capacity158.py` a `audit158.py` po studii 157. [Výsledky](reports/capacity158/result.json), [rozklad po obchodech](reports/capacity158/controls.csv) a [kontrola 144 simulací](reports/capacity158/audit.json).
