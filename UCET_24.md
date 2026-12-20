# Účet 24 a průběžné učení

[Živý přehled](reports/learning24/paper.html) ukazuje zvlášť účet, příležitosti pro učení a noční verze modelu. Používáme veřejná data Binance Spot a počáteční zůstatek 10 000 virtuálních USDT. Bot nemá přístup k účtu na burze.

## Co může bot udělat

- Po přibližně 15 minutách souvislých dat může nakupovat podle pravidel podobných účtu 23. Vyžaduje pokles alespoň 0,8 %, odraz o 0,15 až 0,60 %, růst za posledních 30 sekund a převahu poptávky. Alespoň v 60 % vzorků z poslední minuty musí nákupní strana tvořit nejméně 55 % sledované hloubky.
- Drží nejvýše jednu pozici. Jeden nákup využije nejvýše 1,25 % hotovosti. Platí limit tří nákupů za den UTC a půlhodinová přestávka po prodeji. Od 22.55 UTC nové vstupy nepovolujeme.
- Nákup i prodej čekají na další knihu se zpožděním nejméně sekundy podle burzy i lokálního příjmu. Plnění respektuje dostupné množství až na pěti cenových úrovních. Zahrnuje poplatek 0,10 % a rezervu na skluz 0,05 % na každé straně.
- Pokyn k virtuálnímu prodeji vzniká při poklesu nejlepší nákupní ceny o 0,8 % proti vstupu, při dosažení čistého cíle 1,5 % nebo po hodině. Výpadek či pohyb trhu může výsledek zhoršit. Účet negarantuje hranici ztráty.

## Jak vzniká tréninkový příklad

Proces `paper24` přijímá přes vlastní WebSocket změny knih pro BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE proti USDT. Vyhodnocuje až jeden snímek za sekundu na pár. Z databáze procesu `basket` čte objem, podíl agresivních nákupů a počet obchodů z poslední dostupné uzavřené čtvrthodiny. Záznam o pozorování musí být starý nejvýše dvě minuty. Bez něj se další příklad ani nákup nevytvoří. Již držená pozice se dál řídí knihou.

Při první vhodné příležitosti ve čtvrthodině a při odrazech s převahou kupujících či bez ní bot ukládá stav trhu. Opakované podněty stejného druhu omezuje. Šestnáct vstupů zachycuje mimo jiné spread, hloubku a změnu převahy v knize, pokles a odraz, minutovou volatilitu, jednoduchý čtrnáctiperiodový RSI, objem a aktivitu kupujících.

I vynechanou příležitost bot sleduje s vlastním hypotetickým rozpočtem do 125 USDT. Tyto výsledky se mohou překrývat. Nejsou nezávislé a jejich součet není výnosem účtu. Při výpadku, restartu či chybějícím plnění nepoužije nedokončený příklad pro trénink. Otevřenou pozici účtu po restartu zachová, čekající nákup zruší.

## Kdy se změní rozhodování

1. Po půlnoci UTC při prvním čerstvém snímku bot vezme dokončené příklady uzavřené před půlnocí za posledních 90 dní. Při alespoň 32 příkladech natrénuje lineární regresi s penalizací velikosti koeficientů. Váha příkladu se každých 30 dní sníží na polovinu. Odhadovaný čistý výnos pozice musí pro vstup překročit 0,10 %.
2. Nová verze zaznamenává své odhady předem. Porovnání zahrne sedm následujících kalendářních dní UTC po dni vytvoření. V každém dni musí existovat alespoň jeden použitelný výsledek. Tato podmínka nezaručuje celodenní pokrytí.
3. Na stejných dokončených příležitostech bot zvlášť přehraje obě rozhodování s omezením souběhu pozic, přestávkou a denním limitem. Pracuje s uloženými hypotetickými plněními. Srovnávací výsledek se může lišit od deníku účtu, zejména při výpadcích.
4. Kandidát potřebuje alespoň pět dokončených obchodů, kladný čistý výsledek a lepší výsledek než původní strategie. Pokud se mezitím strategie změnila, kandidát se vyřadí. Při tréninku 20. prosince 2026 připadá první možné převzetí na 28. prosince v 01.00 pražského času.

Jde o experimentální kritéria. Opakovaná porovnání na překrývajících se týdnech mohou vybrat náhodného vítěze. Výsledek po převzetí je třeba sledovat odděleně. Cíl 30 % ročně při maximálním propadu do 20 % z tohoto testu nelze potvrdit.

