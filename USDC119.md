# Proč se 60% signály objevily až v říjnu 2026?

**Rozhodující byla změna přepočtu skóre na pravděpodobnost.** Ve čtyřech starších etapách by bylo nutné původní skóre nejméně 0,80 až 0,83. V poslední etapě stačilo 0,531. Silné skóre samotného modelu se objevovalo i dříve.

## Kontrola přepočtu

Každý z pěti klasifikátorů [studie 116](USDC116.md) má vlastní kalibraci z dalších 60 dní po tréninku. Kalibrace přepočítává surový výstup modelu podle skutečných četností na tehdy dostupných datech. Přepočet je pro všech osm měn společný a rostoucí. Ovlivňuje průchod hranicí, pořadí měn zachovává.

Z uložených modelů jsme obnovili původní skóre a znovu spočítali všech pět kalibrací. Ověřili jsme shodu se všemi 778 320 uloženými pravděpodobnostmi. Ke vstupu musí v témže okamžiku splnit hranici alespoň čtyři měny.

| Etapa | Surové skóre odpovídající 60 % | Dny se skóre alespoň 0,60 | Dny po kalibraci |
|---|---:|---:|---:|
| Listopad a prosinec 2025 | 0,832 | 5 | 0 |
| Leden až březen 2026 | 0,801 | 3 | 0 |
| Duben až červen 2026 | 0,805 | 1 | 0 |
| Červenec až září 2026 | 0,823 | 0 | 0 |
| Říjen až 19. prosinec 2026 | 0,531 | 0 | 7 |

Pro ilustraci by při použití samotného posledního číselného prahu 0,531 nastaly signály i v prvních čtyřech obdobích, postupně ve 41, 23, 6 a 4 dnech. Tento práh jsme tehdy nemohli znát. Do žádné simulace starších obchodů nevstoupil. Jednotlivé modely navíc nemusejí mít stejnou stupnici.

## Co by skutečně provedl virtuální účet

V každé etapě jsme šestkrát zopakovali kalibraci. Pokaždé jsme odstranili jiný souvislý desetidenní úsek kalibračních dat. Třetí varianta vyžaduje, aby všechny tyto přepočty i původní kalibrace podpořily tentýž signál. Jde o kontrolu citlivosti jednoho modelu. Výsledky nejsou sedmi nezávislými potvrzeními.

| Metoda | Listopad 2025 až březen 2026 | Duben až 19. prosinec 2026 | Obchody v novější části |
|---|---:|---:|---:|
| Surové skóre alespoň 0,60 | −12,45 USDC | +4,32 USDC | 1 |
| Původní kalibrace | 0,00 USDC | +17,67 USDC | 16 |
| Shoda všech přepočtů | 0,00 USDC | +20,53 USDC | 14 |

Při běžném plnění se u staršího účtu bez kalibrace podařily jen 2 z 11 nákupů. V novější části prošlo kontrolou shody šest dní, osm ze čtrnácti obchodů bylo ziskových. Po vynechání tří nejlepších dní zůstalo +2,33 USDC při běžném plnění, +1,49 USDC při slabší likviditě a −2,33 USDC při tříminutovém zpoždění. Všechny výsledky jsou čisté po nákladech na samostatných účtech s počáteční hodnotou 10 000 USDC.

Šest dní je pod požadovaným minimem 30 aktivních dní. Výsledky pocházejí z opakovaně použitého vývojového období. Původní simulace [studie 118](USDC118.md) se shoduje v obou obdobích i po vynechání tří nejlepších dní. Žádné pravidlo z tohoto rozboru nepřenášíme do běžících účtů.

## Příprava delší historie

Z 993 dní minutových dat USDC jsme vytvořili 1 864 960 příkladů pro osm měn od 2. dubna 2024 do 19. prosince 2026. První den slouží k výpočtu předchozích 24 hodin. Pro každý z 992 rozhodovacích dní máme 235 okamžiků a 32 společných ukazatelů. Soubor zabírá 284 MB. Neobsahuje odhady chybějících knih objednávek.

V období překryvu se minutové ceny a počty obchodů shodují přesně. U objemů se mohou nepatrně lišit minutové součty burzy a součty jednotlivých obchodů. Použili jsme toleranci původního auditu 92 a ve společné části zachovali hodnoty z obchodů. Poté se u všech 1 013 320 společných příkladů přesně shodovalo 32 ukazatelů i všechny tři cílové údaje studie 116.

Starší část přidává 851 640 příkladů. V obou krajních minutách čtyřhodinového intervalu jsou skutečné obchody u 84,4 % starších případů oproti 97,5 % novějších. V prázdné minutě používá cenový cíl poslední známou cenu. V 16,5 % starších případů by simulace nákup vůbec nevyplnila. Tyto případy nelze z výběru předem odstranit podle budoucí dostupnosti. Delší soubor je připravený pro samostatné porovnání tréninku se staršími daty a bez nich.

## Reprodukce

Na místních datech spustit ve virtuálním prostředí postupně `mapping119.py`, `score119.py` a pro přípravu delší historie `history119.py`. Plán pro kalibraci je v `plan119.json`, výsledky v `reports/mapping119`. Testy spustí `python -m unittest test_mapping119`.
