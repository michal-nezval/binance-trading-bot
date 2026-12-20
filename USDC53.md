# Učení z nejvýnosnějších obchodů a podobných ztrát

20. prosince 2026 · Binance Spot · historické simulace

**Model našel situace, ve kterých častěji nastává velký pohyb. Směr předpovídal mnohem hůře.** Poslední varianta dosáhla za 699 dní výsledku +1,61 USDC na účtu o počáteční hodnotě 10 000 USDC. Při prodlevě tři minuty nebo po vynechání nejlepších tří dní prodělala. Do průběžného obchodování jsme ji nezařadili.

## Jak vznikla knihovna příkladů

Každou čtvrthodinu od půlnoci do 23.15 UTC jsme zkusili samostatný virtuální nákup za 125 jednotek měny účtu. Velká výhra znamená čistý zisk alespoň 1,25 po započtení poplatků, skluzu a dostupného objemu. Velká ztráta znamená čistou ztrátu alespoň 1,25 nebo neuzavřenou pozici na konci dne. Ostatní příklady zahrnují i neuskutečněné nákupy. Prodej má pevně daná [pravidla pokusu 40](USDC40.md). Budoucí maximum se pro určení výstupu nepoužívá. Překrývající se pokusy nelze sčítat jako výnos účtu.

| Období | Příležitosti | Velké výhry | Skupiny výher | Velké ztráty nebo zůstatek |
|---|---:|---:|---:|---:|
| USDT leden 2022 až březen 2024 | 613 632 | 36 794 | 7 630 | 76 657 |
| USDC duben 2024 až listopad 2026 | 731 696 | 23 200 | 6 050 | 48 578 |
| Celkem | 1 345 328 | 59 994 | 13 680 | 125 235 |

Párům BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE přiřazujeme každý den jedinou měnu účtu. Stejnou událost na USDT a USDC tedy nezapočítáváme dvakrát. Vynecháváme první den každé řady, dvě data s výpadky a následující dny potřebné k načtení historie. Za novou skupinu považujeme první velkou výhru pro pár v daném dni nebo výhru, které nepředcházela další v posledních čtyřech čtvrthodinách. Ani tak nejsou skupiny statisticky nezávislé.

[Všechny výhry a vstupní okolnosti](reports/ungroup53/winner_inputs.csv) · [Časy prodeje a plnění](reports/examples51/winners.csv) · [Celkové počty](reports/examples51/inventory.csv) · [Úplná trénovací data](data/examples51/dataset.npz)

Každý vstup má 34 údajů včetně výnosů za 15 minut až den, volatility, RSI, klouzavých průměrů, MACD, objemu, podílu aktivních nákupů, počtu obchodů, pohybu bitcoinu, šíře trhu a času do půlnoci. Historická kniha objednávek dosud nepokrývá celé období. Tyto modely používají minutové svíčky. V souboru výher jsou výsledek a označení začátku skupiny pouze ke zpětné kontrole. Vstupy modelu začínají sloupcem `r15`.

## Pokus 51 · Rozpoznání velkých výher

První model dostal 818 928 příkladů včetně 42 170 velkých výher před testem. Na začátku každého čtvrtletí se učil znovu jen z předchozích dní. Poslední den před začátkem čtvrtletí jsme vynechali. Vyhodnocení pokrývá leden 2025 až listopad 2026. Data za tato období byla použita již v dřívějším vývoji.

Model LightGBM odhadoval pravděpodobnosti všech tří výsledků při zachování přirozeného poměru tříd. Pro rozhodování jsme použili průměrný čistý výsledek každé třídy z trénovací historie. Bot mohl nakoupit, pokud byl očekávaný výsledek kladný a pravděpodobnost velké výhry překročila pravděpodobnost velké ztráty.

| Vyhodnocení na USDC | Příležitosti | Podíl velkých výher | Podíl velkých ztrát nebo zůstatků |
|---|---:|---:|---:|
| Celý test | 525 648 | 3,39 % | 7,32 % |
| Horní 1 % odhadované pravděpodobnosti výhry | 5 259 | 21,58 % | 30,86 % |
| Nejlepší přijatelný pár v daný okamžik | 219 | 17,81 % | 21,46 % |

Horní procento počítáme zpětně v každém čtvrtletí jen k vyhodnocení. Konkrétní hranice nebyla botovi při rozhodování známá. Model dokázal zahustit výskyt velkých výher asi 6,4krát. Ve stejném výběru však bylo 1 623 nepříznivých případů oproti 1 135 velkým výhrám.

[Plán 51](plan51.json) · [Přesnost podle období](reports/examples51/recognition.csv) · [Trénovací období](reports/examples51/models.csv) · [Výsledky](reports/examples51/simulation.csv)

## Pokusy 52 a 53 · Přímé porovnávání dvojic

Ke každému vybranému vítězi hledáme dosud nepoužitý ztrátový případ stejného páru ve stejném měsíci, v jiném dni a s rozdílem do 10 % v ukazateli ATR. Pořadí členů trénovací dvojice náhodně střídáme. Druhý model se učí přidělit lepší skóre vítězi. Při rozhodování zná jen současné vstupy. Může odmítnout nákup navržený modelem 51, pokud jeho skóre nepřekoná medián skóre trénovacích dvojic daného páru.

