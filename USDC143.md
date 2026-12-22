# Nákup po hodinovém poklesu o 3 %

**Umožnit nákup po rychlém i pomalejším výprodeji zvýšilo počet nákupů z 54 na 161. Zisk 326,36 USDC se změnil na ztrátu 46,27 USDC.** Na 109 nových dnech přineslo 108 uskutečněných nákupů souhrnnou ztrátu 60,08 USDC. Větší škoda vznikla ve dnech, kdy dřívější návrh zablokoval pozdější výhodnější nákup. Nové pravidlo nebudeme používat v běžících účtech.

## Prodejní model a výběr nákupu

[Plán](plan143.json) zachovává pokles alespoň čtyř z osmi měn o 3 %. Každých pět minut kontrolujeme posledních 60 minut od 01.05 do 22.15 UTC. Porovnáváme s původním 15minutovým pravidlem od 00.20 UTC. Obě pravidla vyžadují u započítaných měn obrat v obou krajních pětiminutových úsecích a vyberou měnu s největším poklesem. Společný účet přijme první návrh dne, při souběhu má přednost rychlé pravidlo. Po jednom návrhu se další pokusy do konce dne přeskočí i při neprovedeném nákupu.

Pro hodinový pokles jsme natrénovali nový model prodeje stejnou metodou jako ve [studii 134](USDC134.md). Výchozí velikost propadu se počítá za 60 minut. Ukazatele ceny, objemu, převahy kupujících a vývoje ostatních měn po nákupu zachovaly kratší časová okna. Na USDT od 1. 1. 2022 do 30. 3. 2024 vzniklo 1 025 tréninkových případů v 649 dnech s 10 900 rozhodnutími. Zahrnují první plošné hodinové poklesy o 1, 2 a 3 %, shodné návrhy se počítají jen jednou. Odhad hodnoty dalšího držení jsme pro každou z pěti souvislých částí vytvořili na zbylých čtyřech. Model pro rychlé poklesy zůstává původní.

## Účty na historických transakcích USDC

Výchozí stav každého účtu 10 000 USDC. Na nákup nejvýše 500 USDC a 5 % hotovosti. Ochranný prodej při poklesu o 3 %, nejzazší rozhodnutí za hodinu. Nákup i prodej v běžném scénáři mají minutovou prodlevu, podíl do 1 % skutečného směrového objemu, poplatek 0,1 % a skluz 0,05 % na každé straně. Zátěž spojuje tříminutovou prodlevu s polovičním podílem na objemu a skluzem 0,15 %. Pravidla odpovídají [studii 135](USDC135.md).

Čisté výsledky v USDC od 1. 4. 2024 do 19. 12. 2026. Každé období začíná s původním kapitálem. Všechny sloupce kromě posledního uvádějí běžné podmínky.

| Signál a prodej | Nákupy za 993 dní | Starších 454 dní | Novějších 539 dní | Všech 993 dní | Bez tří nejlepších dní | V zátěži za 993 dní |
|---|---:|---:|---:|---:|---:|---:|
| 15 min, model | 54 | +229,55 | +96,81 | +326,36 | +191,12 | +109,18 |
| 60 min, model | 161 | −106,02 | +11,66 | −94,77 | −136,41 | −176,47 |
| První z obou, model | 161 | −90,37 | +44,42 | −46,27 | −109,85 | −150,49 |
| 60 min, prodej po hodině | 161 | −75,11 | +103,80 | +28,39 | −35,22 | −52,44 |
| První z obou, prodej po hodině | 161 | −123,18 | +172,72 | +48,56 | −57,68 | −18,68 |

Společný účet s naučeným prodejem dosáhl před náklady +104,25 USDC. Poplatky vyšly na 100,34 a skluz na 50,17 USDC. Maximální propad účtu činil 1,07 %. U rychlé varianty činil 0,16 %. Rozdíl mezi společným a rychlým účtem dosáhl −372,63 USDC. Orientační 95% interval rozdílu při párovém převzorkování 28denních bloků vyšel od −658,90 do −144,74 USDC. Testovaná data jsme už používali v dalších studiích.

## Vliv jediného pokusu denně

| Typ dne podle skutečného pořadí signálů | Dny | Rozdíl proti samotnému rychlému pravidlu |
|---|---:|---:|
| Jen hodinový signál | 109 | −60,08 USDC |
| Hodinový signál předběhl rychlý | 18 | −311,66 USDC |
| Rychlý signál zůstal první, změnil se dostupný rozpočet | 37 | −0,88 USDC |

V 17 z 18 případů dřívější návrh dopadl hůře. Největší rozdíl vznikl 5. srpna 2024 na ETH. Nákup podle signálu v 01.05 UTC ztratil 39,25 USDC, zatímco samostatný účet podle signálu v 01.10 vydělal 55,16 USDC. V deseti případech přišel pozdější signál až po více než hodině. Součet rozdílů na těchto dnech je −107,82 USDC. Přínos povolení dalšího nákupu vyžaduje samostatnou simulaci včetně kontroly skutečného dokončení předchozího prodeje.

## Kontrola

Doplněno 21 chybějících denních archivů z veřejných dat Binance. Ověřeno 50 128 615 transakcí, 216 simulací a 17 498 provedených obchodů včetně opakování. Původní rychlé účty odpovídají výsledkům studie 135. V projektovém prostředí postupně spustit `train143.py`, `signals143.py`, `archives143.py`, `score143.py` a `audit143.py`.

[Trénink](reports/hour143/fit.json) · [Výsledky](reports/hour143/result.json) · [Dny s dřívějším nákupem](reports/hour143/collisions.csv) · [Kontrola](reports/hour143/audit.json)
