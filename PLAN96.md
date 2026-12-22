# Plán pokusu 96 · Častější rozhodování

Zapsáno 22. prosince 2026 před prvním výpočtem, v době, kdy z pokusu 95 neprošly směry provedení, pozice a portfolio.

## Proč

Pokus 95 ukázal, že zlepšit denní portfolio dalšími příznaky je těžké: tři až čtyři roky dat nestačí na rozlišení přínosu kolem 1 % ročně. Verze 94 se rozhoduje jednou denně podle dne končícího o půlnoci UTC. Dvě věci tím zůstávají ležet: čerstvější informace během dne a krátkodobé pohyby, které denní svíčka nevidí. Více nezávislých rozhodnutí navíc zkrátí dobu, za kterou se pozná, jestli bot opravdu vydělává.

## Směry a nejvyšší počet variant

| Směr | Hypotéza | Variant nejvýše |
|---|---|---:|
| F. Fáze | Stejný signál počítaný ze čtyř posunutých dnů (konec v 0, 6, 12 a 18 hodin UTC) a rozdělený na čtyři dílčí portfolia reaguje dřív a méně závisí na jedné hodině. Učení ze všech fází dává čtyřikrát víc příkladů. Obrat zůstává podobný. | 6 |
| G. Hodiny | Samostatný signál na 4 až 24 hodin z hodinových cen, toku tržních pokynů, prémie a okolí plateb financování. Má vydělat po nákladech sám a málo souviset s verzí 94. | 12 |

## Pravidla

- Vybírá se jen na letech 2021 až 2024. Data od ledna 2025 se neotevírají do zmrazení.
- Náklady jako u verze 94: poplatek 0,05 % a skluz 0,05 % na každé straně, horší skluz 0,15 %. Změřené nižší náklady z pokusu 95 se nepoužijí.
- Plnění průměrnou cenou hodiny po rozhodnutí. Rozhodnutí v čase T zná jen hodiny ukončené do T.
- Výpočet na jemnější časové síti musí pro denní verzi 94 dát stejný výsledek jako dosavadní denní výpočet.
- Registr, nejvyšší počty variant a nezávislý přepočet jako v pokusu 95.

## Kdy se prvek přijme

Podmínky 1 až 5 z [PLAN95.md](PLAN95.md) proti verzi 94 beze změny. Směr G se posuzuje jako složený účet: 94 a nový signál se stejným příspěvkem ke kolísání, hrubá expozice nejvýše 1. Samostatně musí být signál G po běžných nákladech kladný alespoň ve třech ze čtyř let.

## Další postup

Složení, zmrazení a jediný pohled na roky 2025 a 2026 podle PLAN95.md. Pokud pokus 95 neotevře kontrolní období, jde o osmý pohled, jinak o devátý. Pokud neprojde nic, zveřejní se neúspěch a dál platí verze 94.
