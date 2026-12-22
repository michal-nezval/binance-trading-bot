# Pomůže po výprodeji odmítnout dražší nákup?

**Cenový limit snížil čistý výsledek z 326,36 na 181,63 USDC za 993 dní.** Při kombinaci tříminutové prodlevy a horší likvidity skončil v novější části historie na −12,42 USDC. Plošné omezení nákupní ceny proto nezavádíme.

## Co se změnilo

Podle [plánu 136](plan136.json) používáme 55 prvních plošných 3% propadů a naučený prodej ze [studie 135](USDC135.md). Každý účet začíná s 10 000 USDC. Na jeden obchod připadá nejvýše 500 USDC a 5 % hotovosti. Nákup probíhá po prodlevě během jedné minuty. Neměníme ochranný prodej, pravidla objemu, poplatky ani skluz.

- Původní postup využije až 1 % skutečného objemu obchodů iniciovaných kupujícími.
- Cenový limit připustí jen jednotlivé transakce, jejichž cena včetně skluzu nepřekročí poslední uzavřenou cenu při signálu. Poplatek se připočítá samostatně.
- Kontrola před nákupem porovná poslední uzavřenou minutovou cenu po prodlevě s cenou při signálu. Při růstu vynechá nákup, jinak použije celou minutu bez omezení ceny.
- Přísný přepočet použije stejné přípustné transakce jako cenový limit, ale za každou jednotku včetně skluzu počítá celou limitní cenu. Dodrží i rozpočet a podíl na objemu.

Jde o simulaci podle jednotlivých transakcí. Skutečné nabídky, pořadí ve frontě a dopad vlastního pokynu z těchto dat nelze jednoznačně určit.

## Čistý výsledek v USDC od 1. 4. 2024 do 19. 12. 2026

| Varianta | Běžně | Prodleva 3 min | Nižší likvidita | Obojí |
|---|---:|---:|---:|---:|
| Původní postup | +326,36 | +150,51 | +271,76 | +109,18 |
| Cenový limit | +181,63 | +23,88 | +147,36 | +7,55 |
| Kontrola před nákupem | +166,13 | +26,50 | +139,84 | +15,49 |
| Přísný přepočet | +42,87 | −35,66 | +16,23 | −36,53 |

Cenový limit za běžných podmínek dovolil 24 nákupů, z toho 10 částečných a 17 ziskových. Bez tří nejlepších dní zbylo +56,91 USDC. Při tříminutovém zpoždění bez tří nejlepších dní činil výsledek −4,59 USDC. Při převzorkování celých dní v 28denních blocích vyšel orientační 95% interval rozdílu proti původnímu postupu od −275,92 do −42,42 USDC.

## Kde se ztratil zisk

U stejných návrhů s pevným limitem 500 USDC zabránila cenová podmínka 30 z 54 původně provedených nákupů. Z nich 21 bylo ziskových. Vynechané obchody by dohromady vydělaly 133,87 USDC. Dvanáct dalších se změnilo v neprospěch výsledku celkem o 10,85 USDC a dvanáct zůstalo beze změny.

Celkový objem nákupů včetně nákladů klesl z 21 063,68 na 8 490,54 USDC. Dodatečně jsme proto přepočítali původní pravidlo s takovým jednotným rozpočtem, aby za celé období využilo stejný součet. Částka 182,44 USDC na návrh je známá až zpětně a neslouží k řízení účtu.

- Při stejném součtu nákupů dosáhl původní postup +126,51 USDC a cenový limit +181,63 USDC. Z rozdílu +55,12 USDC nelze izolovat samotný vliv ceny, mění se i rozložení kapitálu, výběr obchodů a okamžik prodeje.
- V novějších 539 dnech byl rozdíl při samostatném vyrovnání objemu pouze +8,03 USDC. Při tříminutovém zpoždění klesl na −10,05 USDC a v kombinované zátěži na −11,92 USDC.
- Má smysl odděleně prověřit, zda zachovat základní nákup a cenou řídit pouze část rozpočtu. Každý takový test musí porovnat i stejný maximální rozpočet bez podmínky.

## Kontrola

Z původních archivů jsme ověřili všech 142 922 transakcí ve 110 příslušných minutách, z nich 75 650 iniciovaných kupujícími. Kontrola zahrnovala čas, množství, protihodnotu, respektování limitu a výpočty účtů. Pro reprodukci spustit postupně `prices136.py`, `score136.py` a `volume136.py`. Lokální [simulace](reports/ceiling136/result.json) a [porovnání objemu](reports/ceiling136/volume.json).
