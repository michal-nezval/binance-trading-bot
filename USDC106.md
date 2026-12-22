# Naučený filtr pro nákup po prudkém propadu

**Filtr nepřekonal pevné pravidlo.** Z 55 návrhů na nákup vynechal 16. Deset by skončilo ziskem. Filtr ponechal všech pět případů, které vedly k ochrannému prodeji. Účty 86 a 105 běží beze změny.

## Srovnání na USDC

Historická simulace od 1. dubna 2024 do 19. prosince 2026, 993 dní, počáteční stav 10 000 USDC. Stejné podmínky jako [ve studii 104](USDC104.md), maximálně 125 USDC na nákup. Výsledky jsou součty po nákladech za celé období. Jednotlivé řádky se nesčítají.

| Plnění | Pevné pravidlo | Naučený filtr | Rozdíl | Filtr bez 3 nejlepších dní |
|---|---:|---:|---:|---:|
| Běžné | +77,41 | +62,83 | −14,58 | +24,07 |
| Zpoždění 3 min | +19,75 | +18,09 | −1,66 | −5,74 |
| Nižší likvidita a vyšší skluz | +53,71 | +45,77 | −7,94 | +8,78 |

V běžném scénáři měl filtr 27 zisků z 39 obchodů, pevné pravidlo 37 z 54. Maximální propad účtu byl 0,143 % s filtrem a 0,142 % bez něj. Rozdíl proti pevnému pravidlu měl orientační 95% interval od −34,30 do +0,94 USDC při převzorkování 28denních bloků. Výsledek neprokazuje spolehlivou výhodu ani poškození. Historii už jsme při vývoji zkoumali. Druhý výpočet ověřil 1 434 plnění včetně opakovaných simulací na stejných událostech.

## Co se model naučil

Trénink obsahoval 52 dnů před dubnem 2024 na USDT. Výsledek každého nákupu se určil z následného vývoje a dostupného objemu na minutových svíčkách. Model obdržel jen informace dostupné do okamžiku rozhodnutí. Zahrnovaly hloubku a rozsah propadu, změnu tempa poklesu, vzdálenost od minima, podíl aktivních nákupů a změnu obratu. Nepoužili jsme knihu objednávek, která pro toto období chybí.

Pravděpodobnost zisku odhadovala logistická regrese. O nákupu rozhodoval samostatný kladný odhad čistého výsledku z lineární regrese. Obě regrese měly předem danou penalizaci velikosti koeficientů. Po uložení předpovědí jsme provedli simulace na jednotlivých transakcích USDC. Neprovedený nákup je v hodnocení předpovědí nulový výsledek bez výhry.

- Brierovo skóre pravděpodobností 0,2524 bylo horší než 0,2437 při použití stálé tréninkové úspěšnosti 51,9 %. Nižší skóre znamená přesnější odhad.
- Střední čtvercová chyba předpovědi peněžního výsledku klesla z 15,92 na 14,06 USDC². Při dodatečné kontrole bez dvou signálů s odhadem nejméně 75 % vyšlo 12,13 proti 9,67 USDC². Oba tyto signály vyšly, dva příklady jsou pro závěr o spolehlivosti nedostatečné.
- Při postupném vynechání jednoho dne z tréninku se alespoň jednou změnilo rozhodnutí u 11 z 55 signálů. Žádná z těchto verzí nebyla použita pro výběr strategie.

## Vliv zdroje dat

Na USDC se u šesti z 55 návrhů lišilo hodnocení zisku podle minutových průměrů a podle jednotlivých transakcí. Při jednotném rozpočtu 125 USDC činila průměrná absolutní odchylka 0,56 USDC na návrh. Z 35 starších dnů se 34 překrývalo s propadem na USDT, 30 se shodovalo i v měně a čase. Překryv jsme využili jen pro dodatečnou kontrolu.

Na stejné historii USDC jsme nalezli 559 dní s prvním společným poklesem alespoň o 1 %, 144 s poklesem alespoň o 2 % a 55 s poklesem alespoň o 3 %. Jde o překrývající se skupiny. [Pokus 107](plan107.json) zkouší první jednoprocentní propady a trénink na jednotlivých transakcích přímo v USDC.

[Plán](plan106.json) · [Předpovědi](reports/learn106/predictions.csv) · [Výsledky](reports/learn106/result.json) · [Citlivost](reports/learn106/sensitivity.json) · [Počty příležitostí](reports/events107/inventory.json)
