# Jak ověřit další zlepšení bota

Návrh z 19. prosince 2026 pro virtuální obchodování. Pravidla běžících účtů zůstávají beze změny. Výchozím bodem je účet 20. Účet 11 slouží ke srovnání stejné základní strategie bez pravidelných doplňkových nákupů.

## Co znamená 75 % ziskových týdnů

Od ledna 2022 do listopadu 2026 vyšlo při běžném simulovaném plnění 192 ziskových týdnů z 256. Medián týdenního výnosu odpovídá přibližně 0,43 USDT na každých 10 000 USDT na začátku týdne. Jen 47 týdnů dosáhlo alespoň 0,1 %. Hranice 0,1 % zde pomáhá rozlišit velikost výsledků.

| Obchody v celém týdnu UTC | Týdnů | V plusu | Alespoň +0,1 % | Součet čistého výsledku v USDT |
|---|---:|---:|---:|---:|
| Jen doplňkové | 179 | 143 | 0 | −42,29 |
| Jen hlavní | 35 | 25 | 24 | +10 189,55 |
| Oba typy | 42 | 24 | 23 | +2 376,14 |

Zdroj tvoří [celé týdny](reports/daily/weekly/session/weeks.csv) s výběrem `normal,full,0,close`. Součty jsou v proměnlivé velikosti účtu. Neúplný začátek a konec období jsou vynechány. Deset týdnů s nejvyšším ziskem v USDT přineslo 10 492,39 USDT z celkových 12 523,41 USDT. Jde o rozklad minulosti. Při vynechání jednotlivých týdnů by se změnil i další vývoj účtu.

## 1. Porovnat doplňkový nákup s ponecháním hotovosti

Při každém skutečně pozorovaném doplňkovém signálu účtu 20 zaznamenat druhou možnost, ve které peníze zůstanou v USDT. V první fázi sledovat u konkrétního obchodu čistý výsledek, poplatky, skluz a případné omezení pozdějšího hlavního vstupu. Pro dlouhodobý dopad porovnat účty 11 a 20 od společného začátku celého týdne, v procentech ze zůstatku každého účtu. Zahrnout týdny bez obchodů a zvlášť uvést výpadky. Vynechání nákupu mění další termíny a případné omezení velikosti po ztrátě.

Za celé období přineslo [253 doplňkových nákupů](reports/daily/weekly/session/execution/summary.csv) před náklady 90,21 USDT. Modelované poplatky činily 95,99 USDT a skluz 47,99 USDT. Čistý výsledek činil −53,76 USDT včetně doplňků ve smíšených týdnech. Při stejných cenách a množstvích by ani odstranění veškerého skluzu nestačilo. Proto má přednost kvalita vstupu před další úpravou rychlosti nákupu.

## 2. Změřit, jestli se po prodejích obnovuje poptávka

U stejného kandidáta sledovat v posledních třech minutových snímcích před plánovaným vstupem objem nabídek kupujících v pásmu 0,10 % od středové ceny. Za známku návratu poptávky předem označit růst této hloubky v obou intervalech při neklesající nejlepší nákupní ceně. Pro kontrolu sledovat i vývoj zbytku koše. Minutové snímky neprozradí, zda se doplnily konkrétní objednávky.

Vedle skutečného virtuálního vstupu hodnotit stejný signál s tímto filtrem. Použít stejný okamžik provedení, prodejní pravidla i náklady. U odmítnutého nákupu započítat nulový výnos hotovosti a vyčíslit ušlý zisk či ušetřenou ztrátu. Chybějící nebo zastaralý snímek označit jako nevyhodnotitelný. Při vývoji lze měřit i ostatní čtvrthodiny, ale vést je odděleně od skutečných obchodních signálů.

## 3. Zjistit, kdy má smysl čekat na odraz

Ze [záznamů účtu 20](reports/daily/weekly/session/trades.csv) vycházejí u doplňkových obchodů následující částky po nákladech.

| Důvod výstupu | Počet | Čistý výsledek v USDT |
|---|---:|---:|
| Dosažení cíle | 210 | +145,87 |
| Vypršení času | 40 | −150,92 |
| Stop-loss | 2 | −43,75 |
| Uvolnění peněz pro hlavní signál | 1 | −4,97 |

Důvod výstupu známe až zpětně. U všech stále otevřených doplňkových pozic proto po první hodině porovnat pokračování s postupným prodejem z příští dostupné knihy. Rozdělit je podle toho, zda by aktuální nabídky po všech nákladech umožnily prodat alespoň za pořizovací cenu. Zahrnout i pozice, které se později zotavily. Původní stop-loss má přednost. Tento test se liší od dříve vyzkoušeného čekání 6 až 18 hodin na první záporný minutový závěr.

## 4. Řídit společné riziko dvou měn

U 112 hlavních nákupů dvou měn v 00.16 UTC skončily obě pozice ve ztrátě 31krát a obě v zisku 46krát. Plošné omezení dvojic může snížit i přínos silných dní. Před nákupem spočítat, kolik by obě plánované pozice dohromady ztratily v každé hodině předchozích sedmi dní. Pokud nejhorší z těchto ztrát překročí předem zvolenou část účtu, zkusit poměrně zmenšit obě pozice. Dopad porovnat s původním účtem i s prostým plošným snížením o stejnou průměrnou částku.

## Jak rozhodnout

Výsledky sledovat po celých týdnech ve stejném období pro obě porovnávané možnosti. Vedle čistého výnosu vyčíslit maximální propad, medián týdne, nejhorší týden, podíl týdnů s nákupem a mezery přes 168 hodin. Zvlášť ukázat týdny s výpadkem a změnu po odečtení tří nejlepších týdenních rozdílů. Více účtů se stejným signálem nepředstavuje více nezávislých pokusů. Po prvních obchodech ověřit správnost provedení. Ke změně strategie potřebujeme opakovaný přínos na nových datech i při horších nákladech.
