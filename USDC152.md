# Jak odmítat nadhodnocené nákupy

**Po opravě příliš optimistických odhadů se čistý výsledek změnil z −191,76 na +39,57 USDC.** Za 414 dní se obchodovalo jen v 18 dnech. Po vyřazení tří nejlepších dní by účet skončil na −66,58 USDC. Výsledek neprošel [podmínkami studie](plan152.json). Žádný účet v průběžném virtuálním provozu jsme nezměnili.

## Jak se bot poučil před každou etapou

Zachovali jsme uložené modely ze [studie 151](USDC151.md). V každé z pěti etap jsme jim předložili 45 dní následujících po tréninku a předcházejících testu. Na obou hranicích jsme vynechali celý den. Každých pět minut jsme vybrali nejlepší návrh z osmi párů USDC, pokud měl kladný odhad. Spočítali jsme rozdíl mezi odhadem a výsledkem simulace s pevným limitem 500 USDC po nákladech. Každý den s návrhy dostává stejnou váhu.

Od odhadu budoucího zisku odečteme průměrnou chybu po vyřazení dne s nejmenším nadhodnocením. Odhady nikdy nezvyšujeme. Pokud máme méně než tři dny s návrhy, bot celou následující etapu vynechá. Jinak nakoupí jen při kladném opraveném odhadu. Oprava nemění pořadí měn.

| Začátek testu | Dní s návrhy v kalibraci | Snížení odhadu v USDC | Výsledek etapy v USDC |
|---|---:|---:|---:|
| 1. 11. 2025 | 25 | 1,17 | +14,01 |
| 1. 1. 2026 | 16 | 2,81 | +15,19 |
| 1. 4. 2026 | 6 | 3,66 | 0,00 |
| 1. 7. 2026 | 2 | Vynechána | 0,00 |
| 1. 10. 2026 | 9 | 0,38 | +10,37 |

## Výsledky virtuálního účtu

Od 1. 11. 2025 do 19. 12. 2026. Počáteční vklad 10 000 USDC. Nákup nejvýše za 500 USDC a 5 % hotovosti. Nejvýše jedna otevřená pozice. Ochranný prodej při poklesu pozice o 3 %, jinak prodej hodinu od signálu. Prodleva na každé straně minuta, poplatek 0,1 %, skluz 0,05 % a využití do 1 % skutečného objemu v daném směru.

| Varianta | Obchody | Čistý výsledek | Bez tří nejlepších dní |
|---|---:|---:|---:|
| Hlavní model bez opravy | 166 | −191,76 | −207,07 |
| Hlavní model po opravě | 62 | +39,57 | −66,58 |
| Po opravě při prodlevě 3 minuty | 61 | −11,68 | −89,49 |
| Po opravě při polovičním objemu a trojnásobném skluzu | 62 | −0,03 | −97,82 |
| Přímý odhad zisku po opravě | 155 | −155,61 | −162,90 |

Částky jsou v USDC. V hlavním běhu vydělalo 27 obchodů z 62. Hrubý zisk 128,49 USDC snížily poplatky 59,28 a skluz 29,64 USDC. Největší propad hodnoty účtu dosáhl 1,39 %. Při převzorkování 28denních bloků vyšel 95% interval rozdílu proti původnímu účtu od +19,00 do +519,93 USDC. Proti držení hotovosti je interval od −93,10 do +193,81 USDC. Zlepšení vůči ztrátovému účtu samo o sobě nestačí k prokázání ziskovosti. Historie byla opakovaně použita při vývoji.

## Které příležitosti jsme ztratili

Z původních 166 pokynů oprava přímo odmítla 149. Vyhnula se 80 ztrátám za 425,80 USDC a minula 69 zisků za 185,76 USDC. Dalších 12 starých obchodů s výsledkem +57,37 USDC se po změně obsazení účtu neuskutečnilo. Nově vzniklo 57 obchodů za +48,78 USDC. Na pěti společných obchodech změnila velikost nákupu výsledek o −0,11 USDC. Původní účet se navíc v prosinci 2025 zastavil při dosažení ochranného limitu.

Při posouzení všech pětiminutových okamžiků bez omezení obsazením účtu zůstalo z 1 929 kladných maxim 380. Ve stejných okamžicích vyšla vybraná měna v průměru na −0,04 USDC a průměr zbývajících sedmi měn na −0,16 USDC při pevném limitu. Po převážení na společně dostupný objem vychází výnos vybrané měny +0,032 % a ostatních −0,025 %. Tyto pokusy se překrývají, proto se nesčítají do výsledku účtu.

## Dodatečné pozorování o průběhu trhu

Ve 44 případech už v okamžiku nákupu v daném dni UTC nastal pokles alespoň čtyř z osmi měn o 2 % za 15 minut. Tyto obchody přinesly +114,79 USDC. Ostatních 18 skončilo na −75,22 USDC. U hranice 3 % připadá na 19 nákupů po signálu +64,89 USDC a na zbývajících 43 nákupů −25,32 USDC. Jde o rozklad již provedených simulací, který vznikl až po zhlédnutí výsledků. Samostatná strategie by měla jiné dostupné prostředky a jiné časy dalších nákupů.

## Kontrola

Postupně spustit `guard152.py`, `score152.py`, `audit152.py` a pro dodatečný rozklad `context152.py`. Kontrola ověřila 3 490 kalibračních maxim a 1 150 pokynů včetně všech opakování a zátěžových variant.

[Opravy pro jednotlivé etapy](reports/guard152/guard.json) · [Výsledky](reports/guard152/result.json) · [Pokyny](reports/guard152/orders.csv) · [Denní výsledky](reports/guard152/daily.csv) · [Kontrola](reports/guard152/audit.json) · [Stav trhu při vstupu](reports/guard152/context.json)
