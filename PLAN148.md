# Plán pokusu 148 · Rychlá zkouška na nepoužitých letech 2018 až 2020

Zapsáno 23. prosince 2026 v 12:32 UTC, před stažením dat.

## Proč

Čekat rok na budoucí data ([plán 147](PLAN147.md)) je pomalé. Roky 2018 až 2020 projekt použil jen jednou, na sílu měn. Signály z pokusů 135, 140 a 143 se na nich nikdy neměřily ani nevybíraly. Hodinové ceny spotu Binance z té doby existují i pro zrušené mince, hlavně v párech proti bitcoinu.

## Data

Měsíční archivy hodinových svíček spotu Binance, páry proti BTC, u BTC samotného a jako náhrada páry proti USDT. Ceny i obraty se převedou na dolary. Coin Metrics (MVRV, aktivní adresy, tržní hodnota) a DefiLlama (poplatky sítí).

**Koš:** každý den 60 mincí s nejvyšším mediánem obratu za 30 dní, stáří aspoň 30 dní a obrat aspoň 100 000 USD denně. Bez stablecoinů.

## Signály beze změny pravidel a znamének

- 135: minus korelace hodinového výnosu se změnou hodinového obratu za 7 dní.
- 140: pořadí aktivních adres a poplatků sítě k tržní hodnotě, průměr dostupných, data dva dny stará.
- 143: minus logaritmus MVRV, průměr 7 dní, data dva dny stará.
- Pokus 141 na těchto letech spočítat nejde, tehdejší model neexistuje.

Všechny se očistí o výnos za 7 a 30 dní a růst obratu, jako v pokusu 109. **Rozhoduje průměr pořadí všech tří**, chybějící údaj je neutrální.

## Měření

Samostatné portfolio s pravidly bota: velikost podle kolísání, neutralita k trhu, strop 5 %, denní krok 20 %, náklady 0,1 % na každé straně, horší náklady 0,2 %. Období leden 2018 až prosinec 2020. K tomu přísada čtvrtinou skóre k síle měn za 7, 14 a 30 dní, tedy k části bota, která se na těch letech dá spočítat.

## Kdy projde

1. Samostatné portfolio je po nákladech v zisku s náhodou pod 10 % a kladné i při horších nákladech.
2. Kladné aspoň ve dvou letech ze tří a bez tří nejlepších mincí.
3. Jako přísada k síle měn zlepší výsledek při stejném kolísání.

**Když projde,** složený signál dostane virtuální účet hned, nečeká se rok. **Když neprojde,** nápady 135, 140 a 143 se zahodí i z plánu 147. Jednotlivé signály se vypíší jen pro přehled a samy projít nemohou.

Krátké pozice v malých mincích tehdy ve skutečnosti nešlo otevřít a trh byl jiný. Zkouška proto ověřuje, jestli jev vůbec existuje, ne kolik by vydělal.
