# Přesnější odhad velikosti ztráty při výběru nákupů

**Model odhadl lépe hloubku velké ztráty. Při výběru vlastních nákupů dál výrazně podceňoval, jak často takové ztráty přijdou.** Nová varianta na virtuálním účtu ztratila 26,68 USDC. Na běžících účtech se nic nemění.

## Postup

Navazujeme na [čtyřhodinový test 113](USDC113.md) bez pěti denních ukazatelů BTC. Pro všechny tři čtvrtletní úseky jsme natrénovali zvlášť klasifikátor ztráty alespoň 1,25 USDC při limitu 125 USDC a regresi její velikosti. Druhý model se učil jen na takových ztrátách. Stejně jako u předchůdce následuje po tréninku 60 dní na kalibraci a na obou hranicích jednodenní mezera. Střední výsledky a velké zisky si rozdělí zbývající pravděpodobnost v původním poměru. Jejich průměrné částky zůstanou stejné.

Vývojové hodnocení pokrývá 1. duben až 19. prosinec 2026. Data z těchto dnů již posloužila k předchozím pokusům. Všechny výsledky jsou historické simulace. Intervaly z 5 000 výběrů 28denních bloků nezohledňují předchozí hledání strategií.

## Co se model naučil

| Měřítko průměrné čtvercové chyby | Původní | Nové | 95% interval zlepšení |
|---|---:|---:|---:|
| Pravděpodobnost velké ztráty, 494 440 možností | 0,061031 | 0,061040 | −0,000156 až +0,000147 |
| Velikost ztráty u 36 197 velkých ztrát | 2,208 | 2,017 | +0,088 až +0,298 |
| Příspěvek velkých ztrát přes všechny možnosti | 0,48575 | 0,48356 | −0,00326 až +0,01090 |

Pouze u velikosti ztráty vyšel celý interval kladný. Na původních 60 pokynech s pevným limitem nový model odhadl výsledek −17,03 USDC oproti původním +6,27 USDC. Simulace ukázala −19,54 USDC. Součet ale zakrývá chybu při rozhodování, které obchody vynechat. Nový odhad ponechal jen osm pokynů se ztrátou 7,52 USDC. V 10 000 náhodných výběrech stejného počtu pokynů v každém měsíci vyšla průměrná ztráta 4,48 USDC. Celkem 61,88 % náhodných výběrů dopadlo stejně nebo lépe. Jde o zpětnou kontrolu bez náhrady přeskočených obchodů.

## Vlastní výběr nového modelu

| Výběr ze všech možností | Počet | Očekávané velké ztráty v kusech | Pozorované | Průměrný odhad v USDC | Průměr simulace v USDC |
|---|---:|---:|---:|---:|---:|
| Všechny měny a okamžiky | 494 440 | 38 416 | 36 197 | −0,153 | −0,151 |
| Měna s nejlepším odhadem každých pět minut | 61 805 | 1 487 | 1 474 | −0,088 | −0,080 |
| Nejlepší měna s kladným odhadem | 557 | 93 | 195 | +0,124 | −0,725 |
| Vybrané pokyny při volném účtu | 58 | 8,4 | 18 | +0,052 | −0,460 |

Jde o kontrolu předpovědí s limitem 125 USDC. Řádky se překrývají a nejsou nezávislé. Chyba se projevuje už při omezení výběru na kladné odhady. V 58 zvolených okamžicích vycházel průměr zbývajících sedmi měn na −0,262 USDC za pokyn. Vybraná měna byla lepší než jejich průměr ve 23 případech. Součet rozdílů −11,51 USDC měl interval od −26,33 do +3,39 USDC. Neprokázali jsme výhodu ve výběru měny. Ve stejných okamžicích prodělával v průměru i zbytek trhu.

## Účet s 10 000 USDC

| Plnění | Původní | Nové | Nové bez tří nejlepších dní |
|---|---:|---:|---:|
| Běžné | −19,55 | −26,68 | −36,60 |
| Tříminutové zpoždění | −9,55 | −19,10 | −33,68 |
| Slabší likvidita a vyšší skluz | −31,56 | −31,46 | −38,50 |

V běžném scénáři vydělalo 22 z 58 obchodů za 37 aktivních dní. Hrubá ztráta 8,58 USDC se prohloubila o poplatky 12,07 a skluz 6,03 USDC. Maximální propad účtu byl 0,286 %. Limit nákupu se při poklesu hotovosti snižuje, takže se výsledek mírně odlišuje od měření s pevným limitem. Rozdíl proti původnímu účtu činil −7,13 USDC s intervalem od −39,63 do +28,47 USDC. Výsledky nepodporují nasazení.

Další věc k ověření je, zda se chyba u nejvýše hodnocených nákupů dá poznat už ze starších předpovědí vytvořených bez znalosti budoucnosti. Pro odhad potřebného množství dat je důležitý počet nezávislých obchodních dní. Z 557 kladných návrhů jich máme jen 37.

## Reprodukce

Na místních ověřených datech po studii 113 spustit ve virtuálním prostředí postupně `downside114.py` a `score114.py`. Výpočet kontroluje shodu původního účtu včetně jednotlivých pokynů, znovu oceňuje plnění a ukládá `result.json`, `daily.csv` a `orders.csv` do `reports/downside114`. Plán je v `plan114.json`. Testy spustí `python -m unittest test_downside114`.
