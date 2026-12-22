# Nákup po druhé růstové vlně

**Návrat nad průměrnou cenu váženou objemem nepřinesl stabilní příjem mimo dny plošných výprodejů.** V původním testu na 539 dnech skončil na −8,49 USDC. Po doplnění starší historie vyšlo +29,93 USDC za 993 dní. Bez jediného dne zůstalo −1,53 USDC.

## Kdy by účet nakoupil

Podle [plánu studie](plan138.json) bot každých pět minut od 0.20 do 21.15 UTC hledá první měnu dne, která za patnáct minut posílila alespoň o 3 % a překonala medián osmi měn alespoň o dva procentní body. V daných patnácti minutách musí obrat činit nejméně 50 000 USDC. Oba krajní pětiminutové úseky musejí mít kladný obrat u všech osmi měn. Vybraná měna musí uzavřít nad svou průměrnou cenou váženou objemem. Při souběhu vítězí největší náskok.

Od začátku daného patnáctiminutového pohybu počítáme průběžně průměr jako podíl obratu v USDC a objemu v jednotkách měny. Během další hodiny čekáme na první pětiminutové uzavření na průměru nebo pod ním a potom na první uzavření nad průměrem. Obě kontroly vyžadují kladný obrat. Návrat až k ceně před růstem nebo níž čekání ukončuje.

Účty s okamžitým nákupem, nákupem při prvním poklesu k průměru a nákupem po návratu nad něj běží samostatně. Na společném účtu se vybere první návrh dne ze dvou strategií, při shodě času má přednost plošný propad o 3 % ze [studie 104](USDC104.md). Stejný limit 125 USDC a 1,25 % hotovosti z počátečních 10 000 USDC, hodinový prodej nebo ochranný prodej při poklesu o 3 %. Používáme jednotlivé transakce, standardně minutovou prodlevu, podíl do 1 % skutečného směrového objemu, poplatek 0,1 % a skluz 0,05 % na každé straně.

## Výsledky v USDC po nákladech

V původním období od 29. 6. 2025 do 19. 12. 2026 jsme našli 27 růstových pohybů, 21 návratů k průměru a 17 následných návratů nad něj. Z toho jen 16 návrhů připadalo na dny bez signálu plošného propadu. Plánované minimum bylo 30. Ještě před výpočtem výnosů jsme zaznamenali [rozšíření testu](extension138.json) na 454 dřívějších dní od 1. 4. 2024 bez změny parametrů. Původní test hodnotíme samostatně.

| Varianta | Starších 454 dní | Původních 539 dní | Celých 993 dní | Celých 993 dní bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Ihned po růstu | +40,23 | −16,06 | +24,16 | −42,45 |
| Při návratu k průměru | +41,23 | −3,85 | +37,38 | −29,73 |
| Po návratu nad průměr | +38,42 | −8,49 | +29,93 | −23,33 |
| BTC ve stejném okamžiku | −9,04 | −3,78 | −12,81 | −20,85 |
| Plošný propad o 3 % | +48,47 | +28,93 | +77,41 | +38,65 |
| První z obou signálů | +75,77 | +13,84 | +89,62 | +25,50 |

V novější části byly ziskové čtyři ze 17 obchodů po návratu nad průměr. Hrubá ztráta před náklady byla 3,72 USDC. Při tříminutové prodlevě činila čistá ztráta 8,37 USDC, při nižší likviditě 9,30 USDC a v kombinované zátěži 10,34 USDC. Přidání nové strategie k propadům snížilo běžný výsledek o 15,09 USDC. Orientační 95% interval rozdílu při převzorkování 28denních bloků sahá od −32,44 do −2,41 USDC.

## Závislost na jediném obchodě

V celých 993 dnech nastalo 57 návratů nad průměr, z toho 48 ve dnech bez plošného propadu. Liší se data obchodů, statistickou nezávislost tím nemáme prokázanou. Účet uskutečnil 56 obchodů a 23 bylo ziskových.

Dne 2. 3. 2025 v 15.55 UTC přišel signál na ADA. Při nákupu za 125 USDC byla průměrná hrubá nákupní cena 0,85363 a prodejní 1,07170 USDC za ADA. Tento obchod přinesl 31,46 USDC čistého. Při přehrání bez uvedeného dne skončila nová strategie na −1,53 USDC a společný účet na +58,16 USDC. Samotné plošné propady zůstaly na +77,41 USDC. Novou strategii nepřidáváme.

## Reprodukce

Spustit `wave138.py`, `extended138.py`, `archives138.py`, `tape138.py`, `score138.py`, `audit138.py` a `concentration138.py`. Pro starší období bylo potřeba 149 denních archivů, z toho 63 nových, celkem 34 150 939 ověřených transakcí. Druhý výpočet kontroloval 111 růstových pohybů a 312 simulací účtu. Lokální [výsledky](reports/extended138/result.json), [kontrola](reports/extended138/audit.json) a [vynechání nejlepšího dne](reports/extended138/concentration.json).
