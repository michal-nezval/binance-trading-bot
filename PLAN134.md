# Plán pokusu 134 · Učit model výnos místo pořadí

Zapsáno 23. prosince 2026 ve 2:32 UTC před učením.

## Proč

Přesnější modely tu opakovaně nepřinesly peníze (pokusy 108 a 133). U pokusu 133 je vidět proč: rozdíl krajních pětin předpovědi se zlepšil v mediánu ze 45 na 52 bodů, v průměru jen z 31,5 na 33,3. Model se učí **pořadí** mincí uvnitř dne, takže pohyb o 1 % a o 30 % mají skoro stejnou váhu. Portfolio ale vydělává součet skóre × (výnos / kolísání). Cíl učení má být totéž.

## Změna

Cíl = (výnos za výhled po plnění − financování) / očekávané kolísání za stejnou dobu, bez průměru koše ten den, oříznutý na ±4. Místo dosavadního pořadí téhož čísla. Všechno ostatní jako ve verzi 97: společné učení, čtvrtletní přeučení, výhledy 1, 3 a 7 dní, nastavení, semínko, pořadí předpovědi do skóre, pevná polovina.

- **V1:** dosavadních 21 vstupů.
- **V2:** 26 vstupů, tedy i pět vlastností z pokusu 133.

Oříznutí ±4 je zvolené předem a jinak se nezkouší.

## Podmínky

Roky 2021 až 2024, Kraken od dubna 2022. Při stejném kolísání lepší než verze 97 při běžných i horších nákladech, aspoň tři roky ze čtyř (Kraken dva ze tří), náhoda krát dvě pod 10 %. Kraken a Binance se hodnotí zvlášť jako v [plánu 133](PLAN133.md). Co projde, jde k oponentovi, zmrazí se a jednou se spočítají roky 2025 a 2026.
