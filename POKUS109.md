# Pokus 109 · Data, která nejsou z Binance

22. prosince 2026 · [plán zapsaný předem](PLAN109.md) · [zmrazená pravidla](plan109-nova.json) · [pravidla účtů](plan109b.json) · varianty v [registr95.csv](registr95.csv)

**Jeden signál prošel: kolik se mince obchoduje na americké burze Coinbase.** V letech 2021 až 2024 přidal verzi 94 téměř 5 % ročně a tři oponenti ho nevyvrátili. V letech 2025 a 2026 z toho ale zbylo jen 0,7 % ročně na Binance a 1,7 % na Krakenu, a rok 2026 byl bez přínosu. Předem dané podmínky jsou splněné, verze se signálem proto dostala vlastní virtuální účty **94C** a **97EU100C**. Důkaz, že je lepší, nemáme.

## Co se zkoušelo (2021 až 2024, proti verzi 94)

| Směr | Ročně | Náhoda | Závěr |
|---|---:|---:|---|
| **R. Podíl Coinbase na obratu** | **+4,9 %** | pod 0,01 % | prošel, kladný každý rok |
| Cena na Coinbase proti Binance | −0,2 % | 57 % | neprošel |
| K. Podíl korejské burzy Upbit | −0,6 % | 66 % | neprošel |
| Cena na Upbitu proti Binance | 0,0 % | 48 % | neprošel |
| S. Přibývání mincí v oběhu | −0,5 % | 61 % | neprošel |
| F. Poplatky, obraty a stablecoiny na řetězcích | +1,9 % | 4 %, po opravě na počet směrů 26 % | neprošel |
| W. Návštěvy článků na Wikipedii | – | – | nezměřeno, Wikipedie automatické čtení příliš omezuje |

Varianta „vše“ se nepočítala, protože chybí směr W. Rozdíly jsou při stejném kolísání a po nákladech.

## Signál z Coinbase

Jak rychle roste obrat mince na Coinbase proti obratu jejího perpetualu na Binance, posledních 7 dní proti předchozím 56. Od toho se odečte, co bot už zná: výnos za 7 a 30 dní a růst obratu na Binance.

| Proti stejné verzi bez signálu, ročně | 2021 až 2024 | 2025 | 2026 | 2025 a 2026 | Náhoda |
|---|---:|---:|---:|---:|---:|
| 94 na Binance | +4,9 % | +2,8 % | −1,6 % | **+0,7 %** | 31 % |
| 97 na Binance | +4,9 % | +3,0 % | −1,5 % | +0,8 % | 27 % |
| 97EU na Krakenu (od dubna 2022) | +2,5 % | +3,3 % | 0,0 % | **+1,7 %** | 11 % |

Na Krakenu by účet se signálem bez násobku pozic vydělal v letech 2022 až 2026 postupně 2,8 %, 1,6 %, 24,9 %, 23,1 % a −3,3 %.

### Co ověřili oponenti

- **Přepočet od nuly** z vlastních dat a vlastním programem dal +4,8 %. Žádný pohled do budoucnosti, žádná záměna mincí.
- **Zrušené mince výsledek nezměnily.** První výpočet měl jen mince, které na Coinbase přežily, po doplnění zrušených vyšlo totéž.
- **Není to náhoda ani po 125 variantách.** Žádná ze 772 náhodných náhražek se k výsledku nepřiblížila.
- **Není to převlečený údaj z Binance.** Podíl spotu na Binance takový přínos nemá.
- **Nestojí na pár mincích ani měsících,** i když se po jejich odebrání zmenší.

### Co proti němu mluví

- **Slábne.** Už druhá polovina roku 2024 byla bez přínosu a rok 2026 také.
- **Důvod není potvrzený.** Podíl Coinbase proti OKX nic nepředpovídá, takže nejde jednoznačně o americké kupce. Spíš o zájem na spotu mimo Binance.
- Na ztrátové straně nejsou závislosti hladké, část přínosu z let 2021 až 2024 tedy mohl být šum.
- Šlo o jedenáctý pohled na roky 2025 a 2026.
- Na Krakenu stojí přínos z let 2022 až 2024 na několika měsících a mincích. Bez tří nejlepších měsíců by nezbylo skoro nic.

### Živý provoz

- Bot si po půlnoci přečte asi 150 mincí, trvá to čtvrt minuty. Uzavřená denní svíčka se v dalších minutách neměnila.
- **Výpadek Coinbase bota nezdrží.** Rozhodne z posledních uložených dat, signál platí nejvýš sedm dní a potom bot pokračuje bez něj.
- Živý kód dal na sedmi listopadových dnech stejná rozhodnutí jako výzkum (korelace 0,99999).
- Data z Coinbase jsou jen pro vlastní použití, do repozitáře se neukládají. Úplné podmínky na [coinbase.com/legal/market_data](https://www.coinbase.com/legal/market_data) jsme odsud nemohli přečíst.

## Zopakování

| Soubor | Účel |
|---|---|
| `burzy109.py` | Stažení dat z jiných burz, Coin Metrics a DefiLlama |
| `nova109.py` | Měření směrů |
| `open109.py` | Zmrazený signál, zkouška a jediné otevření let 2025 a 2026 |
| `coinbase109.py` | Stejný signál pro běžící účty |
