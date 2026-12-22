# Nákupy po plošném poklesu na starších datech

**Pevné pravidlo účtu 105 vydělalo v roce 2021 na 55 simulovaných obchodech 32,22 USDT. Bez tří nejlepších dní by ztratilo 15,95 USDT.** Nesplnilo [předem stanovené podmínky](plan156.json). Modely vytrénované na pozdějších letech jsme nepoužili. USDT slouží jen pro kontrolu chování strategie v jiném období a s jinou likviditou. Virtuální účty se nemění.

## Co přibylo

Pro všech osm spotových párů USDC začíná společná souvislá historie 8. března 2024 UTC. DOGEUSDC začíná v březnovém archivu 7. března v 08.00 UTC. Před dosavadní začátek 1. dubna jsme tak přidali 24 úplných dní. Jediný signál přišel 8. března v 16.05 UTC u ADA. Při limitu 125 USDC vydělal 2,20 USDC, při limitu 500 USDC se nákup vyplnil jen částečně a vydělal 2,51 USDC. Z jednoho obchodu nelze odhadnout roční výsledek.

V roce 2021 na USDT jsme ze 365 dní předem vynechali sedm dní se známými výpadky. Ze zbývajících 358 dní přišlo 58 signálů. U tří se minutové ceny a počty obchodů lišily od samostatného archivu transakcí. Vyřadili jsme celé dny 11. ledna (ETH), 22. dubna (XRP) a 23. dubna (DOGE). V kalendáři zůstávají všechny vynechané dny s nulovým pohybem hotovosti. Výsledek bez těchto výpadků neznáme.

U obou měn dohromady prošlo kontrolou 84 929 629 transakcí z 56 denních souborů. Srovnali jsme ceny, počty obchodů, objem a agresivní nákupy s minutovými daty. Zaznamenané objemy slouží k simulaci provedení, historické pořadí vlastního příkazu ve frontě neznáme.

## Samostatné účty po 10 000 USDT za rok 2021

Každých pět minut od 00.20 do 22.15 UTC hledáme první pokles alespoň čtyř z osmi měn o 3 % během 15 minut. Nakupujeme nejvíce zasaženou měnu. Rozhodnutí prodat přichází při poklesu o 3 % na minutovém uzavření nebo po hodině od signálu. Nákup omezujeme na 1,25 % nebo 5 % hotovosti do příslušného limitu. V obou směrech simulujeme minutovou prodlevu, poplatek 0,1 %, skluz 0,05 % a dostupnost 1 % skutečného objemu ve směru objednávky.

| Podmínky | Limit 125 | Bez tří nejlepších dní | Limit 500 | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|
| Běžné | +32,22 | −15,95 | +132,08 | −62,11 |
| Prodleva 3 minuty | +52,50 | +4,79 | +193,76 | +2,94 |
| Objem 0,5 % a skluz 0,15 % | +18,99 | −28,69 | +95,96 | −82,65 |
| Obě zhoršení současně | +40,49 | −6,44 | +114,54 | −70,06 |

V hlavní variantě s limitem 125 bylo ziskových 29 obchodů z 55. Dvacetkrát se aktivoval ochranný prodej. Hrubý výsledek 52,90 USDT snížily poplatky 13,78 a skluz 6,89 USDT. Čistý výnos činil 0,32 % a největší průběžný propad 0,35 %. Při limitu 500 to bylo 1,32 % a propad 1,43 %. Nejlepší dny při běžných nákladech byly 23. června, 10. května a 7. ledna. Pro každou variantu jsme po odebrání jejích nejlepších dní znovu spočítali celý účet.

Pro hlavní variantu vychází 95% interval rozdílu proti hotovosti od −37,09 do +94,62 USDT z 5 000 převzorkování ve 28denních blocích včetně neaktivních dní. Výsledek citlivý na několik velkých odrazů se podobá [testu 153](USDC153.md), který používal odlišné pravidlo i trh.

## Reprodukce

Spustit postupně `inventory156.py`, `source156.py`, `tapes156.py`, `score156.py` a `audit156.py`. První dva skripty čtou veřejné archivy Binance. Poslední tři pracují lokálně. [Výsledky](reports/early156/result.json), [obchody](reports/early156/orders.csv), [denní změny](reports/early156/daily.csv), [kontrola](reports/early156/audit.json). Součet 864 provedení zahrnuje opakované scénáře nad stejnými signály.
