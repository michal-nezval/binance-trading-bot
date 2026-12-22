# Prodej podle dalšího vývoje výprodeje

**U nákupů podle varování ze studie 133 průběžný prodej neuspěl.** Za 993 dní snížil čistý výsledek z 33,38 na 6,68 USDC. Při vstupu až po plošném poklesu o 3 % naopak zvýšil výsledek ze 77,41 na 87,51 USDC. Druhý výsledek je vedlejší zjištění a vyžaduje další ověření. Stávající účty zůstávají beze změny.

## Jak se model učil

Podle [plánu 134](plan134.json) jsme na USDT od 1. 1. 2022 do 30. 3. 2024 vybrali první plošné poklesy o 1, 2 a 3 % za den. Stejné návrhy jsme započetli jen jednou. Po nákupu se každých pět minut až do 55. minuty rozhoduje mezi okamžitým prodejem a pokračováním. Ochranný prodej při 3% poklesu má přednost a po hodině je prodej povinný. Časy počítáme od signálu. Hodnota okamžitého prodeje vždy zahrnuje i příslušnou prodlevu.

Trénink poskytl 616 obchodů v 485 dnech a 6 463 rozhodnutí. Výsledek každého tréninkového prodeje odhadujeme z minutové ceny vážené objemem a objemu na příslušné straně. Pro výpočet výsledku dalšího držení jsme historii rozdělili na pět souvislých částí. Pro každou jsme na zbývajících čtyřech natrénovali rozhodování od posledního možného prodeje zpět k prvnímu. Tím jsme získali pro každou pozici výsledek dalšího držení pod modelem, který ji v tréninku neviděl. Všechny části předcházejí testu na USDC.

Pro konečný model jsme z těchto příkladů pro každý věk pozice odhadli rozdíl čistých výnosů a zvlášť pravděpodobnost výhodnějšího prodeje. Rozhoduje kladný odhad rozdílu. Vstupy zahrnují průběh ceny držené měny i trhu, hloubku původního propadu, aktuální výnos držené pozice, vzdálenost od minima, převahu kupujících a změnu obratu.

## Test USDC od 1. 4. 2024 do 19. 12. 2026

Každá kombinace má samostatný virtuální účet s 10 000 USDC. Nákup nejvýše za 125 USDC a 1,25 % hotovosti, jeden pokus denně. Skutečné transakce, poplatky, skluz i omezení objemu podle [studie 132](USDC132.md). Čisté výsledky v USDC za celé období při běžné minutové prodlevě.

| Vstup | Podle modelu | Po 5 minutách | Po hodině |
|---|---:|---:|---:|
| Podle [varování 133](USDC133.md) | +6,68 | +21,67 | +33,38 |
| Plošný pokles o 2 % | −17,92 | −2,86 | +27,80 |
| Plošný pokles o 3 % | +87,51 | +73,22 | +77,41 |

V devíti případech přehlédnutého pokračování výprodeje zmírnil model při stejném rozpočtu ztrátu z 52,02 na 35,42 USDC. U zbývajících 64 návrhů bez varování však změnil +18,44 na −6,14 USDC. V hlavním testu na všech vstupech podle varování vedla tříminutová prodleva k výsledku −24,49 USDC a nižší likvidita k −14,94 USDC. Při první kontrole na 112 pozicích bylo Brierovo skóre 0,2494 proti 0,2521 u tréninkové četnosti. Chyba odhadu velikosti rozdílu byla vyšší než u nulového odhadu.

## Vedlejší výsledek při plošném poklesu o 3 %

| Plnění | Model | Bez 3 nejlepších dní | Hodinový prodej | Model jen na novějších 539 dnech | Novější bez 3 nejlepších dní |
|---|---:|---:|---:|---:|---:|
| Běžné | +87,51 | +53,28 | +77,41 | +26,05 | +13,19 |
| Prodleva 3 min | +38,30 | +17,04 | +19,75 | +3,95 | −4,27 |
| Nižší likvidita | +73,15 | +39,97 | +53,71 | +21,16 | +9,44 |

Za běžných podmínek se provedlo 54 nákupů, 35 vydělalo. Největší propad účtu byl 0,0664 %. Zisk činil 0,875 % kapitálu za 993 dní. Celkem 26 rozhodnutí o prodeji nastalo po pěti minutách, 14 po deseti a 10 po patnácti. V novější části běžný hodinový prodej s +28,93 USDC model překonal. Rozdíl modelu proti hodinovému prodeji za všech 993 dní byl +10,11 USDC. Při převzorkování 28denních bloků má orientační 95% interval od −28,97 do +50,38 USDC.

Dodatečně jsme 10 000krát náhodně přerozdělili časy prodeje mezi 54 stejnými nákupy. Zachovali jsme objem jednotlivých nákupů a ochranný prodej. Průměrný zisk byl 77,35 USDC. Přibližně 8,6 % náhodných přiřazení dosáhlo alespoň výsledku modelu. Pevná desetiminutová varianta na stejných nákupech vydělala 81,40 USDC a patnáctiminutová 80,49 USDC. Na novějších 539 dnech přineslo přiřazení podle modelu proti náhodnému průměru navíc pouze 1,64 USDC. Vliv zkrácení držení je podstatný. Další přínos konkrétních rozhodnutí zůstává nejistý.

## Kontrola

Postupně spustit `paths134.py`, `liquidate134.py`, `score134.py`, `audit134.py` a `shuffle134.py`. Ověřeno 216 simulací a shoda hodinových kontrol se studií 133. Při jednotném rozpočtu jsme ověřili totožnost nákupů a rozdíl mezi okamžitým prodejem a pokračováním s modelem. Lokální [výsledky](reports/paths134/result.json), [kontrola](reports/paths134/audit.json) a [náhodné přiřazení](reports/paths134/shuffle.json).
