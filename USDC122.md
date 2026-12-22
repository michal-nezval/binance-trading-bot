# Pomohlo dalších 453 dní tréninku?

**Delší historie u 62 ukazatelů nepřinesla přesvědčivé zlepšení zisku.** Od dubna do 19. prosince 2026 přibylo deset obchodů, ale čistý zisk klesl z 6,84 na 2,76 USDC. Rozdíl −4,08 USDC má při opakovaném výběru celých 28denních bloků široký 95% interval od −18,11 do +5,99. Zatím nelze určit, která délka tréninku je lepší.

## Co jsme porovnali

Podle [plánu 122](plan122.json) jsme posunuli počátek tréninku z 29. června 2025 na 2. dubna 2024. Zachovali jsme 62 ukazatelů z minutových svíček, nastavení modelu i rozhodovací pravidlo [studie 121](USDC121.md). Každý z devíti modelů využívá pouze data před začátkem svého testovacího období. Mezi tréninkem, 60 dny kalibrace a testem je vždy jeden volný den. Nejnovější model se učil na 1 598 000 příkladech. Sousední příklady se časově překrývají.

Každých pět minut od 0.00 do 19.30 UTC odhadujeme pravděpodobnost, že růst ceny za čtyři hodiny pokryje běžné náklady. Skutečný výsledek simulovaného obchodu ovlivní i objem dostupný při nákupu a prodeji a dřívější prodej při poklesu o 3 %. Přísná varianta vyžaduje odhad alespoň 60 % u čtyř z osmi měn ve všech sedmi kalibracích. Bot vybere jedinou měnu s nejvyšším minimálním odhadem. Účet začíná s 10 000 USDC a na jednu pozici vyhradí maximálně 125 USDC. Všechny výsledky jsou po poplatcích a skluzu.

## Srovnání na společných dnech

Od listopadu 2025 do března 2026 žádná z přísných variant neobchodovala. Delší trénink snížil průměrnou kvadratickou chybu pravděpodobností z 0,22561 na 0,22357. Od dubna se chyba změnila z 0,22292 na 0,22285 a interval rozdílu zahrnoval nulu.

Výsledky za 1. duben až 19. prosinec 2026 v USDC při přísném pravidle, vždy se samostatnou simulací po vyřazení tří nejlepších dní každého účtu.

| Model | Dny s obchodem | Obchody | Ziskové | Čistý výsledek | Bez 3 dní | Prodleva 3 min | Horší likvidita a skluz |
|---|---:|---:|---:|---:|---:|---:|---:|
| 62, delší historie | 6 | 20 | 9 | +2,76 | −10,33 | −3,21 | −1,17 |
| 62, kratší historie | 4 | 10 | 5 | +6,84 | −8,30 | +5,10 | +5,46 |
| 32, delší historie | 6 | 18 | 9 | +2,01 | −11,78 | +6,52 | −2,61 |
| 107 včetně knihy a transakcí, kratší historie | 6 | 14 | 8 | +20,53 | +2,33 | +14,87 | +15,95 |

U modelu se 107 vstupy připadá 11,00 USDC na 3. prosinec. Jen v jednom z jeho šesti obchodních dní obchodovala také [jednoduchá varianta po propadu](USDC104.md). Jde o shodu podle dne UTC. Tak malý počet dní nestačí k závěru o vzájemné nezávislosti strategií.

## Další období s ověřeným plněním

| Samostatný účet s delším tréninkem a 62 vstupy | Aktivní dny | Obchody | Čistý výsledek | Bez 3 dní | Prodleva 3 min | Horší likvidita a skluz |
|---|---:|---:|---:|---:|---:|---:|
| 1. 10. 2024 až 28. 6. 2025, přísný | 11 | 27 | +4,77 | −12,15 | +10,08 | +14,04 |
| Stejné období, běžná kalibrace | 15 | 37 | +13,86 | −6,44 | +19,00 | +3,67 |
| 29. 6. 2025 až 19. 12. 2026, přísný | 8 | 26 | +5,98 | −8,32 | −1,31 | −0,14 |
| Stejné období, běžná kalibrace | 14 | 34 | +9,17 | −11,36 | −2,57 | +3,29 |

Starší období bylo v plánu určeno pro kontrolu pohybu cen. Následně jsme doplnili simulaci plnění pro všechny vybrané měny a dny. Ověřili jsme 26 262 392 jednotlivých transakcí v 65 denních archivech, z toho 11 nově stažených. Účty z obou období začínají zvlášť. Posledních 539 dní zahrnuje i 125 dní před začátkem srovnání s kratším tréninkem a celé období první tabulky.

Na 539 dnech přineslo 26 obchodů před náklady 13,94 USDC. Poplatky činily 5,31 a skluz 2,65 USDC. Sedm nákupů se vyplnilo částečně. Čistý výnos byl 0,060 % za celé období, maximální propad 0,157 %. Odhadovaný 95% interval výsledku proti hotovosti je −2,92 až +17,49 USDC. Historii opakovaně používáme při vývoji a intervaly nezohledňují výběr z mnoha pokusů.

**Rozhodnutí** — Model nesplnil podmínky pro nasazení. Přísná varianta měla méně než požadovaných 30 aktivních dní a ztrácí při zpoždění i po vynechání nejlepších dní. Pro další test má smysl oddělit kvalitu výběru měny od rozhodnutí, zda už drženou pozici prodat. Na stejných vstupech pak půjde vyčíslit přínos průběžného prodeje vůči současnému čtyřhodinovému výstupu.

## Kontrola výsledků

Postupně spustit v projektovém prostředí s LightGBM skripty `long122.py`, `archives122.py`, `old122.py`, `score122.py` a `audit122.py` nad ověřenými daty předchozích studií. Znovu jsme vypočítali všech 1 522 800 předpovědí včetně kalibrací a porovnali 156 sad účetních záznamů s denními výsledky. Jednotlivé varianty zahrnují opakované simulace stejných dní.

[Trénink](reports/long122/fit.json) · [Starší období](reports/long122/old.json) · [Výsledky a intervaly](reports/long122/result.json) · [Obchody](reports/long122/orders.csv) · [Kontroly](reports/long122/audit.json)
