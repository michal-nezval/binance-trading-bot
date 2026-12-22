# Hodinové obchody na osmi měnách po pěti minutách

**Hlavní simulovaný účet ztratil 191,76 USDC a 18. 12. 2025 přestal nakupovat.** Poplatky a skluz ukrojily 173,73 USDC. Samotné obchody před náklady skončily na −18,04 USDC. Ani jejich bezplatné provedení při stejných cenách a objemech by zisk nezajistilo. [Podmínky studie](plan151.json) nesplněny. Virtuální účty se nemění.

## Jak se modely učily

Od 29. 6. 2025 do 19. 12. 2026 jsme každých pět minut od 00.20 do 22.15 UTC vyhodnotili osm spotových párů USDC. Pro každou z 1 138 368 kombinací jsme na jednotlivých transakcích odhadli provedení nákupu do 500 USDC. Pro 51 322 případů se nákup vůbec neprovedl. Při 26 prodejích zůstal do půlnoci neprodaný zůstatek, který má nulovou konečnou hodnotu. Zahrnuli jsme i tyto případy.

V pěti etapách jsme vždy použili jen předcházející dny. Vedle tréninku je pro zpřesnění pravděpodobnosti vyhrazeno 45 dní s jedním vynechaným dnem na každé straně. Od 1. 11. 2025 do 19. 12. 2026 zbývá na test 414 dní a 874 368 předpovědí. Historii již známe z předchozích studií.

V každé etapě vznikly čtyři modely LightGBM se stejnými 107 vstupy. Zahrnují vývoj cen, technické indikátory, volatilitu, obrat, aktivní nákupy a prodeje, krátkodobý vývoj BTC a dostupná data z knihy objednávek. Při výpadku zůstávají údaje z knihy nevyplněné.

- Hlavní postup odděleně předpovídá využitelný podíl z 500 USDC a hrubý výnos z nakoupené části. Při učení se hrubý výnos přepočítá na jednotku předchozí volatility a váží velikostí provedeného nákupu. Modely společně odhadnou čistý výsledek po nákladech.
- Kontrolní postup předpovídá rovnou čistý výsledek celého pokynu.
- Čtvrtý model udává pravděpodobnost kladného čistého výsledku. Ziskovost neprovedeného pokynu se počítá jako nulová. Výběr obchodů řídí odhad čistého zisku.

## Simulace účtů

Při volném účtu se koupí měna s nejvyšším kladným odhadem. Počáteční vklad 10 000 USDC, limit 500 USDC a nejvýše 5 % hotovosti. Nákup začíná po minutě a trvá nejvýše minutu. Rozhodnutí o prodeji přichází hodinu od signálu nebo dříve, pokud uzavřená minuta ukáže pokles nejméně o 3 % od nákupní ceny. Prodej začíná po další minutě a může se plnit déle. Další nákup lze zvážit až po dokončení prodeje. Po poklesu účtu o 2 % od maxima se nové vstupy zastaví. Ochrana sleduje i hodnotu otevřené pozice.

| Postup | Provedené nákupy | Hrubě | Poplatky | Skluz | Čistě | Největší propad |
|---|---:|---:|---:|---:|---:|---:|
| Oddělený odhad objemu a výnosu | 166 | −18,04 | 115,82 | 57,91 | −191,76 | 2,01 % |
| Přímý odhad čistého zisku | 291 | +89,61 | 159,30 | 79,65 | −149,33 | 2,09 % |
| Dosavadní plošný propad 3 % a naučený prodej | 15 | +74,45 | 12,10 | 6,05 | +56,31 | 0,15 % |

Částky v USDC jsou zaokrouhlené jednotlivě. Poslední řádek slouží pro kontext na stejných 414 dnech, má jiné vstupy i prodeje. Oba nové účty přestaly po dosažení limitu nakupovat, přímý odhad 30. 1. 2026. Hlavní účet obchodoval ve 37 dnech, 79 obchodů vydělalo a 77 nákupů bylo částečných. Po vyřazení tří nejsilnějších dní a novém přehrání skončil na −207,07 USDC. Při tříminutové prodlevě vyšel na −166,59 USDC a při polovičním využitelném objemu a trojnásobném skluzu na −201,45 USDC. Ochrana se aktivovala i v těchto případech. V běžné simulaci platí poplatek 0,1 %, skluz 0,05 % na každé straně a využití do 1 % skutečného objemu na příslušné straně.

## Kde se předpovědi mýlí

Po celém testovacím období včetně doby po zastavení účtů lze posoudit jednotlivé předpovědi. Tyto situace se překrývají, takže jejich výnosy nelze sčítat jako výsledek účtu.

- Model v průměru očekával vyplnění 29,64 % limitu. Simulace dosáhla 29,16 %.
- U 7 377 alternativ s předpovědí kladného zisku vyšel průměrný odhad +0,86 USDC a skutečný simulovaný výsledek −0,87 USDC. V pěti etapách byly v průměru kladné pouze tyto návrhy z dubna až června 2026, kterých bylo 57.
- Přes všechny alternativy vyšlo Brierovo skóre 0,17044 proti 0,17794 u historické četnosti. Menší je lepší. U 4 431 předpovědí s pravděpodobností alespoň 50 % však model udával průměrně 53,32 % a v plusu skončilo 41,32 %. Tyto předpovědi pocházejí z 61 dní. Žádný odhad nedosáhl 70 %.

Přesnější celkový odhad pravděpodobnosti se nepřenesl na výběr nákupů. Další test má smysl zaměřit na to, zda výhoda u nejsilnějších návrhů existuje již na dřívějším kalibračním období a zda se přenese do dalších měsíců.

## Kontrola

Spustit v pořadí `labels151.py`, `expect151.py`, `score151.py`, `audit151.py`. Při tvorbě cílů jsme porovnali 12 936 kontrol s výpočtem po jednotlivých transakcích. Následná kontrola načetla 20 uložených modelů, ověřila předpovědi, přepočítala výběr a zůstatky 12 variant účtů a zkontrolovala 2 363 pokynů včetně opakování. Opravili jsme čtení příznaku provedeného pokynu v kontrolním skriptu, který původně očekával číslo místo textu True nebo False.

[Výsledky](reports/hour151/result.json) · [Předpovědní modely a období](reports/hour151/fit.json) · [Pokyny](reports/hour151/orders.csv) · [Denní výsledky](reports/hour151/daily.csv) · [Kontrola](reports/hour151/audit.json)
