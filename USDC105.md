# Virtuální účet 105 · měření na nových datech

[Stav](reports/forward105/stav.md) · [Plán](plan105.json) · [Verze](reports/forward105/frozen.json) · [Historické porovnání](USDC104.md)

Účet 105 sleduje pevné pravidlo pro okamžitý nákup po propadu. Slouží jako srovnání pro další učení. Samotný účet se neučí a nemění pravidla. Používá pouze veřejná data, bez přístupu k účtu Binance. Účet 86 má vlastní program i úložiště.

Měření začíná 22. prosince 2026 v 00.00 UTC. Každý den od 00.20 do 22.15 UTC proběhne 264 kontrol v pětiminutovém intervalu. První kontrola připadá na 1.20 českého zimního času. Do začátku měření běží zkouška bez zápisu rozhodnutí.

## Jak číst výsledky

- Když během patnácti minut alespoň čtyři z osmi měn klesnou o 3 % nebo více, zaznamená se při prvním takovém propadu dne návrh na nákup nejvíce zasažené měny. Pravidlo vyžaduje obrat v obou krajních pětiminutových úsecích.
- Vstupní údaje, jejich kontrolní součet a rozhodnutí se zapisují do místní databáze před minutou určenou pro nákup. Po zmeškané kontrole se další nákupy do konce dne přeskočí. Dříve zaznamenaný návrh zůstane platný.
- Až po vydání denního archivu Binance se ověří svíčky a simuluje plnění proti jednotlivým transakcím. Případné rozdíly se vykážou bez přepisu rozhodnutí. Sledujeme běžné provedení, zpoždění i nižší likviditu za stejných podmínek jako ve studii 104.
- Výchozí zůstatek je 10 000 USDC. Jednotlivý nákup má limit 125 USDC a 1,25 % hotovosti. Sledujeme také držení BTC za 125 USDC a za celý účet. První vyhodnocení plánu proběhne nejdříve po 30 dnech s nákupem. Při historické četnosti 54 obchodů za 993 dní by nasbírání vzorku trvalo asi rok a půl. Četnost se může výrazně měnit. Další vývoj na toto měření nečeká.

## Provoz a kontrola

Úloha Windows běží po přihlášení uživatele s běžnými právy. Při vypnutém nebo uspaném počítači kontroly chybějí. Čas posledního zápisu v přehledu by při provozu neměl být starší než dvě minuty. Úloha respektuje i společnou pauzu v souboru `data/paper-runtime/paused`. Vlastní archiv má limit 2 GB. Při dosažení limitu se vyúčtování pozastaví.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\forward105_task.ps1 -Action status
.\.venv\Scripts\python.exe -E -s -m unittest test_forward105
```

Pro pozastavení nebo obnovení účtu 105 slouží volby `-Action pause` a `-Action resume`. Změna souborů z pevného seznamu zabrání příštímu spuštění této verze.

Před spuštěním jsme na 20 dnech s obchodem z novějšího období studie 104 přehráli všech 5 280 kontrol a při stejném rozpočtu ověřili shodu měny, času a čistého výsledku v běžném scénáři. Touto zkouškou jsme prověřili implementaci. Dny ze zkoušky se do výsledků účtu nezapočítávají.
