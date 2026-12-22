# Virtuální účet 160 · ověření modelu na nových signálech

[Průběžný stav](reports/forward160/stav.md) · [Rozhodnutí](reports/forward160/decisions.csv) · [Denní výsledky](reports/forward160/days.csv) · [Obchody](reports/forward160/trades.csv) · [Plán](plan160.json) · [Pevné vstupy](reports/forward160/frozen.json)

Měření začíná **22. prosince 2026 v 00.00 UTC**. První možné rozhodnutí vychází na 01.20 českého zimního času. Do té doby běží zkouška bez zápisu nákupních rozhodnutí. Program pouze simuluje. Nepoužívá přihlášení k Binance, API klíče ani obchodní pokyny.

## Co měříme

[Účet 105](USDC105.md) každých pět minut od 00.20 do 22.15 UTC hledá první společný pokles alespoň čtyř z osmi měn o 3 % za 15 minut. Po zaznamenání jeho návrhu čte účet 160 veřejné spotové svíčky osmi párů USDT. Výběr měny i simulovaný obchod zůstávají na USDC. Databáze 105 se otevírá jen ke čtení.

Model ze [studie 157](USDC157.md) využívá posledních 10 096 uzavřených minut na každém páru. Vlastní vyrovnávací paměť se obnovuje přibližně po 12 hodinách. Při signálu stačí doplnit chybějící minuty až do jeho okamžiku. Čas přijetí cen ověřujeme proti času Binance. Před začátkem simulované nákupní minuty ukládáme signál, úplný vstup, 14 odvozených hodnot, oba odhady a výsledek rozhodnutí. Opožděný záznam se nedoplňuje. Automatické přeučení je vypnuté.

Ve sloupci `probability_hour` je odhad šance na zisk při ochranném nebo hodinovém prodeji a směsi dvou prodlev z tréninku. Jeho kalibrace je nejistá. O přijetí rozhoduje kladné `value`, odhad čistého výnosu vzhledem k předchozímu poklesu. Skutečné simulované prodeje v měření používají samostatný [model 134](USDC134.md).

| Varianta | Kdy zkusí nákup |
|---|---|
| all | Při každém platném návrhu 105 |
| timely | Když se podařilo uložit včasné rozhodnutí, i při odmítnutí |
| filtered | Když model včas doporučil koupit |

Rozdíl mezi filtered a timely ukazuje účinek filtru na stejných příležitostech. Rozdíl mezi timely a all ukazuje dopad výpadků nového měření. Ukazatel zmeškaných rozhodnutí počítá pouze skutečně zaznamenané návrhy 105. Výpadky původního sběrače je třeba číst také v [jeho přehledu](reports/forward105/stav.md).

Každá varianta se měří při čtyřech podmínkách ze [studie 158](USDC158.md). Výchozí zůstatek je 10 000 USDC. Nákup má limit 2 000 USDC a 20 % hotovosti. Platí ochranný prodej při poklesu o 3 %, průběžné rozhodování po pěti minutách a uzavření nejpozději podle hodinového pravidla plus prodleva a doba plnění. Nové vstupy se po uzavření pozice zastaví při 2% propadu účtu nebo neprodaném zůstatku.

## Kdy se dozvíme výsledek

Vyúčtování nastane po zveřejnění a ověření denního archivu účtem 105. Poté zpětně simulujeme plnění a prodeje proti zaznamenaným transakcím. Měříme skutečné zpoždění při rozhodování o vstupu. Načasování prodeje v běžícím systému takto neověříme. Uloženou historii USDT zkontrolujeme proti jejímu otisku a zopakujeme předpověď. Automatické srovnání s pozdější verzí archivu USDT není součástí tohoto měření.

První ruční posouzení vyžaduje 30 úplných dní bez rozdílů na účtu 105, s včasným odhadem a kontrolním nákupem varianty all při běžných nákladech. Započtou se i odmítnuté příležitosti. Historicky šlo o vzácné signály. Hodnocení zahrne náklady, propad, společné dny, nejistotu, výpadky, zátěž a vynechání tří nejlepších dní. Historické obchody se nezapočtou.

## Provoz

Úloha Windows `BinancePaper-Michal-forward160` běží s běžnými právy po přihlášení uživatele. Během spánku nebo při vypnutém počítači nezaznamenává rozhodnutí. Čas aktualizace v přehledu kontrolujeme s tolerancí dvou minut. Vlastní data mají rozpočet 1 GB. Úloha respektuje společnou pauzu `data/paper-runtime/paused`.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\forward160_task.ps1 -Action status
.\.venv\Scripts\python.exe -E -s -m unittest test_forward160
.\.venv\Scripts\python.exe -E -s rehearse160.py
```

Pro samostatné pozastavení nebo obnovení slouží volby `-Action pause` a `-Action resume`. Zkouška na historii zopakovala 55 rozhodnutí, 36 přijetí a výsledky 12 variant účtu. Jednorázová zkouška načtení pěti nových minut pro osm párů zabrala 3,3 sekundy mezi kontrolami času Binance. Delší výpadky, větší načtení a vytížení serveru mohou prodlevu změnit.
