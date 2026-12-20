# Stačí současné nákupní signály na cíl 30 % ročně?

20. prosince 2026 · Binance Spot USDC · 1. ledna 2025 až 30. listopadu 2026 · základ 10 000 USDC

**V této historii při stropu 125 USDC na nákup nestačily.** I při znalosti všech budoucích cen by stejných 425 návrhů přímého modelu 81 v nejlepším souvislém roce umožnilo vydělat nejvýše 880,51 USDC bez nákladů. Při započtení nákladů a dostupných objemů vyšla horní mez 744,15 USDC. Výsledkem běžné simulace v jejích nejlepších 365 dnech bylo +67,71 USDC. Všechny částky vztahujeme k původním 10 000, nepřepočítáváme je na složený roční výnos.

Živý [virtuální účet 86](reports/forward86/stav.md) dál dodržuje původní parametry. Následující výpočty slouží pouze k rozhodování o dalším výzkumu. Dokonalá znalost budoucnosti je dostupná jen zpětně. Tyto výsledky se nepoužívají jako vstup modelu.

## 87 · Co dovolují konkrétní návrhy podle jednotlivých transakcí

U každého návrhu zachováváme měnu, čas a běžné zpoždění. Na nákup je jedna minuta. Optimisticky přiřadíme celé částce nejlepší cenu aktivního kupujícího v této minutě. Povolíme prodej od nejčasnější minuty, kdy mohl proběhnout výstup po kontrole rizika. Zpětně vybereme nejvýhodnější ceny prodejů až do půlnoci nebo před další vybraný signál. Povolujeme přeskakovat všechny ztráty i limit propadu. Zároveň je povolena jedna pozice. Nabídky prodeje v minutě dalšího rozhodnutí už nelze pro předchozí obchod využít, pokud má následující nákup proběhnout.

První mez předpokládá neomezené množství za nejlepší existující cenu a nulové náklady. Druhá mez omezuje vstup na 1 % pozorovaného nákupního obratu a prodej na 1 % jednotlivých aktivních prodejů v pořadí podle výhodnosti. Poplatek činí 0,10 % a skluz 0,05 % na každé straně. Při 500 USDC na vstup i tato velmi příznivá druhá mez dosahuje v nejlepším roce jen 2 688,70 USDC.

### Co by udělala změna velikosti při postupném přehrání

Bez změny odhadů modelu trénovaného pro 125 USDC přepočítáme nákupní cenu, objem, stop, výstup i další dostupné vstupy podle skutečného pořadí transakcí. Při poklesu hotovosti pod výchozí stav snížíme limit nákupu ve stejném poměru. Bez páky. Při běžné ochraně se nové vstupy zastaví po obchodu, v němž propad dosáhl 2 %. Všechny zkoušené limity od 1 000 výše tuto ochranu v běžném scénáři aktivovaly nejpozději 3. února 2025.

| Horní limit nákupu | Běžná ochrana, 699 dní | Bez tří nejlepších dní s ochranou | Bez zastavení při 2 % | Propad bez zastavení | Částečné nákupy bez zastavení |
|---|---:|---:|---:|---:|---:|
| 125 | +65,84 | −1,55 | +65,84 | 0,41 % | 10 ze 128 |
| 250 | +125,20 | −11,45 | +125,20 | 0,89 % | 19 ze 129 |
| 500 | +228,27 | −177,65 | +228,27 | 1,61 % | 41 ze 130 |
| 1 000 | −153,37 | −197,81 | +439,54 | 3,31 % | 61 ze 130 |
| 2 500 | +30,90 | −208,24 | +1 056,43 | 7,93 % | 91 ze 130 |
| 5 000 | +121,00 | −141,05 | +1 789,48 | 13,52 % | 109 ze 130 |
| 10 000 | +121,00 | −141,05 | +535,97 | 23,37 % | 119 ze 130 |

Každý účet po vynechání svých tří nejsilnějších dní přehráváme znovu od začátku. Proto může dojít k dřívějšímu zastavení. V běžném scénáři skončily bez těchto dní ve ztrátě i všechny velikosti bez zastavení. U 5 000 při nižší likviditě a vyšším skluzu klesl celkový výsledek bez zastavení na −41,46 USDC. Výsledky při vysokých objemech nezaručují skutečnou dostupnost protistrany ani dopad našeho vlastního nákupu na cenu.

[Plán 87](plan87.json) · [Roční meze](reports/capacity87/rolling.csv) · [42 simulací](reports/capacity87/simulation.csv) · [Ověření 4 121 obchodů ze 72 denních souborů](reports/capacity87/audit.json)

## 88 · Ve kterých dnech chybí příležitosti

Pro porovnání mimo původní signály jsme vytvořili soubor 731 696 příležitostí na USDC od dubna 2024 do listopadu 2026. Každou vyhodnotíme ve dvou částkách a třech scénářích. Hodnotíme stejných 699 dní jako v 87. V celém pokusu 88 používáme minutové průměry, limit objemu a pevná výstupní pravidla 79 včetně minutové kontroly rizika. Předem známe pouze pro účely diagnostiky výsledky a nejlepší kombinaci nepřekrývajících se vstupů. Zpětně volit samotný okamžik prodeje již nelze. Čísla proto nelze zaměňovat s mezemi 87.

| Jak široký výběr jsme zpětně dovolili | Nejlepších 365 dní při 125 USDC | Při 1 000 USDC |
|---|---:|---:|
| Původní návrhy | 231,14 | 1 620,45 |
| Kterákoli měna v původních časech | 344,85 | 2 452,13 |
| Kterákoli měna i čas v původních 39 dnech | 739,93 | 4 816,06 |
| Kterákoli měna a čtvrthodina ve všech dnech | 3 757,58 | 22 167,19 |
| Všechny dny, nejvýše jeden obchod za den | 1 552,84 | 9 984,57 |

Poslední dva řádky vyžadují znalost budoucnosti při výběru nákupů. V běžném scénáři při 125 USDC by z cílových 3 000 bylo třeba získat asi 80 % dokonalého výsledku i v nejlepším roce. Když každému obchodu přiřadíme nejhorší ze tří simulovaných výsledků a čekáme na nejpozdější z jeho výstupů, takto optimalizovaná hodnota činí 2 763,75 USDC. Jde o konzervativní porovnání scénářů. Výsledek neomezuje jiné postupy, jiná období ani jiné výstupy.

**Rozhodnutí pro vývoj.** Současný model má sloužit jako kontrola na nových datech. Nová strategie musí rozpoznávat příležitosti i mimo výjimečné dny, započítat likviditu a hodnotit výnos při zamýšlené částce. Před jakoukoli změnou živého virtuálního účtu vyžadujeme výsledky v dalších obdobích, při horším plnění i po vynechání tří nejlepších dní.

[Plán 88](plan88.json) · [Datová sada](reports/universe88/data.json) · [Časové možnosti](reports/universe88/summary.csv) · [Ověření 18 093 položek ze 184 měsíčních souborů](reports/universe88/audit.json)

### Opakování po dokončení 83

```powershell
python sizing87.py
python audit87.py
python universe88.py
python opportunity88.py
python audit88.py
python -m unittest test_capacity87
```
