# Plán pokusu 116 · Skutečná rozpětí na Krakenu a levnější hodina

Zapsáno 22. prosince 2026 před stažením historie rozpětí.

## Proč

Všechny zpětné výpočty účtu 97EU odhadují skluz ze šesti snímků knihy z jediného odpoledne (22. prosince 2026). Kraken ale zveřejňuje historii nejlepších cen (`api/charts/v1/analytics/{kontrakt}`). První letmý pohled průzkumníka na jednu minci naznačil, že v roce 2024 mohla být rozpětí několikrát širší. **Výsledky na Krakenu mohou být proto nadhodnocené a musíme to vědět, ať to dopadne jakkoli.**

## Část A: oprava nákladů (není to varianta, výsledek platí vždy)

1. Stáhnout nejlepší nabídku a poptávku pro mince z výběru 97EU, hodiny 0 až 4 UTC, od začátku historie (jaro 2023). Zjistit, zda jde o okamžitý stav, nebo průměr, a porovnat ji s dnešním nahráváním knih.
2. Přepočítat účty 97EU a 97EU se signálem Coinbase se skutečným polovičním rozpětím každé mince a dne. Kde historie chybí, použít nejbližší pozdější měsíc téže mince, a kde není ani ten, dosavadní odhad násobený typickým poměrem.
3. Vypsat rozdíl proti dosavadním číslům pro roky 2023 až 2026. Roky 2025 a 2026 už jsme u obou účtů viděli, nejde o nové otevření.

## Část B: levnější hodina (jediná varianta)

Tytéž obchody ve 3:13 UTC místo v 0:13. Náklad je poloviční rozpětí, poplatek 0,05 % a pohyb ceny mezi 0:13 a 3:13 ve směru obchodu.

Vývoj červen 2023 až prosinec 2024, potvrzení roky 2025 a 2026 jednou. Postoupí, když je celková úspora aspoň 1 bazický bod na obchod, kladná aspoň ve dvou třetinách měsíců a u nákupů i prodejů zvlášť. Jiné hodiny se nehledají.
