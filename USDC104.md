# Zotavení po prudkém poklesu trhu

21. prosince 2026 · Binance Spot USDC · 1. dubna 2024 až 19. prosince 2026 · pouze simulace

**Okamžitý nákup po propadu vydělal 77,41 USDC na virtuálním účtu s 10 000 USDC.** Po vynechání tří nejlepších dní zůstal zisk 38,65 USDC. Když jsme navíc posunuli plnění na třetí minutu, tato varianta ztratila 4,07 USDC. Podmínky pro nasazení nesplnila.

## Jak vzniklo pravidlo

Po zjištění, že celý zisk [pokusu 102](USDC102.md) závisel na 10. říjnu 2025, jsme ověřili opakování podobných propadů. Každých pět minut od 00.20 do 22.15 UTC hledáme první případ v daném dni, kdy alespoň čtyři z osmi měn klesly za 15 minut nejméně o 3 %. V obou krajních pětiminutových úsecích musí mít příslušná měna kladný obrat. K nákupu se nabídne měna s největším propadem, nejvýše jednou za den.

[Plán 103](plan103.json) jako hlavní variantu určil čekání až 15 minut na růst vybrané měny a nejméně pěti měn z osmi o více než náklady na celý obchod během pěti minut. Tato varianta ztratila na kombinovaném účtu 31,59 USDC. Lepší výsledek měla kontrolní varianta s nákupem po prvním signálu. [Pokus 104](plan104.json) ji prověřil i na jednotlivých transakcích před 29. červnem 2025. Období jsme již použili pro vývoj jiných strategií. Výběr úspěšnější kontroly po testu zvyšuje riziko náhodného výsledku.

## Výsledky okamžitého nákupu v USDC

| Období | Obchody při běžném plnění | Čistý výsledek | Bez 3 nejlepších dní | Zpoždění 3 min | Zpoždění 3 min bez 3 nejlepších dní |
|---|---:|---:|---:|---:|---:|
| 1. 4. 2024 až 28. 6. 2025 | 34 | +48,47 | +18,64 | +19,10 | +0,24 |
| 29. 6. 2025 až 19. 12. 2026 | 20 | +28,93 | +3,30 | +0,62 | −15,90 |
| Souvislý účet přes 993 dní | 54 | +77,41 | +38,65 | +19,75 | −4,07 |

Každý řádek je samostatné přehrání. Tři nejvýnosnější dny se vybírají zvlášť pro každý účet a způsob plnění. Při nižší likviditě a vyšším skluzu vydělal souvislý účet 53,71 USDC a bez tří nejlepších dní 16,73 USDC. Na 10. října 2025 připadla ztráta 8,78 USDC. Při úplném vynechání tohoto dne vyšlo +86,19 USDC.

Z 55 pokusů bylo 54 plnění, z toho 11 částečných. Ziskových bylo 37. Hrubý výsledek +95,58 USDC, poplatky 12,12 a skluz 6,06 USDC. Největší propad hodnoty účtu z minutového ocenění činil 0,142 %. Orientační 95% interval čistého výsledku při převzorkování 28denních bloků vyšel +32,13 až +131,36 USDC při běžném plnění a −30,95 až +66,50 USDC při zpoždění tři minuty. Tyto intervaly nezohledňují předchozí hledání strategií.

## Plnění a ověření

Na nákup je vyhrazeno nejvýše 125 USDC a 1,25 % hotovosti. Běžně využíváme nejvýše 1 % jednotlivých nákupních transakcí v minutě začínající jednu minutu po signálu. Po hodině od rozhodnutí nebo při prvním poklesu uzavřené minuty o 3 % pod vstupní cenu se se stejnou prodlevou prodává proti jednotlivým prodejním transakcím. Poplatek činí 0,1 % a skluz 0,05 % na každé straně. Při horším plnění se podíl sníží na 0,5 % a skluz zvýší na 0,15 %. Historické transakce nezaručují skutečně dosažitelné ceny.

Pro starší události na USDC jsme znovu použili 14 denních archivů a doplnili 21 z [veřejného archivu Binance](https://github.com/binance/binance-public-data). U všech 35 souborů jsme zkontrolovali kontrolní součty, pořadí transakcí, časy, ceny a objemy vůči minutovým svíčkám. Pro data před rokem 2025 zohledňujeme odlišnou časovou jednotku. Celkem šlo o 8 433 566 starších transakcí. Druhý postup prošel jednotlivé transakce a ověřil 1 527 plnění v 48 přehráních týchž 55 událostí.

Starší kontrola USDT od ledna 2022 do června 2025 na minutových průměrech vykázala +59,30 USDT a bez tří nejlepších dní +8,63 USDT, při delším zpoždění bez tří nejlepších dní −13,99 USDT. Období se částečně překrývá s USDC. Výsledky obou trhů nesčítáme.

[První srovnání](reports/shocks103/result.json) · [Přesné přehrání](reports/shocks104/result.json) · [Obchody](reports/shocks104/trades.csv) · [Ověření](reports/shocks104/audit.json)
