# Může se model poučit z vlastních chybných návrhů?

**Zkušenosti ze starších simulací stačily k odmítnutí všech 58 původních nákupů.** Od dubna do 19. prosince 2026 by účet s korekcí zůstal v hotovosti. Pravidlo zabránilo ztrátě 26,68 USDC v základní simulaci, ale nezískali jsme ziskovou strategii.

## Jak vznikla zpětná vazba

Před dubnovým testem jsme zopakovali postup [modelu 114](USDC114.md) pro období od listopadu 2025 do března 2026. Každý ze dvou dodatečných běhů měl vlastní trénink a kalibraci na starších datech. V hodnoceném období zůstaly původní předpovědi beze změny.

Každých pět minut si model poznamená nejlepší návrh s kladným očekávaným výsledkem. Eviduje ho i v době, kdy už drží jinou pozici nebo kdy upravený odhad obchod zamítl. Po uzavření dne zná čistý výsledek simulace jednotlivých pokynů s limitem 125 USDC. Z rozdílu mezi předpovědí a výsledkem vznikne jedna průměrná chyba za každý den se signálem. Překrývající se pokyny do výnosu účtu nesčítáme.

Na začátku dne je k dispozici historie nejpozději do předevčerejška včetně. Součet denních chyb dělíme počtem aktivních dní zvýšeným o 20, aby krátká historie měla menší vliv. Kladnou část tohoto průměru odečteme od všech odhadů. Model tak upozorní na přílišný optimismus, pořadí měn se zachová. Dodatečná kontrola přepočítala každý den nezávisle podle časových značek.

## Výsledky

- Před dubnem měl model 890 návrhů z 61 dní. Od dubna přibylo 557 návrhů z 37 dní. Obchodní účet bez korekce dokázal provést 58 pokynů.
- První korekce činila 0,550 USDC na pokyn. Během testu ani jednou neklesla pod 0,541 USDC. Nejvyšší původní předpověď byla jen +0,375 USDC.
- Průměrná čtvercová chyba denních odhadů klesla z 2,883 na 2,369 USDC². U součtu zlepšení vyšel 95% interval od −2,24 do +42,57 USDC². Zlepšení je nejisté. Použili jsme 5 000 výběrů 28denních bloků a zachovali i neaktivní dny.
- Výsledek účtu byl 0 USDC při běžném plnění, zpoždění i slabší likviditě. Původní verze dosáhla postupně −26,68, −19,10 a −31,46 USDC. Nulový počet obchodů znemožňuje smysluplné srovnání s náhodným výběrem stejného počtu a nesplňuje minimum 30 aktivních dní. Korekci nenasazujeme.

## Proč vybrané situace prodělávaly

Doplňující rozbor sleduje původní kladné návrhy. U stejné měny ve stejný den je porovnáváme s průměrem všech 235 povolených vstupních časů. Každý aktivní den má stejnou váhu. Jde o zpětnou diagnostiku bez použití při předpovědi. Částky jsou v USDC na hypotetický pokyn.

| Složka výsledku od dubna | Kladný návrh | Průměr všech časů |
|---|---:|---:|
| Celých 125 USDC za objemově vážené ceny vstupní a výstupní minuty | −0,066 | −0,061 |
| Změna po omezení částky podle simulovaného nákupu | −0,281 | +0,113 |
| Rozdíl mezi minutovými cenami a cenami simulovaného plnění | +0,023 | +0,014 |
| Poplatky a skluz bez předčasného výstupu | −0,297 | −0,224 |
| Dopad ochranného výstupu včetně změny nákladů | −0,084 | −0,004 |
| **Výsledek** | **−0,705** | **−0,161** |

První řádek je čistě cenový přepočet. U všech 557 návrhů existovaly obchody v obou krajních minutách. U srovnávacích časů bez obchodů v krajní minutě používáme poslední známou cenu. Všechny scénáře se stejnou měnou a dnem byly znovu oceněny ze záznamů obchodů a porovnány s uloženými výsledky. Průměrná zaplacená částka při signálech byla 99,28 USDC. Rozdíl ve vlivu velikosti pozice mezi sloupci činí −0,394 USDC z celkového rozdílu −0,544 USDC. Částečné nákupy v součtu ubraly více z příznivých pohybů, než kolik ušetřily na nepříznivých.

Od listopadu do března platilo něco jiného. Už plná částka při minutových cenách přinesla u návrhů −0,439 USDC oproti +0,157 USDC v průměru. Vliv omezení částky u návrhů byl jen −0,009 USDC. Za obě období proto nelze označit jedinou příčinu. Model dostupného objemu navíc jen simuluje plnění. Přesná velikost budoucího nákupu není v okamžiku rozhodnutí známá.

Další smysluplný test má oddělit předpověď pohybu ceny od možnosti získat pozici. Případná oprava musí fungovat v obou obdobích a musí vycházet výhradně z údajů známých před nákupem. Obě období již byla použita k vývoji.

## Reprodukce

Na místních datech po studii 114 postupně spustit ve virtuálním prostředí `shadow115.py`, `feedback115.py` a `check115.py`. Předem zvolený postup popisuje `plan115.json`. Výstupy v `reports/shadow115` zahrnují `result.json`, `feedback.csv`, `orders.csv`, `daily.csv`, `audit.json` a `components.csv`. Testy spustí `python -m unittest test_feedback115`.