## Provoz a kontrola

[Pokyny k Plánovači Windows](README.md) platí i pro účet 24. Vyžaduje běžící počítač s přihlášeným uživatelem, internet, Python s NumPy a Node.js. Data zůstávají v `data/learning24.sqlite3`, provozní záznam v `data/paper-runtime/paper24.log`. [Deník](reports/learning24/trades.csv) a [posledních 2 000 příležitostí](reports/learning24/opportunities.csv) se obnovují automaticky. Testy spustí `python -m unittest -q test_paper24`.

## Porovnání tří modelů

[Živý přehled](reports/learning24/contest/live.html) sleduje samostatný proces `contest24_live`. Od 19. prosince 2026 v 18.57 UTC čte příležitosti účtu 24 jen pro čtení. Ukládá vlastní odhady do `data/contest24.sqlite3`. Všechna rozhodnutí účtu 24 dál řídí původní mechanismus. Žádný výsledek tohoto srovnání nemůže model automaticky nasadit.

Všechny tři modely dostávají stejných 16 vstupů a stejné dokončené příklady za předchozích 90 dní. Každých 30 dní klesne váha příkladu na polovinu. Trénink vyžaduje 32 výsledků před půlnocí UTC. Každý den se zkouší aktuální verze. To se liší od sedmidenního hodnocení jedné neměnné verze v samotném účtu.

- Lineární regrese používá stejnou penalizaci jako účet 24.
- Model podobných situací počítá vážený průměr z 32 nejbližších příkladů. Vzdálenost upravuje podle variability vstupů v tréninku.
- Soubor 24 regresních stromů zkouší při každém rozdělení pět náhodných možností. Stromy mají hloubku nejvýše čtyři a alespoň 16 příkladů v každém listu.

Pozorovatel každé dvě sekundy zkontroluje nové příležitosti. Předpovědi vytváří pouze z uložených vstupů. Čas zaznamená po potvrzení zápisu do vlastní databáze. Do přehledu přijme jen předpovědi uložené do deseti sekund od zpracování vstupu a před uzavřením výsledku. Chybějící odhady se zpětně nedoplňují. Jde o předpověď konečného výsledku, která může vzniknout až po simulovaném nákupu. [Export odhadů](reports/learning24/contest/live.csv) i přehrání rozhodnutí pokrývají nejvýše posledních 30 kalendářních dní včetně dneška.

### Samostatné učení na odrazech

Od 20. prosince 2026 v 10.51 UTC sleduje tentýž proces i [tři modely pro odrazy](reports/learning24/contest/rebounds.html). Verze `rebound-v1` přijímá pouze události `bounce` a `pressure`. Při startu měla 487 uzavřených příkladů ze záznamů knihy a objemů na ADA, DOGE a LINK. Každou půlnoc UTC znovu trénuje na posledních 730 dnech s poloviční vahou po 180 dnech. Ze živého sběru přibývají jen dokončené odrazy, archiv se uřízne před prvním dnem sběru. Živé odhady pokrývají osm párů. U zbývajících pěti zkoušíme přenos na jiné trhy. Spodní tabulka srovnává obě verze jen na odrazech, pro které se včas uložily obě předpovědi.

[Zpětný test odrazů](reports/learning24/contest/rebound_history.html) používá první dva dny k tréninku a dalších 16 k postupnému ověření. Před každým testem se modely učí z dřívějších dnů. Z 481 odrazů známe 415 výsledků. Pět přerušil výpadek a 61 nákupů na LINK simulátor odmítl. Dřívější výsledky mohou posloužit při dalším tréninku, takže 415 ověřovaných příkladů je součástí 487 použitých pro živý start. Dny jsou nesouvislé a odrazy se překrývají.

Z ověřených denních souborů vytvoří `python rebound24.py` přehled a soubor `data/rebound24-v1.json`. Kontrolní součet chrání před záměnou tréninkových dat mezi restarty. Při chybějícím či změněném souboru zůstává původní pozorování funkční. Testy spustí `python -m unittest -q test_contest24 test_rebound24`.

### Historické srovnání

