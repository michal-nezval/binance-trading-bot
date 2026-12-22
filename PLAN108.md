# Plán pokusu 108 · Různé učící se modely

Zapsáno 22. prosince 2026 před učením prvního modelu.

## Proč

Hlavní část signálu verzí 94 a 97 dělá jediný druh modelu, rozhodovací stromy LightGBM. Úpravy stejného modelu (pokus 95 D) skoro nic nepřinesly. Jiné druhy modelů projekt nezkoušel. Každý se plete trochu jinak, a proto jejich průměr bývá spolehlivější než nejlepší z nich.

## Modely

| | Model | Co vidí |
|---|---|---|
| I | Neuronová síť | stejných 21 údajů jako stromy |
| J | Síť s pamětí | průběh posledních 60 dní každé mince: výnos, rozpětí, objem, financování |
| O | Síť s pozorností mezi mincemi | všechny mince dne najednou, učí se i vztahy mezi nimi |
| S2 | Jiné rodiny stromů | CatBoost, náhodný les a stromy učené přímo na pořadí |
| H2 | Hodinová síť | posledních 14 dní po hodinách: výnos, objem, tlak kupujících, prémie |

## Pravidla

- Všechny předpovídají totéž co verze 97: pořadí výnosu mincí za 1, 3 a 7 dní po financování, děleného kolísáním.
- Učí se jen z minulosti a dopředu: přeučení nejméně každého půl roku od ledna 2021, příklad smí do učení, až když je jeho výsledek celý známý. Sítě se učí aspoň s pěti semínky a průměrují se.
- Nastavení každého modelu se volí jen na datech do konce roku 2020. Potom se nemění.
- Data po 31. prosinci 2024 se neotevírají.

## Co se vyhodnotí

1. Každý model samostatně místo stromů, pro přehled. Vybírat se mezi nimi nesmí.
2. **Hlavní varianta „společně“:** prostý průměr pořadí všech pěti modelů a stromů verze 97. Zařadí se všechny modely bez ohledu na jejich výsledek.
3. „Soutěž“: váhy modelů podle jejich přesnosti v předchozích 180 dnech. Zkouší, jestli se vyplatí průběžně přesouvat důvěru k úspěšnějším.

Zbytek beze změny: pevná polovina skóre, koše, neutralita, vyhlazení, náklady.

## Kdy varianta postoupí

1. Na Binance v letech 2021 až 2024 je při stejném kolísání lepší než verze 97 při běžných i horších nákladech, aspoň ve třech letech ze čtyř, s náhodou pod 10 % po vynásobení dvěma (postoupit může jen „společně“ nebo „soutěž“).
2. Pro účet v EU navíc: na cenách Krakenu od dubna 2022 do prosince 2024 lepší než 97EU a po nákladech v zisku v každém z těchto let.
3. Nezávislý přepočet oponentem.

Potom zmrazení a jediný výpočet let 2025 a 2026 (desátý pohled na toto období). Vlastní virtuální účet dostane, když tam proti verzi 97 při stejném kolísání neprodělá a po nákladech bude v zisku.
