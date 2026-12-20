# Může se bot učit i ve dnech bez nákupu?

**Ano.** U každé příležitosti můžeme uložit stav trhu a později přehrát hypotetický obchod. Neznámou zůstane skutečná cena plnění, zejména u rychlých změn knihy. [Interaktivní porovnání](reports/shadow/index.html) ukazuje první samostatný test. Běžící účty se jím neřídí.

## Co jsme zjistili

Test používá místní archiv Binance Spot a již spočtené minutové simulace doplňkových nákupů. Každý model dostal stejných 2 046 příkladů za rok 2022. Od ledna 2023 do listopadu 2026 jsme hodnotili 1 426 dní, pro které máme potřebná data. Pro model se všemi příležitostmi přibylo 7 790 příkladů. Z původních 9 865 řádků s běžnými náklady nemělo 29 žádné plnění. Tyto řádky se do učení nezapočítaly.

| Model s kombinacemi ukazatelů | Počet nákupů | Ziskové týdny z 202 | Čistý výsledek | Na obchod |
|---|---:|---:|---:|---:|
| Bez aktualizací po roce 2022 | 267 | 66 | −66,18 | −0,25 |
| Učení jen z vlastních nákupů | 213 | 71 | −43,01 | −0,20 |
| Učení ze všech dostupných příležitostí | 77 | 37 | −13,21 | −0,17 |

Částky v USDT jsou součty výsledků doplňkových obchodů do 125 USDT. Hlavní signály mají přednost a jejich výsledky sem nevstupují. Vynechat nákup znamená nulový příspěvek. Čísla proto nelze zaměňovat za roční výnos účtu 20. Při horší likviditě a vyšším skluzu ztratily stejné tři postupy 144,55, 113,61 a 39,63 USDT.

U poslední varianty vyšlo 51 ze 77 obchodů ziskově. Model snížil ztrátu zejména omezením počtu nákupů. Do alespoň jednoho obchodu vstoupil jen v 55 z 202 úplných týdnů. V jednodušším modelu bez kombinací vyšly při průběžném učení ze všech příležitostí všechny odhady záporné. Výsledek bez nákupů je pro náš cíl nedostatečný.

### Co znamená srovnání s náhodou

Pro každou kombinaci měsíce, měny a času jsme náhodně vybrali stejný počet dostupných obchodů bez opakování. V 5 000 výběrech pro poslední variantu byl medián −21,11 USDT, pátý až devadesátý pátý percentil −43,54 až −1,55 USDT. Model s výsledkem −13,21 USDT se vešel do tohoto rozmezí. Referenční výběr zná konečné počty obchodů a může kombinovat různé časy stejného dne. Slouží k posouzení výběru příležitostí. Nepředstavuje obchodovatelnou strategii ani statistický důkaz výhody.

## Jak probíhá učení

1. V 00.00, 04.00, 08.00, 12.00, 16.00 a 19.30 UTC hledáme nejslabší pár za předchozí čtyři hodiny z ETH, SOL, XRP a DOGE proti USDT. Vstupy zahrnují změny ceny a BTC, relativní pokles, obrat, kolísání, polohu v cenovém rozpětí a podíl agresivních nákupů. Ten je odvozený z provedených transakcí. Historickou hloubku knihy tento test nemá.
2. První kladný odhad spustí jediný pokus dne s plánovaným vstupem o 15 minut později. Při neprovedení další pokus nenásleduje. Náklady a výstupy přebíráme ze simulátoru v `entry_clock.py`, včetně minutového zpoždění nákupu, stop-lossu 8 %, cíle 0,6 % a časového omezení. Nevybraným příležitostem přiřadíme samostatné simulace bez nároku na skutečnou hotovost.
3. Výsledek je čistá změna v USDT přepočtená na rozpočet 125 USDT. Používáme průběžnou hřebenovou regresi se stálou penalizací 0,1. Počáteční standardizace pochází pouze z roku 2022. Rozšířený model přidává druhé mocniny a dvojice ukazatelů. U obou modelů rozlišujeme měnu a čas. Starší pozorování mají poločas váhy 180 dní.
4. Výsledky lze přidat až po skončení dne. Rozhodnutí testujeme před tímto krokem podle principu [postupného hodnocení s opožděnou zpětnou vazbou](https://riverml.xyz/latest/api/evaluate/progressive-val-score/). Časové pořadí brání tréninku na budoucnosti, viz [dokumentaci časového dělení dat](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).
5. U šesti modelů jsme na 48 kontrolních dnech přepočítali koeficienty znovu z celé dostupné minulosti. Zkontrolovali jsme také volby vstupů a součty. Historická data už sloužila k jiným experimentům, takže potřebujeme další hodnocení na nově přicházejících datech. Riziko výběru zdánlivého vítěze z mnoha pokusů popisuje studie [The Probability of Backtest Overfitting](https://escholarship.org/uc/item/4w1110bb).

## Další možnosti

| Přístup | Kdy dává smysl | Hlavní omezení |
|---|---|---|
| Učení z vynechaných vstupů účtu 23 | Ukládat okamžiky cenového signálu i při slabé poptávce a sledovat, co by se stalo po nákupu. | Pětisekundové souhrny nestačí k přesnému přehrání sekundového plnění. Potřebujeme nové záznamy knihy a časů příjmu. |
| Samostatný odhad pravděpodobnosti zisku a velikosti ztráty | Oddělit časté malé výhry od vzácných velkých ztrát. Porovnat očekávaný čistý výsledek s hotovostí. | Na několik velkých ztrát se model snadno přizpůsobí. Posoudit i nejhorší týdny a horší plnění. |
| [Kontextový bandita](https://vowpalwabbit.org/docs/vowpal_wabbit/python/latest/tutorials/python_Contextual_bandits_and_Vowpal_Wabbit.html) | Volit mezi strategiemi při dostupnosti výsledku jen vybrané akce. | U simulátoru dokážeme ocenit i alternativy. Výhodnější první krok je uložit tato pozorování a využít je všechna. |
| Posilované učení | Později pro řadu provázaných rozhodnutí o vstupu, velikosti a výstupu. | Model může využívat chyby simulátoru. Nejprve ověřit plnění a mít dost samostatných obchodních epizod. |

Nejbližší smysluplný pokus je samostatné měření vedle účtu 23. Předem určit podmínky, sloučit opakované snímky stejného odrazu do jedné příležitosti, uložit přesnou prognózu před vstupem a zmrazit ji do ukončení simulovaného obchodu. Při mezeře v datech uvést neznámý výsledek. Porovnat s původním účtem, variantou bez filtru a hotovostí včetně týdnů bez obchodu. Automatické převzetí modelu do běžících strategií zatím nedoporučuji.

## Opakování výpočtu

Používá místní data staršího experimentu `entry_clock.py`. Výsledky vznikají v `reports/shadow`.

```powershell
python shadow_learning.py
python shadow_audit.py
python shadow_report.py
python -m unittest -q test_shadow_learning
```
