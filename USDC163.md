# Nákup dvou nejsilnějších měn při růstu BTC

**Růstová varianta za běžných podmínek vydělala 141,45 USDC. Ochrana účtu ji zastavila 13. května 2025 po 22 aktivních dnech.** Bez tří nejlepších dní by ztratila 171,95 USDC. [Podmínky studie](plan163.json) nesplnila. Na účtu 160 nic neměníme.

## Odkud pocházel dřívější výnos

Znovu jsme spárovali 330 obchodů [hlavní strategie bez doplňkových nákupů](UCET_20_TYDNY.md) s původními obchodními signály. Všech 330 obchodů v běžném scénáři skončilo ve stejném dni UTC. Při původním řízení velikosti pozic a minutovém plnění získal účet za leden 2022 až listopad 2026 celkem 12 588,17 USDT. Roční přepočet 18,03 % se týká této kombinované strategie na USDT. Původní simulace využívala jiný trh, prodeje, velikost nákupů i ochranu účtu. Následující součty jsou příspěvky na společném účtu.

| Rok | Nákupy při růstu BTC v USDT | Nákupy po propadu v USDT |
|---|---:|---:|
| 2022 | +113,68 | +711,90 |
| 2023 | +1 432,54 | +128,40 |
| 2024 | +5 323,44 | +1 026,99 |
| 2025 | +445,93 | +2 807,60 |
| 2026 do konce listopadu | −481,15 | +1 078,83 |
| Celkem | +6 834,44 | +5 753,73 |

## Nová simulace na USDC

Samostatně jsme prověřili růstovou část. Pro každý den od 2. 5. 2024 do 19. 12. 2026 jsme použili posledních 31 uzavřených denních cen. BTC musí být za sedm dní výš o více než 5 % a za 30 dní o více než 10 %. Na obou horizontech musí logaritmický výnos přesahovat odhad obvyklé velikosti pohybu z předchozích 30 dní podle pravidla [studie 28](USDC28.md). Vybíráme nejvýše dvě měny s nejvyšším kladným sedmidenním výnosem. Všech 28 odpovídajících signálních dní z dřívějšího testu má shodný výběr.

Za 962 dní vzniklo 47 signálů. Čtyři připadly na dny, kdy by nakupoval i model účtu 160. Zachovali jsme je všechny. Výsledky nepřičítáme k účtu 160.

Každý účet začíná s 10 000 USDC. Rozpočet do 2 000 USDC a 20 % hotovosti dělíme rovnoměrně mezi vybrané měny. Kontrolní účet použije celý rozpočet na BTC. Vstupní okno trvá jednu minutu od 00.15 UTC plus prodleva. Prodej spouští pokles o 3 % na minutovém uzavření vůči průměrné nákupní ceně, jinak čas 23.15 UTC. Simulujeme prodlevu i při prodeji. Po uzavření pozic zastavujeme další nákupy při dosažení průběžného propadu účtu 2 % nebo zůstatku v měně. Všechny pozice oceňujeme společně po minutách.

Běžné plnění používá minutovou prodlevu, podíl 1 % skutečného objemu ve směru objednávky, poplatek 0,1 % a skluz 0,05 % na každé straně. V kombinované zátěži je prodleva tři minuty, podíl 0,5 % a skluz 0,15 %. Každé období má vlastní počáteční stav i vlastní zastavení.

| Období | Výběr běžně | BTC běžně | Výběr v zátěži | BTC v zátěži |
|---|---:|---:|---:|---:|
| Starších 423 dní | +141,45 | −68,96 | +80,98 | −135,20 |
| Novějších 539 dní | +254,88 | −122,29 | +80,37 | −37,62 |
| Celých 962 dní | +141,45 | −68,96 | +161,35 | −135,20 |

Čisté součty v USDC. V běžném scénáři na souvislém účtu se uskutečnilo 43 ze 44 nákupů, z toho 39 částečně. Na nákupy se využilo 11 667,28 USDC z plánovaných 44 000 USDC. Největší propad hodnoty účtu od průběžného maxima dosáhl 2,008 %. Účet BTC zastavil nákupy o den dříve. Při samostatném startu 29. 6. 2025 se obchodovalo ve všech 21 signálních dnech. Po odebrání tří nejlepších zůstalo −2,29 USDC při běžném plnění a −28,26 USDC v zátěži.

## Dodatečné srovnání stejného objemu

Pro všech 47 příležitostí bez zastavení a se stálým stropem jsme navíc vyrovnali skutečně použitou částku. U každého dne jsme vzali menší z obou dosažitelných nákupů a přepočítali větší stranu podle jednotlivých transakcí. Při krácení dvou pozic se obě snižují ve stejném poměru. Tento výpočet používá informace o již provedených nákupech. Slouží pouze k vysvětlení výsledku.

Při běžném provedení se na každé straně využilo 23 233,41 USDC. Nejrychleji rostoucí měny vydělaly 142,50 USDC a BTC ztratil 52,17 USDC. Z rozdílu +194,67 USDC vzniklo −4,77 ve starším období a +199,44 v novějším. Výběr vyhrál ve 24 dnech, prohrál ve 22 a v jednom byl shodný výsledek. Po odebrání tří největších kladných rozdílů zbývá −38,16 USDC. Orientační 95% interval celkového rozdílu při převzorkování ve 28denních blocích sahá od −123,12 do +571,70 USDC.

## Reprodukce

Spustit `leaders163.py`, poté `leaders163.py --archives`, `score163.py`, `audit163.py` a `matched163.py`. Pro starší období jsme ověřili 72 souborů transakcí včetně 39 nově stažených z veřejného archivu Binance. [Výsledky](reports/leaders163/result.json), [kontrola 48 účtů](reports/leaders163/audit.json), [stejné částky](reports/leaders163/matched.json).
