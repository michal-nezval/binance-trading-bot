# Kdy má smysl čekat na plošný propad?

**Plošný pokles o 2 % přinesl 27,80 USDC za 993 dní. Při tříminutové prodlevě ztratil 3,34 USDC.** Podmínky [plánu 132](plan132.json) nesplnil. Pravidlo účtu 105 zůstává stejné.

## Stejné podmínky, různý rozsah výprodeje

Od 1. 4. 2024 do 19. 12. 2026 jsme každých pět minut od 0.20 do 22.15 UTC kontrolovali posledních 15 minut na osmi párech USDC. Každý účet mohl zadat jeden nákup denně při prvním splnění pravidla. Vybrali jsme nejvíce zasaženou měnu s kladným obratem v obou krajních pětiminutových úsecích. Stejná podmínka obratu platí pro každou započtenou měnu.

Mírnější podmínka vyžaduje, aby alespoň čtyři měny ztratily nejméně 1 % a alespoň jedna z nich dosáhla hlubší hranice 2 nebo 3 %. Plošná varianta vyžaduje dosažení hlubší hranice alespoň u čtyř měn. Všechny účty začaly s 10 000 USDC. Nákup nejvýše za 125 USDC a 1,25 % hotovosti. Ochranný prodej při poklesu o 3 % nebo výstup hodinu od signálu. Prodleva, účast na objemu, poplatky i skluz jsou stejné jako ve [studii 104](USDC104.md).

| Podmínka | Provedené nákupy | Starších 454 dní | Novějších 539 dní | Celých 993 dní | Bez 3 nejlepších dní | Prodleva 3 min | Nižší likvidita |
|---|---:|---:|---:|---:|---:|---:|---:|
| Alespoň jedna o 2 %, čtyři o 1 % | 294 | −36,45 | −19,52 | −55,94 | −95,36 | −61,11 | −108,14 |
| Alespoň čtyři o 2 % | 142 | −2,34 | +30,13 | +27,80 | −7,56 | −3,34 | −4,29 |
| Alespoň jedna o 3 %, čtyři o 1 % | 123 | −58,71 | +34,24 | −24,62 | −57,40 | −41,46 | −61,03 |
| Alespoň čtyři o 3 % | 54 | +48,47 | +28,93 | +77,41 | +38,65 | +19,75 | +53,71 |

Čisté součty v USDC po nákladech. Počet nákupů i vynechání tří dní se vztahují k běžnému provedení. Každé období má vlastní počáteční kapitál. V běžném scénáři bylo z 142 plošných 2% obchodů 73 ziskových. Maximální propad účtu byl 0,425 %. Hrubý zisk 72,50 USDC snížily poplatky 29,80 a skluz 14,90 USDC. Bez 10. října 2025 vyšlo +28,44 USDC při novém přehrání účtu.

Při převzorkování celých dní v 28denních blocích vyšel orientační 95% interval čistého výsledku plošné 2% varianty od −54,94 do +110,90 USDC. Rozdíl proti mírnější podmínce činí +83,74 USDC s intervalem od −3,82 do +169,28. U 3% hranice je rozdíl +102,03 USDC s intervalem od +10,25 do +218,11, ale jen v novější části činí −5,31 USDC. Výhoda se mezi obdobími mění. Intervaly neberou v úvahu počet dřívějších experimentů.

## Co způsobilo rozdíl

V dodatečném rozboru jednotlivých návrhů jsme použili stejný rozpočet 125 USDC, bez vlivu dřívějších zisků na limit. Pozdější události používáme pouze k rozboru.

- Při porovnání obou plošných pravidel nastal ve 28 dnech nákup současně. V 89 dnech by přísnější podmínka nákup vynechala a přišla tím o 30,48 USDC.
- Ve 27 dnech nastal plošný 3% signál až po 2% signálu. Časnější nákupy ztratily 52,16 USDC, pozdější vydělaly 27,93 USDC. Rozdíl +80,09 USDC vysvětluje výhodu přísnější varianty.
- V 19 z těchto dní nastal druhý signál do hodiny. V 16 případech dopadl lépe a celkový rozdíl byl +86,20 USDC. Z toho +68,56 USDC připadá na 11 dní, kdy se změnila i měna. U osmi případů s odstupem přes hodinu vyšel rozdíl −6,12 USDC. Z výsledku nelze přímo vyvodit, že stačí odložit nákup téže měny.
- V [experimentu 131](USDC131.md) skončil model s 11 ukazateli v části roku 2026 ztrátou 28,07 USDC. Jeho 13 nákupů před pozdějším prvním plošným 3% poklesem dne ztratilo 26,66 USDC. Šest nákupů při tomto signálu vydělalo 20,71 USDC. Deset následných nákupů ztratilo 3,06 USDC a 127 nákupů v ostatních dnech ztratilo 19,06 USDC. Přítomnost pozdějšího signálu v době nákupu neznáme.

Další otázkou je, zda se dá při prvním výprodeji odhadnout riziko následného prohloubení poklesu v příští hodině. Je třeba hodnotit i cenu vynechaných ziskových nákupů.

## Reprodukce

Spustit v pořadí `breadth132.py`, `archives132.py`, `tape132.py`, `score132.py`, `audit132.py` a `timing132.py`. Pro starší část bylo potřeba 206 denních archivů, z toho 55 nově stažených. Ověřeno 43 537 859 transakcí. Druhý přepočet potvrdil 623 rozhodnutí všech čtyř pravidel včetně společných okamžiků a 96 simulací. Výsledky kontroly plošného 3% pravidla se shodují se studií 104. Lokální [výsledky](reports/breadth132/result.json), [kontrola](reports/breadth132/audit.json) a [rozbor načasování](reports/breadth132/timing.json).
