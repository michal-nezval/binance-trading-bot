# Větší nákup po plošném poklesu

**Větší částka zvýšila zisk při běžném plnění, ale nevyřešila citlivost na zpoždění a dostupný objem.** Předem vybraná varianta s limitem 500 USDC nesplnila podmínky. Účet 105 dál používá limit 125 USDC.

## Na stejných 55 signálech

Historické simulace na USDC od 1. dubna 2024 do 19. prosince 2026, 993 kalendářních dní. Výchozí zůstatek 10 000 USDC. Pravidlo z [pokusu 104](USDC104.md) vybírá při prvním společném propadu nejvíce zasaženou měnu. Všechny výsledky jsou čisté po započtení poplatků a skluzu. Roční ekvivalent je geometrický přepočet výsledku za celé období. Nepředpovídá budoucí výnos.

| Limit nákupu | Využito z plánovaného objemu | Běžný zisk v USDC | Roční ekvivalent | Max. propad účtu | Zisk bez tří nejlepších dní |
|---:|---:|---:|---:|---:|---:|
| 125 | 87,6 % | +77,41 | 0,28 % | 0,14 % | +38,65 |
| 250 | 82,4 % | +130,29 | 0,48 % | 0,28 % | +54,68 |
| 500 | 76,6 % | +242,93 | 0,89 % | 0,54 % | +92,04 |
| 1 000 | 70,4 % | +467,98 | 1,70 % | 1,12 % | +160,68 |
| 2 000 | 57,5 % | +375,33 | 1,36 % | 2,42 % | −101,97 |

U limitu 2 000 USDC ochrana účtu zastavila nákupy 10. října 2025 po 37 vyplněných nákupech. Zbytek období zůstal účet v hotovosti. U ostatních limitů se v běžném scénáři uskutečnilo 54 nákupů. Poměr využitého objemu je součet zaplacených částek dělený součtem rozpočtů skutečně odeslaných do simulace, včetně nevyplněných nákupů.

## Jak se změnil zisk při zhoršení plnění

| Limit v USDC | Zpoždění obou stran na 3 min | Poloviční účast a vyšší skluz | Obojí současně |
|---:|---:|---:|---:|
| 125 | +19,75 | +53,71 | +5,99 |
| 250 | +34,38 | +100,19 | +14,53 |
| 500 | +69,73 | +194,87 | +28,86 |
| 1 000 | +131,82 | +356,16 | −89,26 a zastavení |
| 2 000 | +179,79 a zastavení | +328,97 a zastavení | +69,32 a zastavení |

Při limitu 500 USDC přineslo běžné plnění o 165,53 USDC více než původní částka. Orientační 95% interval rozdílu při párovém převzorkování 28denních bloků vyšel +31,19 až +316,18 USDC. Při samostatném přehrání novějších 539 dní vyšel zisk +99,43 USDC, bez tří nejlepších dní +1,96 USDC a se tříminutovým zpožděním −4,49 USDC. Za celé období po vynechání tří nejlepších dní a při kombinované zátěži vyšla ztráta 63,09 USDC. Historie už posloužila pro vývoj.

Limit 1 000 USDC dosáhl nejvyššího běžného zisku v této tabulce. Ve 24 z 54 obchodů došlo k částečnému nákupu. Po spuštění prodeje v 34 případech trvalo úplné vyplnění alespoň minutu, nejdéle přibližně 22 minut. Při samostatném testu za novějších 539 dní zbylo bez tří nejlepších dní +1,06 USDC. Výběr nejvyššího výsledku až po testu zvyšuje riziko náhodného úspěchu.

## Postup

- Nákup má strop ve výši 1,25 %, 2,5 %, 5 %, 10 % nebo 20 % aktuální hotovosti, nejvýše částku uvedenou v tabulce. Jde o výši pozice. Ochranný prodej reaguje na uzavření minuty 3 % pod vstupem, jinak po 60 minutách. Ztráta může kvůli prodlevě přesáhnout 3 % pozice. Po propadu účtu o 2 % se po dokončení obchodu zastaví další vstupy.
- V běžném scénáři po minutové prodlevě využíváme nejvýše 1 % skutečného objemu na příslušné straně. Na nákup je jedna minuta, na prodej nejvýše zbytek dne. Každá strana má poplatek 0,1 % a skluz 0,05 %. Při nižší likviditě činí účast 0,5 % a skluz 0,15 %. Vliv vlastního pokynu na trh nelze z historických transakcí přímo ověřit.
- Z 16 dostupných snímků knihy objednávek pokrylo pět nejlevnějších prodejních úrovní částku 125 USDC ve všech případech, 500 a 1 000 USDC ve 14 a 2 000 USDC ve 13. Nabídky v okamžiku signálu nejsou příslibem budoucího plnění.
- Použili jsme celé denní záznamy, protože výřezy ze studie 110 byly omezené na malé nákupy. Dva postupy ověřily výpočet 1 712 různých pokynů a kontrola účtů prošla 5 028 plnění napříč opakovanými scénáři. Výsledky limitu 125 USDC souhlasí s původními simulacemi.

[Plán](plan111.json) · [Výsledek](reports/size111/result.json) · [Denní vývoj](reports/size111/days.csv) · [Nákupy a prodeje](reports/size111/trades.csv)
