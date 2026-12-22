# Plán pokusu 97 · Společné učení

Zapsáno 22. prosince 2026 po uzavření pokusu 95 a směru F pokusu 96, před výpočtem složené varianty a před otevřením let 2025 a 2026.

## Proč

Stromy verze 94 se učí zvlášť pro každý koš a jen ze dnů končících o půlnoci. V pokusech 95 a 96 pomohlo víc příkladů dvěma různými způsoby: společné učení ze čtyř košů (+1,2 až +1,5 % ročně, tři podoby, kladné ve všech čtyřech letech) a společné učení ze čtyř fází dne (+0,9 % ročně). Ani jedno nesplnilo přísnou opravu na počet pokusů. Rozhodnout proto musí jiná data.

## Jediná varianta

Vše jako verze 94, mění se jen učení stromů. Pro každý výhled (1, 3 a 7 dní) vznikne jeden model z řádků všech čtyř košů a všech čtyř fází (den končící v 0, 6, 12 a 18 hodin UTC). Nejmenší list a L2 regularizace se násobí poměrem počtu řádků k dosavadnímu učení (4 fáze × 3 za koše = 12, tedy 6000 a 120). Semínko 93. Předpovídá se a obchoduje jen v 0 UTC. Žádná jiná hodnota se nezkouší.

## Postup a rozhodnutí

1. Jeden výpočet na letech 2021 až 2024. Slouží jen jako kontrola, že se nic nerozbilo: rozdíl proti 94 nesmí být záporný při běžných ani horších nákladech. Jinak pokus končí.
2. Zmrazení do `plan97-nova.json`.
3. Jediný výpočet let 2025 a 2026. Verze 97 dostane vlastní virtuální účet, když je rozdíl proti 94 při stejném kolísání kladný při běžných i horších nákladech a propad není horší o víc než 2 procentní body.

Kladný rozdíl za dva roky vyjde i bez skutečného přínosu asi v polovině případů. Splnění proto není důkaz, jen vstupenka do zkoušky na nových datech. Tam se porovná denní rozdíl obou účtů, který je díky korelaci kolem 0,99 mnohem méně zašuměný než samotný výnos. Verze 94 zůstává hlavní a její zkouška se nemění.

Pro roky 2025 a 2026 jde o osmý pohled. Rozdíl mezi společným a odděleným učením na nich dosud nikdo neviděl.
