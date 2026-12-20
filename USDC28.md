# Co ukázal archiv USDC

20. prosince 2026 · Binance Spot · pouze virtuální obchody

**Žádný z pokusů neodůvodňuje spuštění dalšího účtu.** Účet 11 vydělal především ve třech dnech, pokus 29 našel málo příležitostí a účet 27 výrazně nadhodnocoval budoucí růst. Původní účty zůstávají beze změn.

## Data a omezení

Samostatný [archiv USDC](data/usdc28/manifest.json) obsahuje osm měn BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE za 32 měsíců od dubna 2024 do listopadu 2026. Všech 256 souborů z [Binance Public Data](https://github.com/binance/binance-public-data#spot) prošlo kontrolou SHA-256, časů a návaznosti. Komprimované soubory mají 407 805 159 bajtů. Z 11 220 480 řádků vykazuje 648 519 nulový obrat. U BTC je takových minut 113, u LINK 253 068. V prázdné minutě se nákup ani prodej neprovede.

USDT dál slouží jako delší historie a kontrola výpočtů. USDC má vlastní ceny, objemy a plnění. Výsledky jsou v měně příslušného účtu bez převodu mezi měnami. Oba trhy sdílejí pohyby kryptoměn ve stejných dnech, takže druhý trh neposkytuje nezávislé časové ověření. Minutové ani sekundové svíčky neukazují, kolik by bylo možné koupit a prodat za konkrétní cenu v knize objednávek.

## Pokus 28 · Přenos účtu 11

Test pokrývá 1. ledna 2025 až 30. listopadu 2026 UTC. Starší data slouží pro indikátory. Při kontrole na USDT se znovu vytvořilo všech 84 původních signálů a 98 signálů kontrolního pravidla. Pravidlo `main/both` má 10 000 jednotek na začátku a nejvýše 1,25 % dohromady na jednu dávku. Hotovost nenese úroky. Na každé straně počítáme poplatek 0,10 % a skluz 0,05 %. Limit je 2 % objemu, při horším plnění 0,5 % se skluzem 0,20 %. Minutový vstup čeká standardně minutu. U sekundových vstupů počítáme od 10. sekundy po dobu 60 sekund jen s dostupným objemem v daném směru. Pro všechny signály sedí první tři minuty sekundových dat s minutovými svíčkami. Běžné výstupy se simulují po minutách.

| Simulace USDC | Obchody | Vstupní dny | Čistý výsledek | Bez tří nejlepších dnů | Výnos leden až listopad 2026 |
|---|---:|---:|---:|---:|---:|
| Minutová | 81 | 43 | +38,92 | −0,81 | +0,031 % |
| Zpoždění 3 minuty | 82 | 43 | +36,99 | −2,34 | +0,053 % |
| Horší plnění po minutách | 79 | 42 | +16,05 | −20,02 | −0,078 % |
| Sekundový vstup | 79 | 43 | +29,52 | −7,16 | −0,017 % |
| Horší plnění se sekundovým vstupem | 67 | 39 | +7,71 | −23,51 | −0,076 % |

Ve všech pěti scénářích vynecháním 7. dubna, 17. července a 10. října 2025 a úplným přepočtem včetně velikostí pozic zmizí zisk. Dne 6. května 2026 zůstalo v horší minutové simulaci neprodaných 19,29 DOGE se závěrečnou hodnotou nula. Při běžném sekundovém vstupu činí maximální simulovaný propad účtu 0,276 %. Bez zmenšení pozic by běžná minutová simulace vykázala +1 107,72 USDC při propadu 4,53 %, ale po vynechání tří nejlepších dnů −91,54 USDC. Větší pozice problém nevyřešily.

**Srovnání.** Při nákupu BTC za 125 USDC na začátku druhé minuty období a prodeji na konci poslední minuty se stejnými náklady a zbytkem v hotovosti by účet ztratil 45,56 USDC. Je to srovnání při stejném počátečním limitu, doba vystavení riziku se liší. Samotná hotovost má výsledek nula. Kontrolní pravidlo `fixed` vydělalo v minutové simulaci 36,02 USDC, bez svých tří nejlepších dní ztratilo 3,70 USDC.

**Párování signálů.** Běžný sekundový vstup na USDT vydělal 60,56 USDT. V horším scénáři bez tří nejlepších dnů skončil na −5,30 USDT. U 77 signálů se shodují měna a čas. Celkem 73 se vyplnilo na obou trzích s výsledkem +60,86 USDT a +44,30 USDC. Čtyři se vyplnily jen na USDT s výsledkem −0,59 USDT. Sedm signálů vzniklo pouze na USDT s výsledkem +0,29 USDT a šest pouze na USDC s výsledkem −14,78 USDC. Rozdíl u shodných signálů zahrnuje i různé velikosti pozic a průběh cen. Nelze jej celý připsat skluzu.

[Plán](plan28.json) · [Kontrola](reports/transfer28/audit.json) · [Minuty](reports/transfer28/USDC-minute.csv) · [Sekundy](reports/transfer28/USDC-second.csv) · [Párování](reports/transfer28/paired.csv)

## Pokus 29 · Návrat po hodinovém poklesu

Model rozlišuje výnos trhu a odchylku jednotlivé měny za poslední hodinu. Odhaduje pohyb během příštích čtyř hodin. Pro každý rok se učí na předchozích dvou letech USDT bez výsledků přesahujících hranici roku. Každých 15 minut může prodat, držet, koupit nebo zůstat v hotovosti. Čas prodeje není předepsaný.

Od začátku roku 2024 do 19. prosince 2026 proběhlo 104 064 kontrol USDT. Z 12 obchodů bylo 7 ziskových. Celkem −2,33 USDT, bez nejlepšího dne −7,92 USDT. Zpoždění tři minuty vyšlo na +1,13 USDT a zvýšený skluz na +0,78 USDT při pouhých dvou obchodech. V roce 2026 model neotevřel pozici na USDT ani při přenosu stejných koeficientů na USDC do konce listopadu. Pro vyhodnocení požadujeme alespoň 30 vstupních dní. Výsledek je neprůkazný.

[Výsledky](reports/hour29/summary.csv) · [Po letech](reports/hour29/annual.csv) · [Koeficienty](reports/hour29/coefficients.json)

## Pokus 30 · Jak přesné jsou předpovědi účtu 27

Použili jsme uložené modely pro roky 2025 a 2026 bez přeučení. Na USDT jejich předpovědi souhlasí s původním výpočtem. Na obou trzích je stejných 67 104 časových bodů od ledna 2025 do konce listopadu 2026 a shodný počáteční stav bez pozic.

Pro každou čtvrthodinu jsme vybrali nejlepší skóre nad hranicí nákladů 0,30045 %. Průměr budoucích hrubých výnosů za 1, 4, 12 a 24 hodin lze vyhodnotit u 8 876 z 8 977 signálů USDC. Ostatním chybí obchod v některé z potřebných minut nebo leží příliš blízko konci období. Simulace obchodů používá všechny časy bez výběru podle dostupnosti budoucích výsledků. Sousední předpovědi se překrývají.

| Trh | Předpověď | Skutečný hrubý pohyb | Nákupy | Výsledek simulace po nákladech |
|---|---:|---:|---:|---:|
| USDC | +0,789 % | +0,105 % | 715 | −234,28 USDC |
| USDT | +0,781 % | +0,098 % | 705 | −262,09 USDT |

Na USDC byl průměrný pohyb v roce 2025 +0,169 % a v roce 2026 −0,083 %. Na 8 210 úplných srovnáních vybraná měna překonala průměr osmi měn o 0,051 procentního bodu. O něco lepší výběr měny nestačí, pokud klesá celý trh. Jde o předpovědi, výsledky prodejů se řídí samostatnou logikou. Historické plnění je orientační. U 102 nákupů a 171 prodejů na USDC by obchod přesáhl 1 % skutečného objemu dané minuty.

[Rozpad podle roku, volatility a obratu](reports/calibration30/forecast.csv) · [Simulace](reports/calibration30/simulation.csv)

## Další postup

Ukládat skutečné rozpětí a hloubku USDC pro kontrolu plnění. Při vývoji oddělit pravděpodobnost růstu celého trhu od relativní síly jednotlivých měn. Ověřit, jestli lepší odhad výnosu po nákladech omezí ztrátové nákupy. Učení a kalibraci ukončit vždy před vyhodnocovaným obdobím. Zjištění z těchto 23 měsíců použít jako vývojové podklady. Pro potvrzení ponechat nové dny.

### Opakování výpočtů z kořene projektu

Příkazy předpokládají původní lokální data a modely. Při chybějícím sekundovém archivu USDC přidej k příslušnému příkazu přepínač `--download`.

```powershell
python usdc28.py
python transfer28.py
python transfer28_seconds.py USDT
python transfer28_seconds.py USDC
python review28.py
python hour29.py
.\.venv\Scripts\python.exe calibration30.py
python -m unittest test_transfer28 test_periodic27
```
