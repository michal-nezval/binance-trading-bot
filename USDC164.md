# Dvě strategie na stejném virtuálním účtu

**Při kapitálu 10 000 USDC vynesla kombinace o 128,88 USDC víc za 993 dní.** Orientační 95% interval rozdílu při párovém převzorkování v blocích 28 dní sahá od −202,18 do +505,90 USDC. Druhá nesplněná podmínka [plánu](plan164.json) je ztráta v novější části při současném zhoršení plnění a vynechání tří nejlepších dní. Účet 160 zůstává beze změny.

Od 1. 4. 2024 do 19. 12. 2026 přehráváme [nákupy po plošném poklesu](USDC158.md) a od 2. 5. 2024 také [nákupy při růstu BTC](USDC163.md). Pro růstovou strategii lze ráno využít nejvýše polovinu rozpočtu na vstupy, tedy 1 000 z 2 000 USDC. Při poklesu zůstává k dispozici nevyužitá část. Do dokončení prodeje držíme rezervovanou celou částku vyplněného pokynu a další nákup téže měny blokujeme. Účet zastavuje nové vstupy při propadu 2 %. Historie byla opakovaně použita při vývoji.

| Běžné plnění po nákladech | Pouze pokles | Kombinace s rezervou |
|---|---:|---:|
| Čistý zisk v USDC | 1 187,66 | 1 316,55 |
| Roční přepočet | 4,21 % | 4,65 % |
| Maximální propad | 0,54 % | 1,09 % |
| Dny s nákupem | 36 | 79 |
| Ziskové dny | 26 | 45 |
| Bez tří nejlepších dní v USDC | 632,56 | 828,85 |
| Bez 10. října 2025 v USDC | 1 136,24 | 1 265,12 |

Ve čtyřech dnech se sešly obě strategie. Růstové nákupy vydělaly 205,11 USDC, výnos nákupů po propadu klesl o 76,22 USDC. Rozdíly jsou počítány před zaokrouhlením.

V posledních 539 dnech při samostatném startu vzrostl čistý zisk z 379,97 na 464,58 USDC. Při prodlevě tří minut, poloviční dostupnosti objemu a skluzu 0,15 % na každé straně se výsledek zlepšil z −15,45 na +105,69 USDC, bez tří nejlepších dní z −91,10 na −5,78 USDC. Vedlejší varianta bez rezervy vydělala za celé období při běžném plnění 1 377,39 USDC, při samotné delší prodlevě se zastavila 12. 11. 2024 kvůli propadu.

[Výsledky](reports/joint164/result.json) · [Kontrola](reports/joint164/audit.json) · [Rozhodnutí](reports/joint164/decisions.csv) · [Pokyny](reports/joint164/orders.csv) · [Denní změny](reports/joint164/daily.csv)

Spuštění ve virtuálním prostředí postupně přes `python score164.py`, `python audit164.py` a `python -m unittest test_joint164`. Kontrola prošla pro 96 simulací včetně 24 porovnání se studií 158. Další nezávislé měření původní strategie sleduje [účet 160](USDC160.md).
