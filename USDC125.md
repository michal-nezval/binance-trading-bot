# Má odhad ochranného prodeje před nákupem hodnotu?

**Filtr odmítl 13 ze 14 původních nákupů včetně všech osmi ziskových.** Když se bot mohl po odmítnutí znovu rozhodovat každých pět minut, vydělal za 414 dní 2,33 USDC oproti původním 20,53 USDC. V obou zátěžových simulacích byl filtrovaný účet ztrátový. Filtr nepřidáváme do průběžného sledování.

## Proč jsme zkusili právě tento postup

Ve [studii 124](USDC124.md) šlo odhadnout riziko dalšího poklesu během otevřeného obchodu lépe než z historické četnosti. Tentokrát odhad vzniká již před nákupem. Podle [plánu 125](plan125.json) se pro každou měnu při každé pětiminutové kontrole ptáme, zda by v případě nákupu do čtyř hodin nastal ochranný prodej. Ten spustí minutová zavírací cena alespoň 3 % pod skutečnou hrubou cenou nákupu.

Dva modely se učí na shodných historických případech s alespoň částečným plněním. Jeden dostane 107 tržních ukazatelů včetně knihy objednávek a jednotlivých transakcí. Druhý dostane jen ATR14, ukazatel obvyklého rozpětí cen. Při rozhodování neznají budoucí plnění. Nový filtr vynechá nákup, pokud první model předpoví vyšší riziko než druhý. Samostatná kontrola povolí jen nákupy s ATR14 nejvýše na úrovni mediánu předchozího kalibračního období.

Na pěti navazujících časových úsecích jsme použili postupně rozšiřovaný trénink, 60 dní pro kalibraci a denní odstupy jako v [pokusu 123](USDC123.md). Test od 1. listopadu 2025 do 19. prosince 2026 obsahoval 778 320 hypotetických možností nákupu. Z 735 429 vyplněných by 34 628 skončilo ochranným prodejem, tedy 4,71 %. Jde o časově překrývající se simulace.

| Odhad před nákupem | Průměrná kvadratická chyba pravděpodobnosti |
|---|---:|
| Samotná historická četnost | 0,04526 |
| Jen ATR14 | 0,04307 |
| Všech 107 ukazatelů | 0,04312 |

Menší chyba je lepší. Při stejné váze každého dne se odhad se 107 ukazateli proti samotnému ATR14 zhoršil o 0,000043. Přibližný 95% interval pro zlepšení od −0,000522 do +0,000397 zahrnuje nulu. Přínos nad rámec kolísání ceny se nepotvrdil.

## Samostatné virtuální účty

Přísný nákupní signál vyžaduje současný odhad alespoň 60 % pro překonání nákladů u nejméně čtyř z osmi měn ve všech sedmi kalibracích. Když filtr odmítne vítěze, bot počká na další pětiminutovou kontrolu. Zachovali jsme jedinou pozici, původní čtyřhodinový výstup s ochranou, kapitál 10 000 USDC a nejvýše 125 USDC na nákup. Výsledky zahrnují poplatek a skluz.

| Plnění | Původní účet | Nový filtr | Obchody s filtrem | Filtr po vynechání jeho 3 nejlepších dní |
|---|---:|---:|---:|---:|
| Běžné | +20,53 | +2,33 | 6 | 0,00 |
| Prodleva 3 minuty | +14,87 | −2,52 | 7 | −5,38 |
| Menší likvidita a vyšší skluz | +15,95 | −0,81 | 6 | −1,76 |

V běžném scénáři se počet ochranných prodejů snížil ze čtyř na jeden. Aktivní byly jen tři dny proti šesti původním. Kontrola s limitem na mediánu ATR14 neotevřela žádnou pozici. Samotné snížení počtu ochranných prodejů proto nevypovídá o zlepšení výběru.

## Stejné příležitosti bez náhradních vstupů

Pro oddělení kvality filtru od dalších příležitostí jsme na původních vstupech dovolili jen ponechat stejný nákup, nebo ho vynechat. V hlavním testu zbyl jediný nákup BTC 5. prosince 2026 a jeho výsledek byl −0,25 USDC. Odmítnutím ostatních obchodů se ušetřilo 14,28 USDC na ztrátách a ušlo 35,06 USDC na ziscích.

V kontrolním výběru jsme 10 000krát náhodně ponechali v každém měsíci stejný počet pokusů jako nový filtr. Tabulka uvádí čisté výsledky v USDC při běžném plnění. Počty zahrnují i případné nevyplněné pokusy s nulovým výsledkem. Sady se překrývají.

| Původní výběr | Ponecháno | Původní výsledek | S filtrem | Průměr náhodného výběru |
|---|---:|---:|---:|---:|
| 107 ukazatelů, přísný | 1 ze 14 | +20,53 | −0,25 | +1,11 |
| 107 ukazatelů, běžný | 2 ze 16 | +17,67 | −0,33 | +1,56 |
| 62 ukazatelů, přísný | 8 z 20 | +2,76 | −7,58 | +0,81 |
| 62 ukazatelů, běžný | 11 z 26 | +3,20 | −4,47 | +2,55 |
| Nejslabší měna poslední hodiny v poledne UTC | 201 ze 414 | −41,94 | −7,11 | −18,15 |
| Nejvýše hodnocená měna čtyřikrát denně | 962 z 1 656 | −275,16 | −170,81 | −152,93 |

Poslední řádek používá nezávislé pokusy za 125 USDC v 0, 5, 10 a 15 hodin UTC bez minimálního nákupního skóre. V polední kontrole dosáhl náhodný výběr alespoň výsledku filtru přibližně ve 22 % pokusů. U hlavního přísného výběru to bylo 56 %. Na těchto opakovaně používaných dnech nemáme přesvědčivý důkaz o přínosu filtru.

## Ověření

V prostředí projektu postupně spustit `labels125.py`, `entry125.py`, `score125.py` a `audit125.py`. Nezávisle jsme z minutových minim zavíracích cen v odpovídajících časových oknech ověřili všech 1 013 320 tréninkových i testovacích záznamů včetně nevyplněných pokusů. Zopakovali jsme 1 556 640 předpovědí a zkontrolovali 95 pokynů v 18 simulacích včetně zátěžových scénářů a opakovaných běhů. V průběhu přehrávání jsme každé plnění porovnali i s druhým postupem nad jednotlivými transakcemi.

[Modely](reports/entry125/fit.json) · [Výsledky](reports/entry125/result.json) · [Pokyny](reports/entry125/orders.csv) · [Kontroly](reports/entry125/audit.json)
