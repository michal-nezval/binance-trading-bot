# USDC · Detailní data a přesnost předpovědí

20. prosince 2026 · Binance Spot · výhradně virtuální obchody

## Archiv 32

**Stahování má přednostně pokrýt USDC.** Plán zahrnuje 540 dní od 28. června 2025 do 19. prosince 2026 včetně. Začínáme 1. listopadem 2026, postupujeme do 19. prosince a poté po týdnech zpět před listopad. Osm párů BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE znamená až 103 680 hodinových souborů knihy. Jde o cíl sběru. [Poskytovatel uvádí výpadky](https://www.cryptohftdata.com/exchanges/binance), například v dubnu a září 2026. Ani kompletní fronta souborů proto nezaručuje souvislou historii.

| Zdroj | Rozsah a kontrola |
|---|---|
| [Binance Spot](https://github.com/binance/binance-public-data#spot) | Denní archivy jednotlivých i agregovaných obchodů. Kontrola SHA-256, návaznosti ID, času na milisekundy, směru, ceny a přesného součtu množství. |
| [CryptoHFTData](https://www.cryptohftdata.com/exchanges/binance) | Počáteční snímky a změny knihy L2 po hodinách. Kontrola páru, časů, čísel aktualizací, platnosti cen a objemů. Navíc porovnání obchodů z první hodiny každého dne s Binance kromě krajních sekund. |

První vzorek z 1. listopadu prošel pro všech osm párů a obě první hodiny. Za 1. až 7. listopad prošlo 56 denních souborů jednotlivých obchodů, celkem 11 468 902 obchodů odpovídajících 8 020 812 agregacím. Knihy se dál doplňují. Úplná data obchodů za den sama o sobě nepotvrzují úplnost knihy.

U každé měny se při mezeře přeruší souvislý úsek. Prvních 15 minut je vyhrazeno pro historii a posledních 65 pro výstup v hodinových pokusech. Pro delší horizonty je třeba znovu ověřit délku pokrytí včetně případného přechodu přes půlnoc. Chybějící údaje o plnění se nesmějí nahradit daty USDT.

### Provoz a místo

- [Místní průběžný stav USDC](reports/learning32/sources/archive.html), [aktuální úseky](reports/learning32/sources/current_segments.csv) a [číselný stav](data/history32/status.json). Dosavadní mobilní přehled čte stav USDT a nadále ukazuje jeho pozastavení.
- Ponecháno 43,15 GB USDT. Po navýšení celkového rozpočtu na 400 GB zbývá na archiv USDC až 306,85 GB. Dalších 50 GB je určeno na ostatní data, přípravu tréninku a režii. Sběr navíc hlídá 40 GB volného místa na disku. Odhad pro všech 540 dní se mění podle skutečných velikostí souborů.
- Jeden společný zámek obou front. Bez klíče, s omezením počtu požadavků a přestávkou při omezení poskytovatelem. Ověřené soubory a samostatný index jsou v `data/history32`. Stávající úloha archivace ve Windows po spuštění bez parametrů volí USDC, pokud existuje `data/history24/pause` a v `data/history24/preferred_quote` je `USDC`. Pro pozastavení i druhé fronty slouží `data/history32/pause`. Žádný nový přístup k účtu ani automatické zadávání pokynů.

## Pokus 31 · Kalibrace účtu 27

[Předem uložená pravidla](plan31.json) · [Měsíční koeficienty](reports/adjust31/slopes.csv) · [Chyby předpovědi](reports/adjust31/errors.csv) · [Všechny scénáře](reports/adjust31/simulation.csv) · [Obchody](reports/adjust31/exits.csv)

Každý měsíc se z předcházejících 365 dnů USDT odhadnou dvě čísla mezi nulou a jedničkou. První upravuje očekávaný výnos celého koše, druhé rozdíl dané měny vůči průměru. Používají se pouze výhledy modelů spočítané mimo jejich trénovací období, u kterých do začátku měsíce uplynulo více než 24 hodin a dvě minuty. Stejná oprava platí pro oba trhy. Pro srovnání jsme reprodukovali původní předpovědi i výsledek účtu 27 za leden 2025 až listopad 2026.

| USDC, počátečních 10 000 | Původní | Po opravě |
|---|---:|---:|
| Uzavřené obchody | 715 | 169 |
| Vstupní dny | 319 | 109 |
| Hrubý výsledek | +10,05 | +45,77 |
| Poplatky a skluz | 244,33 | 61,37 |
| Čistý výsledek | −234,28 | −15,60 |
| Z toho leden až listopad 2026 | −116,98 | +17,38 |
| Maximální propad účtu z čtvrthodinových ocenění | 3,05 % | 1,00 % |

**Pokus neprošel.** Zlepšení o 218,68 USDC tvoří z větší části úspora nákladů. Po vynechání nákupů ve třech nejlepších vstupních dnech a novém přehrání vychází −34,11 USDC. Při prodlevě tři minuty je výsledek −24,95 USDC. Při skluzu 0,15 % na každé straně vychází −0,84 USDC, protože vyšší požadovaný výnos omezil počet nákupů na 89. V běžném scénáři USDT se ztráta zmenšila z 262,09 na 62,19 USDT. Všech šest scénářů skončilo v minusu.

Na USDC se průměr nejsilnějších původních výhledů s pozorovaným výsledkem upravil z +0,789 % na +0,282 % při skutečném průměru +0,105 %. [Kontrola v pokusu 33](USDC35.md) opravila výběr měny při shodě skóre. U 2 060 měřitelných signálů nad hranicí nákladů vychází odhad +0,731 % a pozorovaný průměr +0,504 %. Starší údaj +0,700 % pro 2 059 případů sleduje původně nejlepší měnu i při shodě nových skóre. V tabulce zůstává jako samostatná kontrola `retained_original_asset`. Výhledy se časově překrývají a zahrnují i chvíle, kdy už účet držel pozici. Jde o průměr pohybů za 1, 4, 12 a 24 hodin. Skutečné simulované prodeje mají jiný čas.

Upravená varianta na USDC uzavřela 69 pozic ochranným výstupem se součtem −337,86 USDC. Ostatních 100 výstupů přineslo +322,26 USDC. Tato čísla sama o sobě neukazují, co by se stalo bez ochrany. Při 16 nákupech a 29 prodejích by objem pokynu přesáhl 1 % skutečného objemu minuty. Výpočet používá minutové odhady plnění. Nový archiv L2 do těchto výsledků ještě nevstupuje.

Další kontrola má porovnat výhled a skutečný okamžik prodeje u stejných vstupů a vyčíslit vliv nedostatečného objemu. Žádné automatické změny účtu 27. Současné období zůstává vývojové.

### Reprodukce z kořene projektu

```powershell
.\.venv\Scripts\python.exe adjust31.py
python -m unittest test_adjust31 test_history24 test_history24_pair
```
