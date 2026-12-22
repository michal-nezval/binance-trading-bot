# Nákup BTC při opačném tlaku na spotovém a termínovém trhu

**Za 520 dní ztratila strategie 24,07 USDC.** Nákupy na spotu při převaze prodejů v termínových kontraktech na BTC nepřinesly dostatečný výnos na úhradu nákladů. Žádné kontrakty jsme neobchodovali. Účty 86 a 105 pokračují beze změny.

## Srovnání

Všechny obchody byly historické simulace BTC/USDC za období od 29. června 2025 do 30. listopadu 2026. Poslední měsíc odpovídá konci společného měsíčního archivu BTC/USDT na spotu a termínovém trhu. Účet začínal s 10 000 USDC. Rozpočet na nákup činil nejvýše 125 USDC a 1,25 % hotovosti.

| Vstupní podmínka | Obchody při běžném plnění | Čistý výsledek | Zpoždění 3 min | Nižší likvidita a vyšší skluz |
|---|---:|---:|---:|---:|
| Růst na spotu a převaha prodejů v kontraktech | 89 | −24,07 | −27,89 | −46,07 |
| Stejný spotový signál bez filtru kontraktů | 441 | −151,23 | −149,69 | −200,37 |
| Růst na spotu a nejméně polovina nákupů v kontraktech | 441 | −149,53 | −149,71 | −200,02 |

V hlavní variantě vyšlo 38 z 89 obchodů. Hrubý zisk 9,23 USDC nestačil na poplatky 22,20 a skluz 11,10 USDC. Největší propad hodnoty účtu byl 0,24 %. Po vynechání tří nejlepších dní zůstal výsledek −32,60 USDC. Bez dní se společným propadem ze studie 104 vyšlo −21,83 USDC. Orientační 95% interval čistého výsledku při převzorkování 28denních bloků vyšel −53,81 až +5,12 USDC.

## Vliv nižšího počtu obchodů

Filtr ušetřil oproti 441 nákupům 127,16 USDC. Proto jsme následně porovnali i stejný počet vstupů. Z obchodních dní základní spotové varianty jsme vybrali 10 000 náhodných podmnožin se stejným počtem nákupů v každém měsíci jako u hlavní varianty. Každý návrh jsme ocenili samostatně při pevné částce 125 USDC. To vysvětluje drobnou odchylku od výsledku účtu s proměnlivým zůstatkem.

- Náhodný výběr skončil v průměru na −31,07 USDC. Ve 24,59 % pokusů dosáhl alespoň výsledku filtru −24,09 USDC.
- První spotový signál během stejných 89 dní skončil na −22,80 USDC. V 79 případech se čas nákupu po přidání filtru posunul. Výběr pozdějšího vstupu tak neměl na těchto dnech kladný přínos.

## Jak test probíhal

Každých pět minut od 00.00 do 19.30 UTC jsme hodnotili uzavřené minuty až po vynechání poslední minuty kvůli možné prodlevě. Za čtvrt hodiny musela cena BTC/USDT na spotu vzrůst alespoň o 0,3 %, překročit cenu před hodinou a obratem překonat průměr předchozích 96 čtvrthodin. Aktivní kupující museli tvořit alespoň 55 % obratu. Hlavní varianta navíc vyžadovala podíl aktivních kupujících u kontraktů BTC/USDT pod 50 %. První takový signál dne určil jediný pokus o nákup. Obě časové řady musely mít obchod v každé ze 61 potřebných minut. Na celém období včetně starší kontroly vypadlo 71 rozhodovacích okamžiků.

Prodáváme nejpozději po čtyřech hodinách od signálu nebo při dřívějším uzavření minuty alespoň 3 % pod vstupem, v obou případech s prodlevou. Každý účet respektoval odpovídající objemové limity ze studie 100. Při hlavním testu na jednotlivých transakcích jsme nezávisle zkontrolovali 10 882 plnění napříč opakovanými variantami.

U staršího období od 1. května 2024 do 28. června 2025 jsme použili přibližné ceny a objemy z minutových svíček BTC/USDC. Výsledek hlavní varianty za těchto 424 dní byl −35,61 USDC. Pro kontrolu stejný přibližný výpočet v novějším období vyšel −27,54 USDC. Tato čísla se k testu na jednotlivých transakcích nepřičítají.

[Plán](plan112.json) · [Rozhodnutí](reports/pressure112/decisions.csv) · [Výsledky](reports/pressure112/result.json) · [Srovnání při stejné četnosti](reports/pressure112/matched.json) · [Obchody](reports/pressure112/trades.csv)
