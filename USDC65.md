# Kontrola načasování nákupů a dostupného objemu

20. prosince 2026 · Binance Spot · historické simulace bez klíčů a bez příkazů na burze

**Po kontrole likvidity a použití samostatných nákupních a prodejních cen vydělal účet 21,27 USDC za 973 dní.** Z počátečních 10 000 USDC je to +0,213 % za celé období. Po vynechání tří nejlepších dní by ztratil 7,89 USDC. Obchodoval pouze ve 25 dnech. Podmínky pro nasazení nesplnil.

## Pokus 62 · Nákup BTC při plošném pohybu

V [pokusu 61](USDC61.md) vyšly podobné výsledky i při náhodném výběru jiných měn ve stejných časech. Proto jsme se zaměřili na pohyb celého trhu. Při poklesu muselo během posledních pěti minut zlevnit aspoň šest z osmi měn proti USDT a medián změn musel být nejvýše −1 %. Samostatný účet čekal, až za jednu uzavřenou minutu zdraží aspoň šest měn. Třetí účet nakupoval při stejně výrazném plošném růstu. Každý mohl vyslat jeden nákupní signál za pohyb, který skončil návratem pětiminutového mediánu k nule. Obchodovanou měnou byl vždy bitcoin.

| BTC/USDC za leden 2025 až listopad 2026 | Obchody | Hrubý výsledek | Náklady | Čistý výsledek |
|---|---:|---:|---:|---:|
| Při poklesu | 405 | +10,31 | 150,56 | −140,25 |
| Po známce obratu | 406 | +0,01 | 150,89 | −150,88 |
| Při růstu | 469 | −1,58 | 174,16 | −175,74 |

Ze starších 87 signálů pokusu 61 jich 65 přišlo v minutě začátku výrazného pohybu nebo během 14 následujících minut. Takové minuty tvořily 1,73 % sledovaného času. Z 31 provedených virtuálních nákupů pokusu 61 se jich s těmito obdobími překrývalo 12. Samotné pravidlo plošného pohybu tedy vytvořilo mnoho dalších ztrátových vstupů. Čekání na obrat změnilo výsledek o −10,63 USDC s orientačním 95% intervalem od −40,07 do +16,02 USDC.

[Plán 62](plan62.json) · [Překryv signálů](reports/shock62/overlap.csv) · [Výsledky](reports/shock62/simulation.csv) · [Rozklad nákladů](reports/shock62/costs.csv) · [Kontrola](reports/shock62/audit.json)

## Pokus 63 · Opakování původního pravidla na starší historii

Signál z pokusu 61 porovnává cenu téže měny na USDC a USDT po přepočtu pomocí ostatních aktivních měn. Při rozdílu větším než běžné modelové náklady přibližně 0,30 % navrhne nákup levnější měny. Původní pravidla jsme zopakovali od 2. dubna do 31. prosince 2024. Starší měsíce byly součástí jiných vývojových prací. Ve známém pozdějším období jsme nejprve ověřili shodu všech šesti původních simulací. Kromě samostatných období jsme přehráli také jediný účet od dubna 2024 do listopadu 2026.

V běžném scénáři se původní účet zastavil po 22 nákupech už 12. dubna 2024 se ztrátou 88,52 USDC. V pozici LINK zůstalo 5,91905 z původních 6,79025 LINK. Od začátku simulovaného prodeje v 23.31 UTC do půlnoci byl obrat aktivních prodejů 1 317,73 USDC. Při limitu účasti 1 % mohl bot prodat jen za 13,18 USDC před náklady. Pravidla přisuzují zbytku nulovou hodnotu a zakazují další vstupy. Závěrečná cena 15,178 USDC oceňovala zbytek na 89,84 USDC. Účet by při tomto ocenění ukazoval +1,32 USDC. Skutečné provedení prodeje za tuto cenu nelze doložit.

Kontrolní nákupy BTC ve stejných okamžicích v roce 2024 skončily na −99,21 USDC. Pozdější test téhož přístupu skončil na +10,51 USDC.

[Plán 63](plan63.json) · [Simulace](reports/earlier63/simulation.csv) · [Neprodané zůstatky](reports/earlier63/unfinished.csv) · [Kontrola](reports/earlier63/audit.json)

