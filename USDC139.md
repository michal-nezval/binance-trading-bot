# Prodeje na nových signálech účtu 105

**Měření začíná 22. prosince 2026 v 00:00 UTC.** [Průběžný stav](reports/forward139/stav.md) se obnoví každých 15 minut při přihlášeném uživateli a běžícím počítači. První možná kontrola nastane v 00:20 UTC. [Sběrač 105](USDC105.md) zaznamenává rozhodnutí o nákupu předem. Srovnání simuluje plnění i prodeje až po ověření denního archivu účtem 105. Prodlevu skutečně běžícího prodejního modelu tak nezměříme. Všechny účty jsou virtuální.

## Co měříme

Na stejných návrzích porovnáme naučený prodej každých pět minut (`learned`), prodej za deset minut (`ten`) a za hodinu (`hour`). Hlavní limit je 500 USDC z počátečních 10 000. Pro oddělení vlivu velikosti počítáme také hodinový a naučený prodej s limitem 125 USDC. Při poklesu kapitálu se rozpočet úměrně sníží. Každá varianta má vlastní hotovost a ochranu proti ztrátě. Platí ochranný prodej po 3% poklesu pozice a zastavení nových nákupů po uzavření při alespoň 2% propadu účtu nebo neprodaném zbytku.

| Scénář | Prodleva při nákupu i prodeji | Podíl zobchodovaného objemu | Skluz na každé straně |
|---|---:|---:|---:|
| normal | 1 min | 1 % | 0,05 % |
| late | 3 min | 1 % | 0,05 % |
| thin | 1 min | 0,5 % | 0,15 % |
| combined_stress | 3 min | 0,5 % | 0,15 % |

Poplatek na každé straně je 0,1 %. Prodej využívá pouze data do okamžiku daného rozhodnutí. Výsledky tří společných hodinových variant s limitem 125 musí souhlasit s účtem 105. Každý nový den kontrolujeme čas záznamů, shodu s archivem i součty jednotlivých obchodů. Vynechaný nákup zpětně nedoplníme. Změny již uložených rozhodnutí či výsledků zastaví vyhodnocení. Výpočty nepoužívají klíče, nestahují data a otevírají databázi 105 jen pro čtení.

## Jak číst výsledky

První posouzení vyžaduje 30 různých úplných dní se společným nákupem všech tří variant za 500 USDC za běžných podmínek. Dny s výpadkem či rozdílem v datech zůstávají ve výsledku, do této hranice se nezapočtou. Před rozhodnutím porovnáme rozdíly na stejných dnech, horší podmínky, závislost na několika nejlepších obchodech a všechny výpadky. Žádné automatické nasazení ani přeučování.

[Historická kontrola](USDC135.md) zahrnula 55 signálů za 993 dní. Skript `rehearse139.py` reprodukoval výsledky všech 20 variant a zkontroloval vstupy modelu i shodu s výpočtem 105. Těchto 55 případů se do nového měření nezapočítává.

[Plán](plan139.json) · [Pevné vstupy](reports/forward139/frozen.json) · [Denní historie](reports/forward139/days.csv) · [Obchody](reports/forward139/trades.csv)

Samostatné pozastavení umožňuje `.\forward139_task.ps1 -Action pause`, obnovení `.\forward139_task.ps1 -Action resume`. Úloha respektuje i společnou pauzu `data/paper-runtime/paused`. Jednorázová aktualizace používá `.\.venv\Scripts\python.exe -E -s forward139.py`.