První verze vybírala pro učení pouze začátky skupin. U 4 142 takových dvojic v testu zařadila výhru správně v 77,64 % případů. Podmínka začátku však závisí na výsledku předchozích hypotetických obchodů, který v době nákupu ještě nemusí být znám. Už samotné obrácení znaménka výnosu poslední čtvrthodiny by na této vybrané sadě dosáhlo přibližně 75,5 %. Při rozšíření na 16 395 dvojic bez podmínky začátku skupiny úspěšnost modelu klesla na 50,56 %.

Proto pokus 53 tuto podmínku odstranil i při učení. První trénovací období obsahovalo 39 601 dvojic a poslední 55 310. Na stejných 16 395 testovacích dvojicích uspěl v **52,68 %** případů. Mezi jednotlivými obdobími se výsledek pohyboval od 47,20 % do 57,10 %. Tento údaj měří správné pořadí dvou předem známých protikladných výsledků. Neříká, kolik samostatných nákupů skončí v zisku.

[Dvojice s okolnostmi před nákupem](reports/ungroup53/paired_inputs.csv) · [Rozdíly ukazatelů](reports/ungroup53/profiles.csv) · [Čtvrtletní vývoj](reports/ungroup53/folds.csv) · [Kontrola zkreslení 52](reports/contrast52/bias.csv) · [Kontrola 53](reports/ungroup53/bias.csv)

## Výsledky virtuálního účtu

| USDC | Obchody | Čistý výsledek | Leden až listopad 2026 | Prodleva tři minuty | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|
| 51 tři kategorie výsledku | 102 | −5,32 | −4,40 | −8,46 | −27,55 |
| 52 porovnání začátků skupin | 90 | +2,28 | −4,32 | −7,92 | −19,47 |
| 53 porovnání bez podmínky začátku | 96 | +1,61 | −4,81 | −0,95 | −20,97 |

Poslední model nakupoval ve 36 dnech a uzavřel 39 ziskových obchodů. Hrubý zisk 25,59 USDC snížily poplatky 15,98 a skluz 7,99 USDC. Výsledek +1,61 USDC odpovídá přibližně +0,016 % za celých 699 dní. Největší propad hodnoty účtu činil 0,27 %. Přepočet s menší účastí na trhu a vyššími náklady skončil na −0,57 USDC. Při opakovaném výběru 28denních bloků se prostředních 95 % výsledků pohybovalo od −38,14 po +39,53 USDC. Přenos na USDT má jen tři obchody. Žádný model nesplnil podmínky pro nasazení.

Největší otevřenou otázkou je rozlišení směru ještě před začátkem pohybu. Dalším zdrojem pro srovnání těchto dvojic bude změna nabídky a poptávky v knize. Je třeba použít jen údaje dostupné před nákupem, sledovat chybějící pokrytí a vyhradit nové období pro konečné ověření.

[Plán 52](plan52.json) · [Plán 53](plan53.json) · [Simulace 52](reports/contrast52/simulation.csv) · [Simulace 53](reports/ungroup53/simulation.csv) · [Obchody 53](reports/ungroup53/trades.csv) · [Náklady](reports/ungroup53/costs.csv)

## Dřívější kontrola prodeje a potvrzení nákupu

Pokus 48 nahradil dvě klesající svíčky pohyblivou hranicí ve vzdálenosti trojnásobku ATR v rozsahu 0,6 až 3 %. Výchozí hranice je odvozena jen z posledních 14 uzavřených svíček při nákupu. Ochranný prodej při poklesu o 3 % a uzavření do půlnoci zůstaly. U BTC modelu 45 se délka držení na stejných vstupech v mediánu změnila ze 105 na 420 minut. Všech 47 původních nákupů s delším držením by dalo +22,83 USDC, pozice by se však překrývaly. Na jednom účtu vzniklo 28 obchodů, 27 s původním vstupem a jeden nový. Zisk +5,31 USDC se bez tří nejlepších dní změnil na ztrátu 13,33. U modelů 40 a 42 byl účet v šesti scénářích zastaven kvůli neprodanému zůstatku LINK nebo DOGE. Při uzávěrce jsme mu připsali nulovou hodnotu.

Pokus 49 přetrénoval BTC přímo na nový prodej a prodělal 125,92 USDC na 340 obchodech. Pokus 50 navíc čekal na opakovanou kladnou předpověď a vyšší závěrečnou cenu. Ztráta klesla na 76,29 USDC při 232 obchodech. Ani tady změna nestačila k zisku.

[Párové srovnání 48](reports/trail48/compare.csv) · [Kontrola 48](reports/trail48/audit.json) · [Výsledky 49](reports/refit49/simulation.csv) · [Výsledky 50](reports/confirm50/simulation.csv)

### Opakování učení z příkladů

```powershell
python examples51.py
.\.venv\Scripts\python.exe winners51.py
python review51.py
.\.venv\Scripts\python.exe contrast52.py
python review52.py
python bias52.py
.\.venv\Scripts\python.exe ungroup53.py
python cases53.py
```
