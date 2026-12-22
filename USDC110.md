# Výběr měny po společném propadu

**Zachováváme výběr jediné nejvíce zasažené měny.** Při rozdělení stejného rozpočtu mezi čtyři měny klesl celkový zisk ze 77,41 na 49,47 USDC. Rozdíl vznikl ve starší části historie. Za novějších 539 dní skončily obě varianty prakticky shodně.

## Výsledky účtů

Simulace Binance USDC od 1. dubna 2024 do 19. prosince 2026. Každý účet začínal s 10 000 USDC. Při prvním společném poklesu alespoň čtyř z osmi měn o 3 % za patnáct minut dostal celý účet na nákup nejvýše 125 USDC a 1,25 % hotovosti. Koše rozdělují tento rozpočet rovným dílem. Všechny výsledky jsou čisté částky v USDC za dané období.

| Výběr při signálu | Starších 454 dní | Novějších 539 dní | Celkem 993 dní | Celkem bez 3 nejlepších dní | Max. propad účtu |
|---|---:|---:|---:|---:|---:|
| Největší propad | +48,47 | +28,93 | +77,41 | +38,65 | 0,142 % |
| Čtyři největší propady | +20,49 | +28,98 | +49,47 | +21,12 | 0,188 % |
| Všech osm měn | +11,01 | +21,25 | +32,27 | +10,63 | 0,175 % |
| Pouze BTC | −8,48 | +0,77 | −7,72 | −20,38 | 0,206 % |

Každý sloupec s časovým obdobím je samostatné přehrání účtu. BTC zde nakupujeme jen při stejných 55 signálech a prodáváme podle stejných pravidel jako ostatní měny. Z nákupů čtyř měn se provedlo 219 z 220, z toho 12 částečně. Nevyužitá hotovost se nepřevádí do jiné měny. Každá pozice má vlastní ochranný výstup a propad celého účtu počítáme ze souběžného ocenění všech pozic po minutách.

Čtyřměnový koš vydělal za celé období o 27,94 USDC méně. Orientační 95% interval rozdílu při párovém převzorkování 28denních bloků vyšel −55,03 až −3,82 USDC. Na novějších datech činil rozdíl před zaokrouhlením +0,043 USDC s intervalem −8,43 až +9,09 USDC. Historii jsme již používali pro vývoj a tyto intervaly nezohledňují předchozí hledání strategií.

## Oddělení výběru od velikosti pokynu

V každém z 55 okamžiků jsme navíc přehráli osm navzájem nezávislých nákupů za 125 USDC. Každý používá skutečný dostupný objem. Porovnáváme jednotlivé alternativy a jejich průměry, jejich výsledky nesčítáme do jednoho účtu.

- Při největším propadu vyšlo +77,41 USDC a průměr všech osmi možností dosáhl +29,79 USDC. Výběr největšího propadu byl lepší ve 38 z 55 případů.
- Průměr druhé až čtvrté nejvíce zasažené měny dosáhl +35,29 USDC. V novějším období překonala nejvíce zasažená měna tento průměr pouze v 10 z 20 případů.
- V dodatečné kontrole jsme v rámci každého čtvrtletí zachovali četnost jednotlivých měn a spočítali průměr všech přiřazení k datům propadů. Vyšlo +46,81 USDC. Výběr podle propadu tak přidal 30,60 USDC za celé období, z toho pouze 2,31 USDC v novější části. Tato kontrola používá četnosti známé až zpětně a neslouží jako obchodní pravidlo.

## Zpoždění a dostupný objem

Při tříminutovém zpoždění přinesl výběr jediné měny +19,75 USDC a koš čtyř měn +7,68 USDC. Po vynechání tří nejlepších dnů vyšlo −4,07 a −10,78 USDC. Při polovičním podílu na objemu a vyšším skluzu přinesla jedna měna +53,71 USDC a čtyři měny +35,89 USDC. Rozdělení nákupu tedy nevyřešilo citlivost na kvalitu provedení.

## Kontrola dat

Pro všech 440 kombinací dne a měny jsme vycházeli ze 128 827 267 historických transakcí. Ze starších archivů bylo 100 místních, dalších 180 jsme doplnili z veřejného archivu Binance. U každého zdroje jsme kontrolovali návaznost na ověřená minutová data. U přípravy výřezů jsme ověřili shodu plnění před a po zkrácení historie. Původní [výsledek 104](USDC104.md) se přesně zopakoval v obou částech historie i na souvislém účtu. Kontrola zahrnovala 11 883 simulovaných plnění napříč opakovanými variantami stejných 55 událostí.

[Plán](plan110.json) · [Výsledky](reports/selection110/result.json) · [Samostatné nákupy](reports/selection110/alternatives.csv) · [Kontrola četnosti měn](reports/selection110/exposure.json) · [Obchody](reports/selection110/trades.csv)