## Pokus 64 · Kontrola likvidity před nákupem

Přidali jsme podmínku, aby v každém souvislém půlhodinovém úseku za posledních 24 uzavřených hodin dosáhl obrat aktivních prodejů alespoň 25 000 USDC. Při sazbě účasti 0,5 % to odpovídá maximálnímu nákupu 125 USDC. U obou problémových vstupů do LINK klesl nejnižší půlhodinový objem na nulu. U dubnového případu přitom samotných 30 minut před nákupem nabízelo při běžné 1% účasti kapacitu 670,14 USDC.

| Návrhy na USDC | Před kontrolou | Po kontrole |
|---|---:|---:|
| Duben až prosinec 2024 | 873 | 27 |
| 2025 | 81 | 58 |
| Leden až listopad 2026 | 6 | 5 |

Z 90 zbývajících návrhů se v průběžné simulaci provedlo 32 nákupů. Další návrhy přicházely i během otevřené pozice. Nebyl žádný nedokončený prodej. Běžný účet USDC vykázal +23,04 USDC při společné objemově vážené ceně nákupů a prodejů. Kontrola s obráceným signálem na USDT ztratila 147,35 USDT. Filtr vznikl až po zjištění problému v pokusu 63. Výsledky na stejných měsících zůstávají vývojové.

[Plán 64](plan64.json) · [Dostupnost](reports/capacity64/coverage.csv) · [Všechny návrhy](reports/capacity64/events.csv) · [Výsledky](reports/capacity64/simulation.csv) · [Kontrola](reports/capacity64/audit.json)

## Pokus 65 · Ověření cen z jednotlivých obchodů

Pro všech 41 kombinací měny a dne po kontrole objemu jsme z veřejného archivu Binance načetli 18 751 540 obchodů za 239,20 MB v komprimované podobě. Zkontrolovali jsme oficiální kontrolní součty, posloupnost identifikátorů, čas a soulad počtů i objemů s původními minutovými daty. Uložili jsme minutové součty podle strany obchodu a přehled zdrojů. Opakování původní metody z těchto údajů potvrdilo shodu obchodů i účtů ve všech třech nákladových scénářích USDC.

Při nákupu jsme poté použili pouze objemově váženou cenu obchodů iniciovaných kupujícím a při prodeji cenu obchodů iniciovaných prodávajícím. Zůstaly původní limity množství, poplatky i modelový skluz. Pro dané obchody zatím v místním archivu chybí historická kniha objednávek. Přesnou dostupnou cenu ani pořadí příkazů proto neznáme.

| Průběžný účet od 2. 4. 2024 do 30. 11. 2026 | Obchodů | Ziskových | Čistý výsledek | Bez tří nejlepších dní | Max. propad |
|---|---:|---:|---:|---:|---:|
| Běžné náklady | 32 | 20 | +21,27 | −7,89 | 0,352 % |
| Prodleva tři minuty | 31 | 15 | +5,61 | −20,87 | 0,408 % |
| Nižší účast a vyšší skluz | 32 | 16 | +17,05 | −11,31 | 0,374 % |

Běžný výsledek tvoří +2,42 USDC v části roku 2024, −3,05 v roce 2025 a +21,90 za prvních jedenáct měsíců 2026. Poslední část zahrnuje jen pět obchodů. SOL ze 6. února 2026 přinesl 14,45 USDC. Při 5 000 výběrech 28denních bloků vychází orientační 95% interval celkového výsledku od −22,35 do +70,97 USDC. Výnosy se soustředí do několika dnů a neprokazují spolehlivou příležitost k dennímu obchodování.

[Plán 65](plan65.json) · [Archivní součty](reports/prints65/archives.csv) · [Účty](reports/prints65/simulation.csv) · [Obchody](reports/prints65/trades.csv) · [Intervaly](reports/prints65/intervals.csv)

### Opakování

Předpokladem jsou data a běhy 40 a 61. Skript prints65.py stahuje chybějící denní soubory z veřejného archivu Binance bez klíče.

```powershell
python shock62.py
python audit62.py
python earlier63.py
python audit63.py
python capacity64.py
python prints65.py
python replay65.py
python -m unittest test_shock62
```
