# Plán pokusu 128 · Zaokrouhlování na celé kusy u malého účtu

Zapsáno 23. prosince 2026 v 0:25 UTC před výpočtem.

## Proč

Kraken obchoduje jen celé násobky nejmenšího množství. U účtu se 100 USD má jedna pozice hodnotu 1 až 7 USD a nejmenší kus u některých mincí stojí i několik dolarů. Dnešní bot zaokrouhlí každou změnu dolů. Pozice jsou proto soustavně menší, než mají být, a chyby se nevyrovnávají: portfolio může být nechtěně koupené nebo prodané na celý trh.

## Co se porovná

Účet 97EU100C se 100 USD a 1,5násobkem pozic, duben 2022 až listopad 2026 (jde o provedení už viděného účtu, ne o nový signál).

- **Dnes:** změna zaokrouhlená dolů, obchod jen když přesáhne 0,1 % účtu a jeden kus.
- **Nejbližší kus:** cíl zaokrouhlený na nejbližší násobek.
- **Hlavní varianta, vyrovnané zaokrouhlení:** začne se nejbližšími kusy a potom se u mincí postupně mění zaokrouhlení nahoru nebo dolů, dokud to zmenšuje součet: čtverce chyb vážených kolísáním mince + čtverec celkové nechtěné sázky na trh (60 % ročně) + náklady obchodu.

Nejmenší kusy podle dnešního Krakenu, u zrušených mincí nejbližší mocnina deseti pod jedním dolarem.

## Měřítko

Odchylka denních výnosů od ideálního účtu bez zaokrouhlení, ročně. Přijme se, když se odchylka zmenší aspoň o pětinu proti dnešku, náklady nevzrostou o víc než 0,5 % ročně a hrubá expozice se přiblíží ideální. Výnos se vypíše jen pro kontrolu, rozhodovat nesmí.
