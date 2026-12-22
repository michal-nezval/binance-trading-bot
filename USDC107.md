# Častější nákupy po jednoprocentním poklesu

**Větší vzorek umožnil přesnější měření. Nákupy po prvním plošném poklesu o 1 % ztratily 77,10 USDC. Model připustil jediný nákup se ztrátou 2,09 USDC.** Podmínky pro další virtuální účet nesplnila žádná varianta.

## Co jsme měřili

Na osmi párech USDC vyhledáme jednou za pět minut první případ dne, kdy aspoň čtyři měny ztratí během 15 minut nejméně 1 %. Vybereme měnu s největším propadem. Platí stejná pravidla obratu, časů a plnění jako u [pokusů se 3% propadem](USDC104.md). Výstup je po hodině nebo dřív při aktivaci 3% ochranné hranice. Každé provedení má prodlevu a limit účasti na skutečně obchodovaném objemu. Po odmítnutí návrhu bot ten den nic dalšího nekupuje.

Z 993 kalendářních dnů se našlo 559 odlišných dnů s návrhem. Vyšší hranice 2 a 3 % jsme v tomto pokusu použili pouze pro počty a kontrolu. U 3 % jsme ověřili shodu měn a časů všech 55 původních signálů. První dosažení mírnějšího poklesu může nastat mnohem dřív a týkat se jiné měny.

- **Trénink od 1. 4. 2024 do 27. 6. 2025** zahrnuje 284 příležitostí, 260 provedených nákupů a 40 477 439 transakcí z denních archivů. Použili jsme 38 existujících souborů a doplnili 246. Celý výběr zabírá 563 MB. U všech dnů jsme ověřili kontrolní součet, návaznost obchodů, počty, ceny a objemy po minutách.
- **28. 6. 2025** jsme vynechali mezi tréninkem a testem.
- **Test od 29. 6. 2025 do 19. 12. 2026** zahrnuje 539 kalendářních dnů, 275 příležitostí a 66 880 463 transakcí příslušných měn a dnů. Odhady byly uloženy před přehráním. Tento úsek byl využit při vývoji dřívějších strategií.

Stejných šest ukazatelů a stejný postup učení jako v [pokusu 106](USDC106.md). Tréninkové výsledky zde pocházejí přímo z jednotlivých transakcí v USDC. U neprovedených nákupů je výsledek nulový. Výběr se řídí kladným odhadem čistého výsledku na 125 USDC. Výši skutečného návrhu omezuje i 1,25 % zůstatku. Počáteční účet má 10 000 USDC.

## Čistý výsledek za 539 dní

| Simulace | Obchody bez filtru | Bez filtru | S filtrem | Bez filtru po vynechání 3 nejlepších dní |
|---|---:|---:|---:|---:|
| Běžné plnění | 274 | −77,10 | −2,09 | −104,27 |
| Zpoždění 3 min | 275 | −107,52 | −1,92 | −126,25 |
| Nižší likvidita a vyšší skluz | 274 | −120,51 | −2,29 | −146,38 |

Při běžném plnění bylo 107 výher a 92 částečných nákupů. Hrubý zisk 4,19 USDC nestačil na poplatky 54,19 a skluz 27,10 USDC. Maximální propad účtu bez filtru dosáhl 0,855 %. Při držení BTC za 125 USDC a zbytku v hotovosti vyšla ztráta 70,38 USDC. Držení BTC za celý účet ztratilo 5 630,35 USDC. Tyto varianty mají odlišnou dobu a velikost expozice. Hotovost zůstala na 10 000 USDC.

Filtr povolil jen ADA dne 1. prosince 2025 v 00.20 UTC. V běžném scénáři se proti neomezenému výběru zlepšil o 75,00 USDC. Rozdíl vznikl téměř úplným vynecháním obchodů. Orientační 95% interval čistého výsledku vůči hotovosti z 28denních bloků vychází od −6,27 do 0,00 USDC. Jediný obchod je pro hodnocení strategie nedostatečný.

## Spolehlivost modelu

Z 275 příležitostí skončilo 107 v plusu, tedy 38,9 %. Průměrná předpověď byla 38,4 %. Brierovo skóre 0,2347 je mírně lepší než 0,2377 při použití samotného tréninkového průměru. Žádná předpověď nedosáhla 50 %. Střední čtvercová chyba peněžního odhadu 3,204 USDC² byla horší než 3,162 USDC² u konstantního odhadu. Pro tyto metriky má každá příležitost stejný rozpočet 125 USDC včetně případů, kdy se nevyplnil.

Druhým postupem jsme ověřili ocenění tréninkových i testovacích příkladů a 2 466 plnění v přehráních různých účtů nad týmiž daty. Další vývoj se zaměří na vhodnost načasování a reálně dostupný objem při výrazných pohybech. Zvyšování frekvence samotným snížením hranice se v tomto testu neosvědčilo.

[Plán](plan107.json) · [Inventář](reports/events107/inventory.json) · [Model](reports/events107/model.json) · [Odhady](reports/events107/predictions.csv) · [Vyhodnocení](reports/events107/result.json) · [Obchody](reports/events107/trades.csv)
