# Poznáme při prvním poklesu, že výprodej bude pokračovat?

**Model varoval před 10 z 19 pokračujících výprodejů.** Devět přehlédnutých případů přineslo při okamžitém nákupu celkem −52,02 USDC při stejně velkém limitu na každý vstup. Modelový účet za 993 dní skončil po nákladech na +33,38 USDC a po vynechání tří nejlepších dní na −3,96 USDC. Pravidlo účtu 105 zůstává stejné.

## Předem určený postup

Podle [plánu 133](plan133.json) předpovídáme, zda alespoň čtyři z osmi měn po prvním plošném poklesu o 2 % dosáhnou během příští hodiny plošného poklesu o 3 %. Každých pět minut měříme změnu za posledních 15 minut. Platí okno od 0.20 do 22.15 UTC a podmínky obratu ze [studie 132](USDC132.md). Předpověď se týká dalšího pohybu trhu. Nevyjadřuje pravděpodobnost zisku obchodu.

Trénink využívá pouze archiv USDT od 1. 1. 2022 do 30. 3. 2024. Dny 14. 2. a 24. 3. 2023 zůstávají vyřazené podle kontroly zdrojových dat. Ve 109 vhodných dnech se pokles prohloubil čtrnáctkrát. Logistický model využívá čtvrtý nejhlubší pokles za 15 a 10 minut, vývoj trhu v posledních pěti minutách a poslední minutě, vzdálenost od minim, převahu kupujících, změnu obratu a zbývající část hodinového okna. Jednoduchá kontrola zná jen čtvrtý nejhlubší pokles za 15 minut.

Když odhad přesáhne tréninkovou četnost 12,84 %, účet při 2% signálu vyčká. Vstoupí teprve při prvním 3% signálu do konce obchodního okna, i kdyby nastal za déle než hodinu. Bez něj zůstane v hotovosti. Při nižším odhadu nakoupí okamžitě. Při současném dosažení obou hranic všechny varianty nakupují stejně.

## Test USDC od 1. 4. 2024 do 19. 12. 2026

Ze 144 dní s plošným propadem nejméně o 2 % dosáhl trh ve 28 dnech rovnou 3 %. Ze zbývajících 116 dní model varoval 43krát, z toho desetkrát správně. Přesnost varování byla 23,3 %, zachyceno bylo 52,6 % případů pokračujícího výprodeje. Model zbytečně varoval 33krát vzhledem k hodinovému horizontu. V těchto dnech vynechal 17 ziskových okamžitých vstupů a čekání snížilo součet proti okamžitému nákupu o 10,82 USDC. U správných varování čekání pomohlo o 16,40 USDC. Jde o výpočet při shodném limitu 125 USDC.

| Odhad rizika | Brierovo skóre ↓ | AUC ↑ |
|---|---:|---:|
| Stálá četnost z tréninku | 0,1382 | 0,500 |
| Vzdálenost od hranice | 0,1387 | 0,513 |
| Všech osm ukazatelů | 0,1350 | 0,642 |

Přínos úplného modelu proti stálému odhadu činí 0,0032 bodu Brierova skóre. Orientační 95% interval při převzorkování 28denních bloků od −0,0175 do +0,0267 zahrnuje nulu. Postupné vynechání jednoho tréninkového dne změnilo alespoň jednou 11 ze 116 rozhodnutí. Žádné z devíti přehlédnutí se tím neopravilo.

## Výsledky účtů

Čisté součty v USDC při počátečních 10 000 USDC, pozici do 125 USDC a 1,25 % hotovosti. Stejné plnění, ochranný prodej při 3% poklesu a prodej po hodině jako ve studii 132. V každém dni nejvýše jeden pokus.

| Pravidlo | Běžně | Bez tří nejlepších dní | Prodleva 3 min | Nižší likvidita |
|---|---:|---:|---:|---:|
| Nákup při 2 % | +27,80 | −7,56 | −3,34 | −4,29 |
| Čekání vždy na 3 % | +77,41 | +38,65 | +19,75 | +53,71 |
| Model vzdálenosti | +29,51 | −7,82 | −2,12 | +4,24 |
| Úplný model | +33,38 | −3,96 | +3,14 | +3,88 |

Úplný model měl 62 ziskových obchodů ze 112, maximální propad účtu 0,340 %. V prvních 454 dnech zlepšil výsledek proti 2% hranici o 18,25 USDC, v dalších 539 dnech ho zhoršil o 12,67 USDC. Celkový rozdíl proti 3% pravidlu činí −44,02 USDC s orientačním intervalem od −118,00 do +19,34 USDC. Jde o dříve zkoumanou historii.

## Dodatečný rozbor prvních pěti minut

Ve všech devíti přehlédnutých případech se výprodej prohloubil během 5 až 25 minut a žádný ochranný prodej nenastal do první pětiminutové kontroly. Při prodeji po pěti minutách od signálu se standardní minutovou prodlevou by ztratily 12,39 USDC místo 52,02 USDC. V ostatních 64 případech bez varování by stejná změna snížila výsledek z +18,44 na −5,81 USDC. V součtu všech 73 návrhů bez varování by rychlý prodej zmírnil ztrátu z 33,58 na 18,20 USDC. Zpětně rozlišené skupiny nelze použít jako obchodní signál.

## Ověření

V projektovém prostředí postupně spustit `hazard133.py`, `score133.py`, `audit133.py` a `reaction133.py`. Kontrola ověřila přesnou reprodukci obou pevných pravidel, tréninkové cíle, předpovědi a 96 simulací účtu. Lokální [výsledky](reports/hazard133/result.json), [kontrola](reports/hazard133/audit.json) a [rychlý prodej](reports/hazard133/reaction.json).
