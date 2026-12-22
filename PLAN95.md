# Plán pokusu 95 · Nová data a levnější provedení

Zapsáno 22. prosince 2026 před stažením nových dat a před prvním výpočtem.

## Co se nemění

Zkouška verze 94 běží od 23. prosince 2026 podle `plan94b.json` beze změny. Pokus 95 je samostatný. Pokud uspěje, dostane vlastní virtuální účet vedle verzí 94 a 93.

## Proč nový pokus

Verze 94 využívá jen ceny, obrat a financování. Má dvě známé slabiny: zisk roku 2026 je po odečtení trhu statisticky nerozeznatelný od nuly a náklady berou asi 4 % ročně. Další ladění stejných příznaků by jen přizpůsobilo model minulosti. Pokus proto přidává údaje, které projekt pro tento obchod dosud nepoužil, a měří levnější provedení.

## Data a oddělení období

- Vybírá se výhradně na letech 2021 až 2024. Nové tabulky končí 31. prosince 2024. Data od ledna 2025 se stáhnou až po zmrazení pravidel.
- Údaje o otevřených pozicích začínají u většiny kontraktů 1. prosince 2021. Jejich přínos se hodnotí na letech 2022 až 2024.
- Každý příznak smí použít jen hodnoty zveřejněné do konce dne rozhodnutí a musí být dostupný i živě z veřejného rozhraní bez klíče.
- Stromy se učí průběžně jako u verze 94. Žádná předpověď nevzniká z dat, na kterých se model učil.

## Směry a nejvyšší počet variant

| Směr | Hypotéza | Variant nejvýše |
|---|---|---:|
| A. Pozice | Růst otevřených pozic bez růstu ceny a jednostranně nakloněný dav (poměr účtů long a short) předchází slabšímu relativnímu výnosu. Velcí obchodníci mají proti davu informaci. | 12 |
| B. Tok | Převaha tržních nákupů na spotu předchází růstu, na perpetualech bez spotu obratu. Prémie perpetualu proti indexu se vrací. Průměrná velikost obchodu odlišuje velké účastníky. | 12 |
| C. Provedení | Limitní pokyny, delší rozložení a pásmo bez obchodu sníží náklady víc, než kolik stojí nevyplněné pokyny a zpoždění. Signál se nemění. | 12 |
| D. Model | Učení na výnosu očištěném o trh, delší či kratší přeučování, více semínek a jednodušší lineární model vedle stromů zlepší stálost, ne jen průměr. | 12 |
| E. Portfolio | Kovarianční zmenšení rizika, cílování kolísání a omezení skupin podobných mincí sníží propady bez ztráty výnosu. | 12 |

Každá spočítaná varianta se automaticky zapisuje do registru. Počítají se i nepovedené.

## Kdy se prvek přijme

Srovnává se celý účet s prvkem proti verzi 94 na stejných dnech, čistě po nákladech:

1. rozdíl průměrného denního výnosu při stejném kolísání je kladný při běžných i horších nákladech,
2. rozdíl je kladný alespoň ve třech ze čtyř let (u směru A ve všech třech letech),
3. jednostranná pravděpodobnost náhody z blokového bootstrapu je po opravě na počet variant ve směru pod 10 %,
4. citlivost na trh zůstane v absolutní hodnotě pod 0,05 a propad se nezhorší o víc než 2 procentní body,
5. výsledek zopakuje druhý, nezávisle napsaný výpočet a neprojeví se závislost na jediné minci nebo jediném měsíci.

Směr C se místo bodu 3 posuzuje opatrným modelem plnění: limitní pokyn se vyplní jen tehdy, když cena jeho úroveň skutečně prorazí, zbytek se dokoupí za tržní cenu.

## Sestavení a jediný pohled na roky 2025 a 2026

Přijaté prvky se složí bez dalšího ladění a složená verze musí splnit body 1 až 4 znovu. Potom se zmrazí do `plan95-nova.json` (`plan95.json` patří starší studii se stejným číslem). Pokud neprojde nic, pokus končí a zveřejní se jako neúspěšný.

Po zmrazení se jednou spočítají roky 2025 a 2026. Pro toto období je to osmý pohled, výsledek proto není nezávislý důkaz a uvede se bez ohledu na to, jak dopadne. Nový účet verze 95 se založí jen tehdy, když verze 95 na tomto období neprodělá při běžných nákladech a není horší než 94 o víc než 3 procentní body ročně. O kvalitě rozhodnou nová data.
