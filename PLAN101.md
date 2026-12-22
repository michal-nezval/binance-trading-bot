# Plán pokusu 101 · Šest dalších samostatných zdrojů

Zapsáno 22. prosince 2026 před jakýmkoli výpočtem výnosů těchto složek. Běží souběžně s pokusem 100.

Každý zdroj má jednu hlavní variantu a dva sousedy, kteří slouží jen ke zkoušce stálosti. Vybrat se mezi nimi nesmí.

| Směr | Zdroj | Hypotéza | Hlavní varianta | Sousedé |
|---|---|---|---|---|
| Q | Krajní financování | Když jedna strana platí mimořádně vysokou sazbu, vyplatí se být na druhé i po pohybu ceny. Verze 94 zná jen pořadí sazeb, ne jejich velikost. | vstup na inkasující straně, když součet sazeb za 3 dny přesáhne 1 % v absolutní hodnotě, konec při poklesu pod 0,3 % nebo po 14 dnech | práh 0,6 % a 1,5 % |
| R | Průraz | Mince, která po klidném období udělá nové 90denní maximum s trojnásobným obratem, pokračuje v růstu proti koši. | dlouhá pozice, držení 20 dní | 10 a 40 dní |
| V | Propad jedné mince | Pokles mince za den aspoň o 25 % proti koši bez zrušení kontraktu je přehnaný a část se vrátí. | dlouhá pozice od dalšího dne, držení 7 dní | 3 a 14 dní |
| K | Skupiny | Podobné mince (skupiny z korelací za 90 dní) se střídají v oblibě. Silná skupina zůstává silná. | long tři nejsilnější a short tři nejslabší skupiny podle 14denního výnosu, týdenní obměna | výhled 7 a 30 dní |
| Z | Opozdilci | Mince, která nedohnala pohyb své skupiny, ho v dalších dnech dožene. | long opozdilci a short předběhlíci podle odchylky od skupiny za 3 dny, denní obměna po čtvrtinách | odchylka za 1 a 7 dní |
| T | Čtvrtletní kontrakty | Prémie čtvrtletních kontraktů BTC a ETH proti perpetualu se do vypořádání vytratí. | short čtvrtletní a long perpetual, když je prémie po odečtení očekávaného financování aspoň 4 % ročně, držení do vypořádání nebo do vymizení prémie | práh 2 a 8 % |

## Společná pravidla

- Trh, náklady, plnění a zajištění jako v [PLAN100.md](PLAN100.md): perpetualy s obratem nad 5 milionů USDT a spotovým párem, stáří aspoň 45 dní, rozhodnutí v 0 UTC, nejvýše 2 % účtu na minci a 30 % hrubé expozice složky včetně zajištění v koši 60 měn. Dvojnásobný skluz platí u událostí Q, R a V. Složky K a Z jsou samy zajištěné, K a Z obchodují jen koš 60 měn. Složka T smí mít hrubou expozici 60 %, protože obě strany jsou tatáž mince.
- Krátké pozice se zavírají při růstu o 100 %, dlouhé při poklesu o 50 % proti vstupu.
- Výběr na letech 2021 až 2024. Data čtvrtletních kontraktů se pro směr T stáhnou jen do konce roku 2024.

## Kdy zdroj postoupí

Podmínky z PLAN100.md a navíc, protože se zkouší šest zdrojů najednou: pravděpodobnost, že průměrný výnos samotné složky není kladný, musí být pod 5 % (blokový bootstrap). Postupující zdroje přepočítá oponent, potom se zmrazí a každý se jednou spočítá na letech 2025 a 2026 podle PLAN99.md. Podíl každého přijatého zdroje je dvě třetiny, celková hrubá expozice účtu nejvýše 1.
