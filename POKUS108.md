# Pokus 108 · Různé učící se modely

22. prosince 2026 · [plán zapsaný předem](PLAN108.md) · společný základ `modely108.py`, složení `slozeni108.py` · varianty v [registr95.csv](registr95.csv)

**Neuronové sítě ani jejich spojení se stromy zisk nezvýšily.** Dohromady řadí mince o desetinu přesněji než dosavadní stromy, na účtu z toho ale nezbylo nic. Podmínky se nesplnily a roky 2025 a 2026 se neotevřely.

| Model | Přesnost | Shoda se stromy | Binance 2021 až 2024, proti verzi 97 | Kraken 2022 až 2024, proti 97EU |
|---|---:|---:|---:|---:|
| Stromy verze 97 | 0,065 | | | |
| Neuronová síť | 0,052 | 0,69 | −2,5 % | −2,7 % |
| Síť s pamětí | 0,062 | 0,52 | −3,4 % | −1,3 % |
| Síť s pozorností mezi mincemi | 0,055 | 0,61 | −0,1 % | −3,0 % |
| Jiné rodiny stromů | 0,056 | 0,90 | −4,7 % | −2,4 % |
| Hodinová síť | 0,061 | 0,38 | −4,9 % | −5,4 % |
| **Všechny společně** (hlavní varianta) | **0,072** | | **+0,1 %** | **−0,9 %** |
| Soutěž podle posledních 180 dní | 0,073 | | +0,2 % | −1,0 % |

Přesnost je pořadová korelace předpovědi s výnosem následujícího dne v koši 100 mincí. Rozdíly jsou ročně, po nákladech a při stejném kolísání. Pravděpodobnost, že přínos společné varianty na Binance není kladný, je 46 %. Na Krakenu by rok 2022 skončil −1,7 % a rok 2023 −3,5 %.

## Co jsme se dozvěděli

- **Přesnější pořadí není totéž co vyšší zisk.** Sítě lépe řadí běžné dny a běžné mince, výdělek ale tvoří menšina velkých pohybů.
- **Hodinová síť vidí něco jiného než stromy** a je skoro stejně přesná. Přesto z ní zisk nevznikl. Její signál rychle mizí a denní obměna ho nestihne využít.
- **Přesouvat důvěru k momentálně úspěšnějším modelům nepomáhá.** Váhy se skoro nehnuly, žádný model nebyl dlouho o tolik lepší.
- Dosavadní stromy jsou na tahle data dobrá volba. Limitem jsou data, ne druh modelu.

## Jak se to dělalo

Pět modelů připravilo pět výzkumníků, kteří výsledek účtu neviděli. Nastavení volili jen na datech do konce roku 2020. Každý model se učil dopředu každého půl roku a u každého prošla zkouška, že budoucí data nemění dřívější předpovědi. Zkoušelo se vždy jedno z osmi přeučení. Způsob složení byl uložený dřív než první výsledek. Zařadily se všechny modely bez ohledu na úspěch.

## Meze

- Rok 2020 je na volbu nastavení krátký a neklidný. Rozdíly mezi zkoušenými variantami sítí byly většinou v mezích náhody, lepší nastavení tedy může existovat.
- Nové modely se přeučovaly každého půl roku, stromy každé čtvrtletí. Část jejich zaostávání může být z toho.
- Síť s pamětí ve čtyřech posledních přeučeních narazila na předem daný strop délky učení. „Paměť“ je v ní čtení posledních 60 dní konvolucí, která na roce 2020 vyšla lépe než rekurentní síť.