[Přehled podle období](reports/learning24/contest/index.html) vychází z prvních dní lichých měsíců 2025 a všech měsíců 2026 na ADA, LINK a DOGE. Leden 2025 sloužil jen pro trénink. Každý ze 17 dalších dnů začínal s 10 000 USDT. Z 5 131 příležitostí se 4 425 dokončilo, 510 nákupů simulátor odmítl a 196 výsledků přerušila mezera v datech. Všech 510 odmítnutí připadá na LINK. Výběr obchodů na dokončených příležitostech může být tímto omezením zkreslený.

| Metoda | Obchody | Ziskové | Čistě v USDT | Bez nejlepšího dne | Chyba odhadu v p. b. |
|---|---:|---:|---:|---:|---:|
| Pravidla | 39 | 18 | −3,03 | −6,62 | — |
| Lineární regrese | 13 | 5 | −0,01 | −0,68 | 0,6904 |
| Podobné situace | 12 | 3 | −5,57 | −5,74 | 0,6833 |
| Rozhodovací stromy | 0 | 0 | — | — | 0,6747 |
| Vážený průměr z tréninku | — | — | — | — | 0,6693 |

Modely vyžadují odhad čistého výnosu nad 0,10 %. Pravidla používají odraz s převahou kupujících. Přehrání počítá s jedinou současnou pozicí, půlhodinovou přestávkou, nejvýše třemi nákupy denně a omezením rozpočtu na 1,25 % hotovosti. Chyba je odmocnina průměrné čtvercové chyby předpovědi čistého výnosu. Ani na 459 odrazech žádný model nepřekonal přesnost váženého průměru. Opakovaná pozorování se překrývají a izolované dny neprokazují celoroční výsledek.

Příkaz `python contest24_archive.py` vytvoří denní záznamy z místních archivů knihy a objemů. Pro 1. prosinec 2026 používá denní soubor čtvrthodinových svíček a jinak agreguje minuty. Objem je dostupný s minutovou prodlevou. Příkaz `python contest24_review.py` zkontroluje shodu s původními výsledky šesti dní z `paper24_replay.py` a vytvoří přehled, [odhady](reports/learning24/contest/predictions.csv) a [obchody](reports/learning24/contest/trades.csv). Kontroly spustí `python -m unittest -q test_contest24 test_paper24`.

## Historická kontrola

Příkaz `python paper24_replay.py` přehraje dostupné místní archivy hloubky knihy a minutových svíček pro ADA, LINK a DOGE z prvních dní června až listopadu 2026. Každý den má 1 439 minut a začíná s vlastním zůstatkem. Objem uzavřené čtvrthodiny zpřístupňujeme s minutovou prodlevou, protože neznáme skutečné časy příjmu objemů v minulosti. Historické modely ani příklady se do účtu 24 nezapisují.

Z 1 796 příležitostí bylo dokončeno 1 667. Mezery v knize přerušily 129. [Výchozí pravidla](reports/learning24/replay.csv) měla 14 obchodů, z toho 7 ziskových. Součet čistých výsledků činil +0,58 USDT. Bez nejlepšího dne by činil −2,59 USDT.

### Co přineslo učení

V [samostatném porovnání](reports/learning24/forward.csv) sloužil červen pouze k prvnímu tréninku. Pro každý další den model dostal dostupné příklady z předchozích 90 dní. Obě varianty pak vybíraly ze stejných 1 488 dokončených příležitostí v pěti dnech. Každý den se počítá od 10 000 USDT, částky jsou po nákladech.

| Den UTC | Příkladů pro trénink | Obchody pravidel | Výsledek pravidel v USDT | Obchody modelu | Výsledek modelu v USDT |
|---|---:|---:|---:|---:|---:|
| 1. července | 179 | 3 | +3,17 | 0 | 0,00 |
| 1. srpna | 488 | 2 | −0,28 | 1 | +0,46 |
| 1. září | 581 | 3 | −2,37 | 0 | 0,00 |
| 1. října | 577 | 3 | −0,35 | 0 | 0,00 |
| 1. listopadu | 629 | 1 | +0,60 | 0 | 0,00 |
| **Celkem** | | **12** | **+0,78** | **1** | **+0,46** |

Model vynechal nejlepší i nejhorší den a za pravidly zaostal o 0,32 USDT. Jediný obchod je nedostatečný pro hodnocení úspěšnosti. Dny jsou oddělené měsíčními mezerami, neposkytují tak souvislý týden pro rozhodnutí o převzetí účtu. Tři měny navíc nepokrývají všech osm sledovaných párů.
