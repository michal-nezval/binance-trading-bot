# Plán pokusu 146 · Kandidát na novou verzi

Zapsáno 23. prosince 2026 v 11:52 UTC, před otevřením let 2025 a 2026 a před výpočtem složené varianty.

## Odkud změny jsou

Druhé kolo průzkumu mělo sedm nových směrů. Na letech 2021 až 2024 v něm vznikly tři nápady, které po nákladech zlepšily i dosud nejlepší základ se signálem Coinbase, na Binance i na Krakenu.

| Změna | Důvod | Binance | Kraken | Kolik variant průzkumník zkusil |
|---|---|---:|---:|---:|
| Naučená polovina skóre dostane dvě třetiny místo jedné poloviny | pozice opřené jen o pevnou polovinu prodělávaly 2,9 % ročně, naučený model tytéž údaje už zná | +4,0 % | +1,9 % | 20 |
| Pohyb z amerických hodin pokračuje, ostatní se vrací | stejný jev je popsaný u akcií (Lou, Polk a Skouras), našli ho dva průzkumníci nezávisle | +2,2 až +2,8 % | +1,3 až +2,0 % | 4 a 50 |
| Nápadné dny se vracejí | kupující přeceňují dny, kdy se mince hýbala jinak než trh (Cosemans a Frehen) | +2,6 % | +1,3 % | 20 |

**Tato čísla jsou nadhodnocená**, protože jde o nejlepší výsledky z desítek pokusů. Nic nedokazují. Rozhodnout může jen období, na kterém se nevybíralo.

## Proč jedna složená varianta

Každé otevření let 2025 a 2026 zvyšuje šanci na náhodný úspěch. Všechny tři změny se proto otevřou **najednou a jen jednou**. Rozhoduje výsledek celku. Jednotlivé části se potom vypíší jen pro vysvětlení a samy projít nemohou.

## Pravidlo

1. Jádro v každém koši: pořadí z (1/3 × pevná + 2/3 × naučená polovina) verze 97. Dnes je to 1/2 a 1/2.
2. Čtvrtina signálu Coinbase jako dosud.
3. Americké hodiny, průměr pořadí dvou definic průzkumníků, protože ani jednu nejde označit za správnou:
   - součet hodinových výnosů proti průměru koše 100 za svíčky 14 až 20 UTC v pracovní dny, posledních 14 dní, dělený kolísáním, očištěný jako v pokusu 109,
   - A = totéž pro svíčky 12 až 23 UTC v pracovní dny, B = všechny ostatní hodiny. Signál (A/√(5/14) − B/√(9/14)) / kolísání, očištěný o pořadí skóre 97, výnosu za 7 a 30 dní děleného kolísáním, kolísání a obratu.
4. Nápadné dny: s = |r − m| / (|r| + |m| + 0,1), kde r je denní výnos mince a m průměr koše 100. Dny se v okně seřadí podle s, váha 0,7 na pořadí, normovaná na průměr 1. Signál je minus (vážený průměrný výnos − prostý průměrný výnos). Průměr pořadí z oken 20, 30 a 60 dní, očištěný jako v pokusu 109.
5. Průměr pořadí z bodů 3 a 4 tvoří čtvrtinu skóre, zbylé tři čtvrtiny je skóre z bodů 1 a 2.

Velikost pozic, neutralita, strop 5 %, denní krok 20 % ani náklady se nemění. Podíly 2/3 a 1/4 se nesmí ladit.

## Pořadí prací

1. Zopakovat výsledky průzkumníků vlastním kódem na letech 2021 až 2024. Co se nezopakuje, se před otevřením opraví nebo vyřadí.
2. Spočítat složenou variantu na vývoji, jen pro kontrolu.
3. Kód zkontroluje nezávislý oponent, potom se zmrazí otiskem.
4. Jednou otevřít leden 2025 až listopad 2026.

## Kdy projde

Základ je verze 97 se signálem Coinbase na Binance a účet 97EU100C na Krakenu. Při stejném kolísání musí platit všechno:

1. Binance aspoň +1,5 % ročně, kladně i při horších nákladech,
2. rok 2025 i 2026 na Binance kladný,
3. kladně i bez tří nejlepších mincí,
4. náhoda pod 15 %,
5. Kraken kladný při rozpětí × 1 i × 1,5.

Když neplatí jen bod 5, týká se úspěch jen Binance. Úspěch vede k novým virtuálním účtům, ne ke skutečným penězům.

## Co není úplně čisté

V `data/trend91/holdout93` leží od 22. prosince výsledky staré verze 93 jen s naučenou a jen s pevnou polovinou za roky 2025 a 2026. Kvůli tomuto plánu je nikdo neotevřel, tehdy je ale někdo vidět mohl. Celé období 2025 a 2026 už navíc projekt otevíral víc než desetkrát.

## Doplněk před otevřením, zapsáno v 12:15 UTC

**Vývoj složené varianty** proti základu při stejném kolísání: Binance +8,5 % ročně (roky +2,9 / +16,9 / +10,2 / +3,9 %, horší náklady +7,8 %, bez tří nejlepších mincí +6,7 %), Kraken +5,0 % (+7,6 / +4,3 / +3,9 %, rozpětí × 1,5 +4,9 %). Asi 0,4 % na Binance jde na vrub drobného rozdílu v uložených předpovědích, v letech 2025 a 2026 tento rozdíl není.

**Oponent** napsal signály i účet vlastním kódem, výsledky vývoje se shodly na 0,1 %. Zamíchání dat po dni rozhodnutí nezměnilo žádný dřívější signál. Chybu nenašel.

**Upřesnění, která v pravidle chyběla:** hodinové výnosy se ořezávají na ±50 %, mezera do tří hodin se překlene poslední cenou, nápadné dny potřebují dvě třetiny platných dní v každém okně, chybějící signál je neutrální. Účet 97EU100C se měří bez násobku pozic. První podmínka se posuzuje na dvě desetinná místa.

**Další přiznání:** jeden průzkumník si prohlédl podíl amerických hodin na kolísání a objemu i za roky 2025 a 2026, bez výnosů signálu. Další rozdělil po letech příjem staré verze 94.

Otisky zmrazených souborů (SHA-256, prvních 16 znaků): signaly.py `37c34f5d99b180cb`, mereni.py `d3a1d8e8900a5949`, pulky.py `2746607d386cc8e6`, skore-full.pkl `2e5ab39940027f1b`, pulky-full.pkl `df3d27b8f3a8f6d4`, vyber.py `80bc2460a22ee025`, zaklad.pkl `a3f022aa85116e24`.
