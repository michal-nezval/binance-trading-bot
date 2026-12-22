# Přenos strategie na dalších osm párů USDC

**Na nové skupině vydělala strategie po nákladech 52,60 USDC za 518 dní. Přidání těchto signálů k původním zvýšilo čistý výsledek účtu z 96,81 na 99,20 USDC.** Vzniklo jen šest samostatných obchodních dní oproti požadovaným třiceti. Jejich společný příspěvek činil 0,57 USDC. Pravidla virtuálních účtů se nemění.

## Výběr bez použití výsledků testu

[Plán](plan145.json) vyšel ze dvou dříve sestavených seznamů šestnácti měn pro jiná měření. Vyřazeny byly původní BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE už tím, že na seznamech nebyly. Z [veřejného archivu Binance](https://github.com/binance/binance-public-data) jsme získali červnová data a ověřili kontrolní součty. ETC nemělo dostupný červnový soubor USDC a SUSHI nemělo úplný měsíc. Ze zbývajících 14 měn jsme pevně vybrali osm podle mediánu denního obratu za červen 2025. Následující měsíce jsme stáhli až po uložení výběru.

| Pár | Medián denního obratu v milionech USDC |
|---|---:|
| AAVE/USDC | 8,28 |
| LTC/USDC | 5,39 |
| NEAR/USDC | 4,95 |
| AVAX/USDC | 4,91 |
| BCH/USDC | 4,17 |
| UNI/USDC | 3,80 |
| TRX/USDC | 2,23 |
| DOT/USDC | 2,13 |

Test od 1. 7. 2025 do 30. 11. 2026 přenáší [pravidla 135](USDC135.md) na jiné páry v dříve zkoumaném období. Časové období tedy není nezávislé. Každá skupina samostatně vyhodnocuje po pěti minutách pokles alespoň čtyř z osmi měn o 3 % během 15 minut. Nakupuje nejvíce zasaženou měnu. [Prodejní model](USDC134.md) používá ukazatele příslušné skupiny bez nového trénování. Na společném účtu rozhoduje první signál dne, při shodě času má přednost původní skupina.

## Čistý výsledek v USDC

Každý účet začíná s 10 000 USDC. Nákup nejvýše za 500 USDC a 5 % hotovosti. Běžně počítáme s minutovou prodlevou, až 1 % skutečného objemu ve směru objednávky, poplatkem 0,1 % a skluzem 0,05 % na každé straně. Kombinovaná zátěž zahrnuje tříminutovou prodlevu, podíl 0,5 % a skluz 0,15 % na každé straně. Počty nákupů a výsledky bez tří nejlepších dní platí pro běžné provedení.

| Skupina a prodej | Nákupy | Běžně | Bez tří nejlepších dní | Prodleva 3 min | Kombinovaná zátěž |
|---|---:|---:|---:|---:|---:|
| Původní, model | 20 | +96,81 | +48,85 | +9,90 | −9,43 |
| Nová, model | 24 | +52,60 | +13,53 | +13,22 | +7,20 |
| Nová, za 10 minut | 24 | +61,64 | +7,60 | +16,28 | +11,63 |
| Nová, za hodinu | 24 | +88,39 | −14,44 | +40,15 | +25,11 |
| První ze skupin, model | 26 | +99,20 | +51,24 | +8,20 | −10,40 |

Z nových 24 nákupů modelu bylo 13 ziskových. Hrubý zisk 66,11 USDC snížily poplatky 9,01 a skluz 4,50 USDC. Pouze pět nákupů využilo celý rozpočet. Na nákupy šlo celkem 4 476,91 USDC z možných 12 000. Počítáme i velmi malé částečné nákupy. Případná omezení minimální velikosti zbytku při prodeji simulace nemodeluje. Největší propad hodnoty účtu s modelem byl 0,112 %, při prodeji za hodinu 0,437 %. Po vynechání tří nejlepších dní v kombinované zátěži model ztratil 6,51 USDC.

## Které příležitosti skutečně přibyly

- V 17 dnech obě skupiny vydaly signál ve stejnou minutu. Nová skupina na nich samostatně vydělala 53,00 USDC. Společný účet použil původní nákup.
- V šesti dnech se ozvala jen nová skupina. Tyto nákupy přinesly dohromady 0,57 USDC.
- Dne 23. září 2026 navrhla nová skupina NEAR o pět minut dříve než původní DOGE. Ztráta byla o 1,83 USDC menší. To vysvětluje většinu rozdílu mezi účty.
- Dva signály měla jen původní skupina.

Orientační 95% interval rozdílu mezi společným a původním účtem při párovém převzorkování 28denních bloků vyšel od −0,09 do +6,59 USDC. Pro samotnou novou skupinu proti hotovosti vyšel od +10,72 do +104,75 USDC. Výsledek je citlivý na podmínky plnění a neprokazuje výhodu naučeného prodeje proti pevnému času.

## Reprodukce

Uloženo přibližně 200 MB nových dat. Ověřeno 136 celých měsíčních souborů pro test a 878 580 jednotlivých transakcí na 24 vybraných dnech a párech. Všech 72 simulací s celkem 1 572 nákupy včetně opakování prošlo kontrolou denních zůstatků. Původní skupina ve srovnání s 539 dny studie 135 vynechává 21 dní bez návrhu. Výsledky provedení všech původních obchodů souhlasí.

V prostředí projektu spustit postupně `source145.py select`, `source145.py download`, `signals145.py signals`, `signals145.py trades`, `score145.py` a `audit145.py`.

[Výběr](reports/transfer145/selection.json) · [Časy nákupů](reports/transfer145/signals.csv) · [Výsledky](reports/transfer145/result.json) · [Rozklad výnosu](reports/transfer145/audit.json)
