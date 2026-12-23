# Plán pokusu 127 · Náhrada chybějících mincí na Krakenu

Zapsáno 23. prosince 2026 v 0:20 UTC před výpočtem.

## Proč

Krakenský bot vezme portfolio celého trhu a mince, které na Krakenu nejsou, prostě vynechá. Ztratí tím i sázky na celé skupiny mincí, i když by šly vyjádřit jinými. Místo škrtání se dá hledat portfolio z dostupných mincí, které se bude pohybovat co nejpodobněji jako to úplné.

## Jediná varianta

Každý den: cílové portfolio verze 97 se signálem Coinbase na celém trhu (před vyhlazením) = w. Hledá se portfolio v z mincí dnešního výběru 97EU, které minimalizuje

součet čtverců rozdílu denních výnosů w a v za posledních 90 dní + λ × součet čtverců (kolísání mince × (v − dnešní škrtnuté portfolio)),

kde λ = 90 × průměrná denní rozptylová složka, tedy obě části váží zhruba stejně. Potom stejná neutralita, strop 5 % na minci, hrubá expozice nejvýš 1 a vyhlazení 0,2. Výnosy jen z dnů známých při rozhodnutí.

Měření jako u [pokusu 121](PLAN121.md): Kraken, skutečná rozpětí, vývoj duben 2022 až prosinec 2024, srovnání s účtem 97EU100C. Postoupí, když je při stejném kolísání lepší při obou rozpětích, aspoň ve dvou letech ze tří, náhoda pod 10 %, propad nejvýš o 2 procentní body horší. Potvrzení leden 2025 až listopad 2026 jednou.
