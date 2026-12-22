# Pokusy 99 až 101 · Samostatné zdroje zisku vedle verze 94

22. prosince 2026 · plány [98](PLAN98.md), [99](PLAN99.md), [100](PLAN100.md), [101](PLAN101.md) · všechny varianty v [registr95.csv](registr95.csv)

**Nejlepší verze zůstává 94.** Z devíti nezávislých zdrojů obstál podle předem daných pravidel jediný, krátké pozice v nových kontraktech (verze 99). V letech 2025 a 2026 zvedl výnos z 15,6 na 21,7 % ročně. Od září 2026 ale nepřibyl jediný vhodný kontrakt, a verze 99 se proto teď chová stejně jako 94.

## Verze 99: nové kontrakty

Bot shortuje nový perpetual od 3. do 45. dne po uvedení a proti němu drží dlouhou pozici v koši 60 měn. Pravidla se zmrazila dřív, než kdo viděl výsledky z let 2025 a 2026. Čísla níže jsou z účtu, který oponent napsal od nuly.

| 2025 a 2026 po nákladech | 94 | 99 |
|---|---:|---:|
| Ročně | +15,6 % | +21,7 % |
| Největší propad | 5,7 % | 5,6 % |
| Rozdíl při stejném kolísání | | +1,9 % ročně, náhoda 25 % |

Samotná složka vydělala 8,1 % ročně v letech 2021 až 2024 i v letech 2025 a 2026, tedy na datech, která při návrhu nikdo neviděl.

### Proč to není nová nejlepší verze

- **Dochází obchody.** Vstupů bylo po čtvrtletích od začátku roku 2025: 31, 30, 21, 16, 10, 5, 3, 0. Nové kontrakty dnes většinou nemají spotový pár a řada z nich jsou akcie. Poslední vstup proběhl 10. září 2026.
- **Rok 2026 nepřidal nic.** Složka v něm vydělala 0,9 %, bez pěti nejlepších obchodů prodělala 1,5 %.
- **Obecná myšlenka neplatí.** Kdyby bot shortoval všechny nové kryptoměny bez podmínky spotového páru, ztrácel by v letech 2025 a 2026 asi 6 % ročně. Výsledek stojí na spotovém pravidle a toto pravidlo vzniklo až po otevření těchto let u verze 93.
- **Zisk pochází z jiných obchodů než při vývoji.** Tehdy vydělávaly hlavně starší mince s novým perpetualem, v letech 2025 a 2026 nové tokeny a mince, které spotový pár dostaly později.
- **Shortování zdražuje.** Financování stálo v roce 2024 průměrně nic, v roce 2025 4 % a v roce 2026 12 % pozice na obchod.
- Část vyššího výnosu je jen vyšší riziko. Při stejném kolísání zbývají necelá dvě procenta ročně.

Při nynějším tempu nových kontraktů lze čekat přínos kolem nuly až jednoho procenta ročně. Účet se proto má posuzovat podle počtu uzavřených obchodů složky, nejdřív po 30, ne podle uplynulého času.

Živý kód složky dává za 26 dní roku 2025 stejné váhy jako výzkum. V přehrání od 1. do 21. prosince 2026 skončila verze 99 na 10 255,99 USDT, na cent stejně jako 94.

## Pokusy 100 a 101: osm dalších zdrojů

Výběr na letech 2021 až 2024, každý zdroj jedna hlavní varianta a dva sousedé. Žádný nepostoupil, roky 2025 a 2026 se pro ně neotevřely.

| Zdroj | Myšlenka | Ročně po nákladech | Proč neprošel |
|---|---|---:|---|
| P. Přestřelení | Short po prudkém růstu s obřím obratem | −8,3 % | Jedna mince z jedenácti roste dál a sebere všechen zisk |
| S. Uvedení na spot | Short po zahájení spotového obchodování | −0,5 % | Jen šest použitelných událostí za čtyři roky |
| Q. Krajní financování | Inkaso mimořádně vysokých sazeb | +2,8 % | Bez pěti nejlepších obchodů ztráta, náhoda 16 % |
| R. Průraz | Nákup nového maxima po klidném období | +2,3 % | Zisk nese několik obchodů, náhoda 19 % |
| V. Propad jedné mince | Nákup po pádu o 25 % za den | −2,1 % | Mince v průměru padají dál |
| K. Skupiny | Silné skupiny podobných mincí proti slabým | −3,5 % | Silné skupiny silné nezůstávají |
| Z. Opozdilci | Mince, která nedohnala svou skupinu | −5,4 % | Hrubý zisk nula, náklady zůstanou |
| T. Čtvrtletní kontrakty | Prémie čtvrtletních kontraktů BTC a ETH | −0,6 % | Vysoká prémie jen předpovídá vysoké financování |

## Co z toho plyne

Za jeden den prošlo zkouškou 92 variant a osmnáct směrů. Snadný zdroj dalšího zisku v těchto datech zřejmě není. Další pokusy na stejné historii hlavně zvyšují šanci, že něco vyjde náhodou. Užitečnější jsou nová data z běžících účtů.

Pokus se spouští skriptem `nove99.py`, s `--open` počítá roky 2025 a 2026. Jednorázové skripty zdrojů z pokusů 100 a 101 v repozitáři nejsou.
