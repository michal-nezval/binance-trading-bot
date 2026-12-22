# Rozlišování odrazů podle předchozího vývoje trhu

**Za 993 dní nový filtr snížil počet nákupů z 54 na 36 a zvedl čistý zisk z 326,36 na 328,57 USDC.** Rozdíl z nezaokrouhlených částek je +2,22 USDC. Orientační 95% interval rozdílu od −16,99 do +23,08 zahrnuje zhoršení. Při tříminutovém zpoždění ztratil filtr proti původnímu pravidlu 3,90 USDC. [Podmínky studie](plan157.json) nesplnil. Účty zůstávají beze změny.

## Na čem se model učil

Na spotových minutových datech USDT od 1. 1. 2021 do 30. 3. 2024 jsme vybrali první společný pokles nejméně čtyř z osmi měn o 1, 2 a 3 % za 15 minut. Shodné časy jsme započetli jen jednou. Pro posouzení vývoje před poklesem vyžadujeme celý předchozí týden bez mezer. Po známých výpadcích a po třech [nesrovnalostech](USDC156.md) začínáme historii znovu. Kvůli nedostatečné historii odpadlo 88 příležitostí. Zbývá 1 003 příkladů ze 737 dní. V tréninku má každý den stejnou souhrnnou váhu.

Každý příklad jsme vyhodnotili s minutovou a tříminutovou prodlevou, s běžnými náklady, ochranou po 3% poklesu a pevným prodejem do hodiny od signálu plus prodleva na provedení. Cenu v tréninku zastupuje minutová cena vážená objemem. Při testu na USDC používáme jednotlivé transakce. Modely předpovídají dvě věci.

- Logistická regrese odhaduje pravděpodobnost kladného čistého výnosu, když jsou obě prodlevy stejně pravděpodobné. Pokud vydělala jen jedna varianta, cílová hodnota je 0,5.
- Druhá regrese odhaduje průměr čistého výnosu z vložené částky děleného hloubkou propadu vybrané měny. Pro každou prodlevu omezujeme tréninkovou hodnotu do intervalu −1 až +1. K nákupu musí být odhad kladný. Tato podmínka bere v úvahu i velikost zisků a ztrát.

Jednoduchý model používá pokles vybrané měny a čtvrtý největší pokles. Rozšířený model má celkem 14 vstupů. Přidává velikost propadu vzhledem ke kolísavosti, směr trhu před propadem za hodinu, den a týden, relativní pohyb měny, změnu kolísavosti, vzdálenost od minima, poslední odraz, pohyb za minutu, nákupní tlak a změnu obratu. Vše počítáme z uzavřených minut na spotu USDT. Samotné signály v testu určuje trh USDC. Simulace předpokládá dostupnost obou zdrojů před nákupem.

## Výsledky na USDC

Stejné signály jako ve [studii 135](USDC135.md) od 1. 4. 2024 do 19. 12. 2026. Účet 10 000 USDC, pozice nejvýše za 500 USDC a 5 % hotovosti, naučený prodej každých pět minut, ochrana účtu při 2% propadu. Poplatek 0,1 %, skluz 0,05 % na každé straně, nejvýše 1 % skutečného objemu daného směru. Zátěž kombinuje tříminutovou prodlevu, skluz 0,15 % a podíl 0,5 %.

| Výběr | Nákupy | Ziskové | Součet nákupů | Čistý zisk | Bez tří nejlepších dní | Při zátěži |
|---|---:|---:|---:|---:|---:|---:|
| Všechny signály | 54 | 37 | 21 063,68 | +326,36 | +191,12 | +109,18 |
| Jen hloubka | 24 | 18 | 8 464,99 | +205,63 | +91,49 | +39,50 |
| Vývoj trhu | 36 | 26 | 14 681,58 | +328,57 | +193,33 | +120,14 |

Roční přepočet rozšířené varianty vychází na 1,20 % a největší průběžný propad na 0,16 %. Z 18 vynechaných provedených nákupů vydělalo 11 a sedm prodělalo. V novějších 539 dnech při kombinované zátěži se výsledek zvedl z −9,43 na +1,63 USDC. Po vynechání tří nejlepších dní v tomto období i filtrovaný účet ztratil 25,52 USDC. Při pevném hodinovém prodeji v běžném scénáři za 993 dní zisk klesl z 242,93 na 231,05 USDC.

## Kvalita odhadů

První trénink na 744 příkladech za roky 2021–2022 jsme zkontrolovali na 259 pozdějších příkladech USDT. Brierovo skóre pro obě prodlevy vyšlo 0,2504 proti 0,2470 u hloubky. Nižší hodnota je lepší. Po přetrénování na všech 1 003 příkladech jsme u 53 příležitostí USDC s provedením při obou prodlevách dostali 0,2482 proti 0,2514. Při stejném hodinovém prodeji, který určoval tréninkové výsledky, byl průměrný odhad rozšířeného modelu 52,6 % a skutečný podíl 61,3 %. Procenta zatím nejsou dostatečně ověřená pro samostatné rozhodování. Historii USDC jsme zkoumali opakovaně.

## Dodatečná kontrola náhodným výběrem

Při konstantním stropu 500 USDC jsme 50 000krát náhodně vybrali 22 ze 34 provedených obchodů starší části a 14 z 20 novější části. Průměrný součet byl 216,02 USDC. Modelu se vyrovnalo nebo ho překonalo 11 výběrů. Při dalším rozdělení podle skutečně nakoupené částky (pod 250, od 250 do necelých 500, plných 500) to bylo deset výběrů. V kombinované zátěži jich bylo 2 342, po rozdělení podle částky 741.

Tato kontrola používá již známá plnění. Nezohledňuje časovou závislost obchodů ani počet předchozích pokusů. Nevyjadřuje pravděpodobnost budoucího zisku. Poměr čistého zisku k součtu nákupů byl 1,55 % u všech signálů, 2,43 % u samotné hloubky a 2,24 % u rozšířené varianty. Další srovnání má prověřit, zda se výběr vyplácí při větších nákupech s omezenou likviditou.

## Reprodukce

Spustit v pořadí `regime157.py`, `fit157.py`, `score157.py`, `audit157.py`. Výpočty používají lokální archivy. [Modely](reports/regime157/model.json), [rozhodnutí](reports/regime157/decisions.csv), [výsledky](reports/regime157/result.json) a [kontrola 144 simulací a náhodných výběrů](reports/regime157/audit.json).
