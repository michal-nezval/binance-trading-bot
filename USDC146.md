# Prodeje převažují, cena se drží

**Po ověření knihy objednávek se uskutečnilo 62 nákupů, z toho 60 mimo dny velkých výprodejů. Účet ztratil 59,16 USDC.** Ztráta před započtením nákladů činila 16,71 USDC. Při spojení s rychlými plošnými výprodeji a s hodinovým prodejem klesl výsledek z +99,43 na +41,81 USDC. Pravidlo se do běžících účtů nepřidává.

## Podmínky při nákupu

[Plán](plan146.json) se týká původních osmi párů USDC od 29. 6. 2025 do 19. 12. 2026. Každých pět minut od 00.20 do 22.15 UTC hodnotíme dvě po sobě jdoucí období.

1. Za prvních patnáct minut měna ztratila alespoň 1 % od otevření do uzavření.
2. V následujících pěti minutách dosáhl obrat alespoň 50 000 USDC, prodeje iniciované prodávajícími měly alespoň dvojnásobný objem v USDC proti nákupům iniciovaným kupujícími a cena na konci byla alespoň na úrovni otevření tohoto úseku. V každé minutě proběhl obchod.

Při prvním splnění pravidla zvolíme měnu s největším rozdílem prodejního a nákupního obratu. Kniha potvrdí nákup, pokud během druhého úseku neklesl ani střed nejlepší nákupní a prodejní ceny, ani souhrnná hodnota nákupních objednávek v prvních pěti úrovních. Ze dvou snímků nedokážeme určit, kdo objednávky doplnil nebo rušil. Při odmítnutí signálu už daný den nehledáme další.

Našli jsme 160 návrhů. V 27 případech chyběl alespoň jeden použitelný snímek, 63 případů prošlo podmínkami a 70 jimi neprošlo. Jako kontrolu jsme simulovali i samostatné účty pro nákup bez filtru, nákup při opačném výsledku filtru a nákup BTC ve stejnou chvíli. Klasifikaci jsme ověřili nezávislým výpočtem ze skutečných minutových objemů a uložených snímků.

## Výsledky za 539 dní

Všechny účty začaly s 10 000 USDC. Na nákup vyčlenily nejvýše 500 USDC a 5 % aktuální hotovosti. Běžné plnění využilo maximálně 1 % skutečného objemu ve směru objednávky během nákupní minuty a při prodeji až do uzavření pozice. Na obou stranách počítáme s minutovým zpožděním, poplatkem 0,1 % a skluzem 0,05 %. Prodej po hodině od rozhodnutí nebo při 3% ochranném poklesu. Kombinovaná zátěž zvyšuje prodlevu na tři minuty a skluz na 0,15 %, podíl na objemu snižuje na polovinu. Historie už byla použita pro dřívější pokusy.

| Varianta | Nákupy | Čistý výsledek v USDC | Na 1 000 USDC nákupů | Čistý výsledek v zátěži |
|---|---:|---:|---:|---:|
| Všechny návrhy | 159 | −120,47 | −3,90 | −111,95 |
| Oba snímky dostupné | 132 | −100,88 | −3,74 | −98,11 |
| Kniha potvrdila nákup | 62 | −59,16 | −4,17 | −65,97 |
| Kniha nákup nepotvrdila | 70 | −41,76 | −3,26 | −32,25 |
| BTC v čase potvrzení | 63 | −131,11 | −4,20 | −181,08 |
| Potvrzení a prodej za 10 minut | 62 | −46,66 | −3,29 | −42,43 |
| Samotné rychlé výprodeje | 20 | +99,43 | +11,92 | −21,33 |
| První z potvrzení a rychlého výprodeje | 80 | +41,81 | +1,90 | −82,87 |

U 47 z 62 potvrzených nákupů se podařilo nakoupit pouze část rozpočtu. Celkem se využilo 14 178,63 USDC. U BTC to bylo 31 232,64 USDC. Samotné porovnání absolutních ztrát proto výrazně nadhodnocuje přínos výběru měny. Ziskových bylo 21 potvrzených obchodů, poplatky činily 28,30 a skluz 14,15 USDC. Největší propad hodnoty účtu dosáhl 0,684 %.

V období do konce března 2026 skončily potvrzené nákupy na −37,29 USDC, od dubna na −21,92 USDC. Každá část začala s původním kapitálem. Orientační 95% interval čistého výsledku při převzorkování 28denních bloků za celé období byl od −114,64 do −16,61 USDC. Přidání potvrzených nákupů k rychlým výprodejům snížilo zisk o 57,62 USDC s intervalem rozdílu od −113,04 do −15,43 USDC.

## Kontrola

Zpracováno 72 330 231 jednotlivých transakcí. Druhý výpočet ověřil všech 539 dní a 160 návrhů z původních minutových dat a snímků. Součet obchodů včetně opakování přes jednotlivé scénáře a výběry dní je 10 121. Ověřena shoda hodinové kontroly se [studií 135](USDC135.md). V prostředí projektu spustit postupně `absorb146.py`, `score146.py` a `audit146.py`.

[Signály](reports/absorb146/signals.csv) · [Účty](reports/absorb146/result.json) · [Kontrola](reports/absorb146/audit.json)
