# Sekundové cenové rozdíly mezi USDC a USDT

**Při pětisekundové prodlevě ztratil účet za 84 dní 13,04 USDC.** Ani při hypotetickém nákupu hned od začátku následující sekundy nevydělal. [Podmínky studie](plan162.json) nesplnil. Běžící účty se nemění.

## Co jsme měřili

Od 27. 9. do 19. 12. 2026 jsme porovnávali osm kryptoměn ve dvou kotacích na Binance Spot. Archiv obsahoval 111 190 980 jednotlivých obchodů USDC a 237 417 512 agregovaných obchodů USDT. Kontrolovali jsme otisky souborů a návaznost identifikátorů obchodů na USDT i přes půlnoc. Vycházíme z [minutového pokusu 61](USDC61.md).

- Od 00.00.10 do 23.40.00 UTC každou sekundu porovnáváme objemově váženou cenu agresivních nákupů na USDC a agresivních prodejů na USDT během právě uzavřené sekundy. Vyžadujeme skutečné obchody v obou směrech na příslušných párech.
- Běžný přepočet USDT na USDC odhadujeme mediánem logaritmů cenových poměrů alespoň tří dalších měn během posledních deseti sekund. Jde o odhad. Při prudkých změnách se mohou i uvnitř jedné sekundy časy a objemy obchodů lišit.
- Relativní zlevnění musí pokrýt poplatek 0,1 % a skluz 0,05 % na každé straně. Při prvním takovém okamžiku dne vybíráme největší rozdíl. USDT slouží pouze ke srovnání. Účet drží jednu nezajištěnou spotovou pozici v páru USDC.
- Z účtu 10 000 USDC smíme nakoupit nejvýše za 500 USDC během pěti sekund po prodlevě. Prodej začíná 15 minut po signálu se stejnou prodlevou a může trvat až do konce dne. Na obou stranách využíváme nejvýše 1 % skutečného objemu ve směru pokynu. Simulace připouští i velmi malé částečné nákupy a neřeší minimální velikost následného prodeje. Současné kotace z knihy ani vlastní pořadí ve frontě zde neznáme.

## Výsledky

Podmínku překročilo 62 ze 4 942 633 použitelných srovnání. Šlo o 54 různých sekund ve 14 dnech. Na 4. prosince připadlo 36 z 62 překročení.

| Prodleva | Nákupy | Plných 500 USDC | Cena ještě pokrývala náklady¹ | Ziskové obchody | Čistý výsledek v USDC |
|---|---:|---:|---:|---:|---:|
| 0 s | 13 | 4 | 3 | 4 | −12,82 |
| 1 s | 13 | 3 | 4 | 4 | −11,35 |
| 5 s | 13 | 3 | 4 | 4 | −13,04 |
| 15 s | 14 | 1 | 8 | 6 | −4,73 |
| 60 s | 13 | 1 | 5 | 6 | −1,30 |

¹ Počet nákupů, které by vydělaly, kdyby se podařilo prodat za odhad referenční ceny v okamžiku signálu. Tato cena nemusí být později dostupná. Například 5. listopadu by nákup ETH při prodlevě pěti sekund vůči původnímu odhadu pokryl náklady. Simulovaný prodej po 15 minutách znamenal ztrátu 8,50 USDC.

Při prodlevě pěti sekund jsme využili 2 398,39 USDC z celkového rozpočtu 7 000 USDC pro 14 příležitostí. Po vynechání tří nejlepších dní by ztráta činila 15,25 USDC. Srovnávací varianta založená na průměrných cenách všech obchodů bez ohledu na směr přinesla za devět dní se signálem ztrátu 12,91 USDC. Pozorovaná četnost ani čistý výsledek další rozvoj tohoto pravidla nepodporují.

## Kontrola

Postupně spustit `discount162.py`, `score162.py` a `audit162.py`. Nezávislý výpočet potvrdil všech 23 prvních signálů obou pravidel ve 14 různých dnech. Zkontrolovali jsme 115 pokusů o provedení včetně variant prodlev. [Výsledky](reports/discount162/result.json) a [ověření](reports/discount162/audit.json).
