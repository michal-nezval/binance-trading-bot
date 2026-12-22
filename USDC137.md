# Rozdělení nákupu po plošném výprodeji

**Při běžném plnění vydělalo rozdělení nákupu 482,80 USDC za 993 dní.** Pevný limit 500 USDC vydělal 326,36 USDC a pevný limit 1 000 USDC vydělal 622,07 USDC. V novější části při společné zátěži rozdělená varianta ztratila 17,77 USDC. [Podmínky studie](plan137.json) nesplnila. Účty 86 a 105 zůstávají beze změny.

## Postup

Použili jsme stejné první plošné 3% propady a naučený prodej jako ve [studii 135](USDC135.md). Simulace od 1. 4. 2024 do 19. 12. 2026 pracuje s 10 000 USDC na každém účtu. Při poklesu hotovosti pod počáteční stav se rozpočet úměrně sníží.

Prvních 500 USDC nakupujeme obvyklým způsobem. Po vyčerpání této částky lze přikoupit za dalších až 500 USDC, pouze pokud cena včetně skluzu nepřekračuje cenu při signálu. Poplatek se připočítává zvlášť. Opačná varianta přikupuje pouze nad touto hranicí. Obě části sdílejí tutéž nákupní minutu a omezení účasti na objemu. U transakce, která vyčerpá základní částku, lze na přikoupení využít jen zbývající povolenou část objemu. První nákupy nelze zpětně přesunout do druhé části. Při prodeji model spravuje jedinou pozici podle její skutečné průměrné nákupní ceny.

## Výsledky po nákladech

| Rozpočet | Běžně | Roční přepočet | Největší propad | Prodleva 3 min | Nižší likvidita | Obojí |
|---|---:|---:|---:|---:|---:|---:|
| Pevných 500 | +326,36 | 1,19 % | 0,160 % | +150,51 | +271,76 | +109,18 |
| 500 a přikoupení do cenové hranice | +482,80 | 1,75 % | 0,274 % | +171,51 | +396,23 | +122,39 |
| 500 a přikoupení nad hranicí | +524,76 | 1,90 % | 0,260 % | +275,43 | +426,85 | +196,77 |
| Pevných 1 000 | +622,07 | 2,24 % | 0,259 % | +292,70 | +510,35 | +209,91 |

Částky jsou v USDC za celé období. Roční přepočet a největší propad jsou pro běžné provedení. Obvyklá prodleva jedna minuta, poplatek 0,1 %, skluz 0,05 % na každé straně a podíl na skutečném objemu do 1 % ve směru objednávky. Při nižší likviditě činí podíl 0,5 % a skluz 0,15 %. Výpočty využívají simulaci podle jednotlivých transakcí ze [studie 136](USDC136.md).

Rozdělený nákup do cenové hranice provedl 54 obchodů, 37 z nich se ziskem. Bez tří nejlepších dní vydělal 242,51 USDC. Proti původním 500 USDC zvýšil výsledek o 156,45 USDC s orientačním 95% intervalem od +35,54 do +315,64 při převzorkování 28denních bloků. Proti plnému limitu 1 000 USDC je rozdíl −139,27 USDC s intervalem od −272,77 do −35,03. Historii jsme už používali při vývoji.

## Jak často se dalo přikoupit

Ve srovnání při stejných pevných rozpočtech bez snížení po ztrátě jsme přikoupili při příznivé ceně v 18 případech. Čtrnáctkrát byl výsledek lepší, čtyřikrát horší. Celkový objem nákupů včetně nákladů vzrostl o 7 153,52 USDC na 28 217,19 USDC. Při běžném plnění se okamžik prodeje vůči základnímu účtu nezměnil. Po odstranění tří dní s největším přínosem přikoupení zůstalo z rozdílu +39,48 USDC. Při tříminutové prodlevě vyšel po téže kontrole rozdíl −15,19 USDC.

## Porovnání při stejném celkovém objemu nákupů

Zpětně jsme určili jednotný limit, při kterém by součet nákupů bez podmínky dosáhl stejné hodnoty jako u rozdělených nákupů. Tento limit není v době rozhodování známý. V běžném scénáři vyšel na 689,46 USDC a přinesl 441,17 USDC. Výhoda rozdělení činila 41,64 USDC. Při samostatném vyrovnání objemu v každé části byla výhoda ve starších 454 dnech 44,20 USDC a v novějších 539 dnech jen 3,17 USDC. Za celých 993 dní s tříminutovou prodlevou byla rozdělená varianta o 19,72 USDC horší.

Pevný limit 1 000 USDC měl při běžném plnění vyšší zisk i menší maximální propad než rozdělení do cenové hranice. Žádná ze čtyř variant v novější části historie při kombinované zátěži nezůstala v zisku.

## Reprodukce

Spustit `score137.py` a `audit137.py`. Druhý výpočet kontroloval po jednotlivých transakcích čerpání obou rozpočtů, tržní objem, rozhodnutí o výstupu, ocenění a zůstatky. Ověřeno 128 simulací účtu a 4 464 provedených obchodů včetně opakování. Pevné varianty reprodukují studii 135. Lokální [výsledky](reports/split137/result.json) a [kontrola účtů](reports/split137/audit.json).
