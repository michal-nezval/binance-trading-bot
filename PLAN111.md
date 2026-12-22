# Plán pokusu 111 · Která burza se hýbe první

Zapsáno 22. prosince 2026 před výpočtem prvního výsledku. Nápad uživatele: porovnávat živá data z Coinbase, Krakenu a Binance a vydělat na informaci, která se na jedné z nich objeví dřív.

## Co už víme

Pokus 104 ukázal, že nabídky na Krakenu za Binance občas zaostanou o víc než 10 bazických bodů, ale na jejich braní by se prodělalo 26 až 54 bodů na obchod. Měřilo se jen čtvrt hodiny v klidné době a jen proti Binance. Nové je tady: Coinbase jako další vedoucí burza, dvanáct celých dní, menší mince a držení až hodinu.

## Otázky

1. **Kdo vede?** Pro každou dvojici burz a každou minci: o kolik vteřin předchází pohyb jedné pohyb druhé a jak velká část pohybu zbývá po 1, 2, 5, 15 a 60 vteřinách.
2. **Jde to obchodovat na Krakenu?** Jen tam uživatel může.

## Obchodní pravidlo

Vedoucí cena je průměr dostupných cen Binance a Coinbase, bez jejich dlouhodobého rozdílu proti Krakenu (medián posledních 10 minut).

1. Když vedoucí cena uteče Krakenu aspoň o práh, koupí se nebo prodá na Krakenu ve směru vedoucí ceny.
2. Zpoždění 2 vteřiny od okamžiku, kdy je rozdíl vidět, do provedení. Pro domácí počítač je to spíš optimistické.
3. Obchod se provede za cenu horší strany knihy. V historii bez knihy je to první následující obchod toho směru, jinak poslední cena a polovina běžného rozpětí mince.
4. Zavře se, když rozdíl zmizí, nejpozději za 60 minut, stejným způsobem.
5. Poplatek 0,05 % za stranu.

**Hlavní varianta:** práh 25 bazických bodů, všechny mince. Přehled bez výběru: prahy 15, 40 a 80 bodů, zpoždění 0, 1, 5 a 15 vteřin, tři skupiny mincí podle obratu.

## Data

- Historie: obchody Krakenu na milisekundu z dvanácti dní pokusu 104 (leden až září 2026), k nim obchody Coinbase a Binance ze stejných dní.
- Živě: nabídka a poptávka všech tří burz současně, aspoň několik hodin.

Osm z dvanácti dní slouží k vývoji (všechny do konce června), zbylé se otevřou, jen když hlavní varianta projde.

## Kdy varianta postoupí

1. Kladný průměr na obchod po poplatcích i rozpětí ve vývoji, aspoň 200 obchodů a zisk ve většině dní.
2. Kladný i se zpožděním 5 vteřin. Jinak by rozhodovala rychlost, kterou doma nemáme.
3. Nestojí na třech mincích ani na jednom dni.
4. Potvrzení na zbylých dnech a na živém nahrávání.

## Co čekám

Že neprojde. Tyhle rozdíly srovnávají firmy se servery u burzy během zlomků vteřiny. Šance je u malých mincí na Krakenu, tam je ale zároveň nejširší rozpětí.
