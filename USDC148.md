# Nákup 15 sekund po plošném poklesu

**Vstup po 15 sekundách vydělal 270,50 USDC oproti 326,36 USDC při čekání jednu minutu.** Zrychlení pomohlo ve 33 z 55 případů. Ve dvou případech se prodej na ochranu před ztrátou spustil během pokračujícího propadu a obchod skončil před odrazem. Oba případy zůstávají ve výsledku.

Na stejných signálech od 1. 4. 2024 do 19. 12. 2026 jsme přehráli 993 dní s počátečním kapitálem 10 000 USDC. [Studie 108](USDC108.md) testovala malé nákupy s hodinovým prodejem. Zde se používá [naučený prodej](USDC134.md) a pravidla objemu, poplatků a skluzu ze [studie 135](USDC135.md). [Plán](plan148.json) stanovil hlavní limit 500 USDC. Žádné účty jsme neupravili.

## Rychlost nákupu a prodeje

První sloupec uvádí sekundy od signálu. Na konci intervalu už nelze nakoupit. Druhý sloupec měří prodlevu od pozdějšího rozhodnutí o prodeji. Třetí a čtvrtý sloupec jsou čisté výsledky v USDC. Poslední sloupec ukazuje největší propad hodnoty celého účtu za 993 dní při minutovém oceňování.

| Nákup | Prodleva prodeje | 993 dní | Novějších 539 dní | Propad |
|---|---:|---:|---:|---:|
| 60 až 120 s | 60 s | +326,36 | +96,81 | 0,160 % |
| 60 až 105 s | 60 s | +324,58 | +95,28 | 0,160 % |
| 15 až 60 s | 60 s | +270,50 | +78,63 | 0,473 % |
| 30 až 60 s | 60 s | +253,04 | +63,10 | 0,391 % |
| 15 až 60 s | 15 s | +216,78 | +47,67 | 0,473 % |
| 60 až 120 s | 15 s | +276,96 | +87,71 | 0,160 % |

Rychlý vstup s minutovou prodlevou prodeje zaostal o 55,86 USDC. Při stejně dlouhém 45sekundovém okně pro nákup zaostal o 54,08 USDC. Interval pro první rozdíl při převzorkování 28denních bloků sahá od −278,23 do +101,66 USDC při 95% hladině. Z 55 historických situací nelze určit optimální prodlevu. Rychlejší vstup nesplnil podmínky pro změnu strategie.

## Co ovlivnilo výsledek

Při rychlém vstupu se provedlo 55 nákupů, z toho 21 částečných. Při minutové prodlevě se provedlo 54 nákupů, z toho 16 částečných. U 32 ze 54 společných nákupů měl rychlý vstup výhodnější cenu. Po přepočtu na shodně investovanou částku připadá +20,02 USDC na nákupní ceny, −70,98 na rozdíl výsledných prodejních cen a −4,90 na rozdílné investované částky. Cenové vlivy jsou průměrem obou pořadí rozkladu. Načasování prodeje se může změnit právě kvůli jiné vstupní ceně.

- ETH dne 5. 8. 2024 skončilo při rychlém vstupu na −31,72 USDC, při běžném na +55,16.
- XRP dne 22. 8. 2026 skončilo při rychlém vstupu na −24,20 USDC, při běžném na +11,69.

Při polovičním využitelném objemu a trojnásobném skluzu vyšel rychlý nákup na +195,72 USDC oproti +271,76 USDC. U nákupů do 2 000 USDC za běžných nákladů klesl výsledek z +1 156,94 na +804,02 USDC. U prodeje po deseti minutách a limitu 500 USDC klesl z +298,74 na +263,82 USDC.

## Čas dostupnosti dat

Ve zkušebním provozu účtu 105 dne 21. 12. 2026 byly při kontrolách v 17.15 a 17.20 UTC vstupní údaje pro osm měn připravené za 9,636 a 9,730 sekundy od uzavření poslední svíčky. Čas zahrnuje záměrné čekání alespoň pět sekund a načtení dat. Jde o čas zachycený před zápisem rozhodnutí. Dvě pozorování mimo prudký propad nestačí k určení spolehlivosti nebo proveditelnosti nákupu do 15 sekund.

Příkaz `python readiness148.py` přečte aktuální stav a po začátku měření také všechny ukončené minuty rozhodnutí účtu 105 v režimu jen pro čtení. [Časy](reports/fast148/readiness.json) rozlišují jednotlivě zachycené zkoušky a průběžně ukládané kontroly od začátku měření. Počítají i zpoždění přes 13 sekund pro případ dvousekundové rezervy. Skript se spouští samostatně.

## Reprodukce

Spustit `score148.py` a následně `audit148.py` v projektovém prostředí. Výpočet ověřuje plnění a ocenění po jednotlivých minutách, opakuje účty bez tří nejlepších dní každého běhu a porovnává 36 kontrolních výsledků se studií 135. Druhá kontrola ověřila 1 956 řádků včetně opakování stejných signálů, součty a shodu času prvního nákupu s archivem studie 108 u obou hlavních variant.

[Výsledky](reports/fast148/result.json) · [Obchody](reports/fast148/trades.csv) · [Rozdíly po dnech](reports/fast148/audit.json)
