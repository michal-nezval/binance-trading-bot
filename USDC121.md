# Co přidala kniha objednávek a jednotlivé transakce?

**V několika vybraných dnech pomohla víc kniha objednávek. Přínos obou podrobných zdrojů pro dlouhodobý zisk zůstává nejistý.** Při přísnějším pravidle přinesla kniha v průměru 11,68 USDC navíc, z toho 8,07 USDC připadlo na jediný den. Zatím bych kvůli tomuto výsledku nekupoval další data.

## Srovnání stejných období a pravidel

Použili jsme kratší tréninkovou historii od 29. června 2025, stejných pět etap a stejný postup jako ve [studii 120](USDC120.md). Dvě původní varianty jsme zachovali a pro čtyři mezilehlé varianty natrénovali 20 modelů. Vstupy se dělí na tři skupiny.

- **Minutové svíčky** poskytují 32 původních indikátorů a dalších 30 údajů o ceně, objemech, aktivitě a nákupním tlaku za 1, 5, 15 a 60 minut. Mezi údaji jsou i objemy obchodů iniciovaných kupujícími.
- **Jednotlivé transakce** doplňují 21 údajů včetně počtu agresivních nákupů a prodejů, velikostí největších obchodů, koncentrace objemu a aktivity během posledních 5 a 30 sekund.
- **Kniha objednávek** přidává 24 údajů o rozpětí cen, množství nabízeném k nákupu a prodeji v prvních pěti úrovních a změnách během 5, 15 a 60 minut.

Model každých pět minut odhaduje pravděpodobnost růstu přes hranici nákladů v následujících čtyřech hodinách. Vstup vyžaduje odhad alespoň 60 % u čtyř měn z osmi. Přísnější varianta vyžaduje shodu všech sedmi kalibrací téhož modelu ze [studie 119](USDC119.md). Pro výběr měny se použije nejvyšší hodnocení. Vždy se drží nejvýše jedna pozice do plánovaného výstupu nebo do ochranného prodeje při poklesu o 3 %.

## Výsledky virtuálních účtů

Od listopadu 2025 do března 2026 žádná kombinace neotevřela obchod. Tabulka proto ukazuje období od 1. dubna do 19. prosince 2026. Účty začínaly s 10 000 USDC a limitem 125 USDC na nákup. Výsledky v USDC zahrnují poplatky i skluz. Počty dní, obchodů a poslední sloupec se týkají přísnějšího pravidla.

| Vstupy | Běžná kalibrace | Shoda kalibrací | Dny | Obchody | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|
| 32 základních | +8,25 | +3,91 | 4 | 10 | −8,80 |
| 32 a kniha | +10,70 | +8,92 | 5 | 12 | −8,04 |
| 62 z minutových svíček | +13,69 | +6,84 | 4 | 10 | −8,30 |
| 62 a jednotlivé obchody | +20,01 | +6,84 | 4 | 10 | −8,30 |
| 62 a kniha | +18,95 | +16,50 | 5 | 11 | +1,26 |
| Všech 107 | +17,67 | +20,53 | 6 | 14 | +2,33 |

Při přísnějším pravidle a běžném plnění byly časy i měny všech deseti pokynů u 62 a 83 vstupů stejné. Při zpoždění na tři minuty se jejich výsledky lišily (+5,10 a +7,11 USDC). U všech 107 vstupů vyšlo při zpoždění +14,87 USDC a při slabší likviditě +15,95 USDC. V kombinaci zpoždění a vynechání tří nejlepších dní už tato varianta v předchozí kontrole ztratila 2,33 USDC.

## Oddělení přínosu zdrojů

Přínos knihy počítáme jako průměr dvou rozdílů. Nejprve přidáme knihu k 62 vstupům z minut, potom ji přidáme k 83 vstupům včetně transakcí. Stejně postupujeme u samostatného přínosu transakcí. Příspěvky se sčítají na rozdíl výsledků modelů se 107 a 62 vstupy. Změny zahrnují vliv na výběr měny, čas vstupu i dostupnost účtu pro další obchod.

| Zdroj | Běžná kalibrace | Shoda kalibrací | 95% interval při shodě |
|---|---:|---:|---:|
| Kniha objednávek | +1,46 | +11,68 | −0,01 až +28,27 |
| Detail jednotlivých transakcí | +2,52 | +2,01 | −0,11 až +6,04 |

Intervaly z 5 000 výběrů 28denních bloků zahrnují nulu. U přísnějšího pravidla po odečtení největšího denního příspěvku vychází kniha na +3,61 USDC a transakce na +0,53 USDC. Po odečtení tří největších příspěvků jsou oba rozdíly záporné. Toto je kontrola součtů denních rozdílů, oddělená od opakované simulace účtu bez jeho tří nejlepších dní.

Při hodnocení všech předpovědí neměl žádný podrobný zdroj přesvědčivý příznivý vliv na Brierovu chybu v obou obdobích. Aktuální informace z knihy byla dostupná u 252 997 z 283 880 možností ve starší části a u 456 552 ze 494 440 v novější. U všech pokynů v základním scénáři byl údaj o rozpětí cen dostupný. Chybějící údaje v tréninku zůstaly označené jako chybějící.

## Co lze použít dál

Pro všech 992 dní delší historie jsme připravili dalších 30 vstupů z minutových dat. Na 539 společných dnech se přesně shodovalo všech 30 399 600 znovu vypočtených hodnot s podrobným archivem. Další porovnání delšího tréninku se 62 ukazateli tak může využít už uložená data. Měření přínosu knihy nadále vyžaduje nová pozorování mimo tuto opakovaně zkoumanou historii. Žádný účet jsme nezměnili.

## Reprodukce

Na místních datech po studii 120 postupně spustit ve virtuálním prostředí `sources121.py`, `minute121.py`, `score121.py` a `audit121.py`. Nezávislé načtení uložených modelů zopakovalo všech 3 113 280 nových předpovědí včetně kalibrace. Účty pro 32 a 107 vstupů přesně reprodukovaly předchozí výsledky. Plán obsahuje `plan121.json`, výsledky a kontrolní soubory jsou v `reports/sources121`. Testy spustí `python -m unittest test_sources121`.
