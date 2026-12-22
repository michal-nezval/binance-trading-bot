# Odkud získat data pro odrazy na Binance Spot

Kontrola z 20. prosince 2026. Cílem je vybrat zdroje pro BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE vůči USDT. V této fázi jsme neaktualizovali používané modely ani pravidla objednávek.

## Doporučení

1. **Historická kniha objednávek**. Pro novější období začít s [CryptoHFTData](https://www.cryptohftdata.com/datasets/binance-orderbook-data). Zdroj poskytuje hodinové soubory Binance Spot, čísla aktualizací, čas burzy i čas přijetí u dodavatele. Pro vzorky nebyla nutná registrace. Poskytovatel uvádí začátek sběru 28. června 2025. Dostupnost každého páru a návaznost každé hodiny je potřeba ověřit. [Seznam známých chyb a oprav](https://www.cryptohftdata.com/docs/data-gaps-and-corrections) zahrnuje mimo jiné duplicitní historické snímky.
2. **Uskutečněné obchody**. Jako základ brát [veřejná data Binance](https://github.com/binance/binance-public-data) v souborech `trades` a `aggTrades` s kontrolním součtem. Podle identifikátorů obchodů lze ověřit cenu, množství a směr agresivního nákupu či prodeje. Od ledna 2025 jsou časy ve spotových archivech Binance v mikrosekundách. Svíčky použít pro širší kontext.
3. **Druhá kontrola a delší historie**. [Tardis](https://docs.tardis.dev/historical-data-details/binance) uvádí Binance Spot od března 2019 a plošné pokrytí párů od března 2021. [První dny měsíců](https://docs.tardis.dev/downloadable-csv-files) jsou dostupné zdarma. [Předplatné](https://docs.tardis.dev/faq/billing-and-subscriptions) má smysl zvážit až pro chybějící období. U Solo závisí dostupná historie na fakturaci, standardně 4 měsíce při měsíční, 12 měsíců při čtvrtletní a 4 roky při roční.
4. **Skutečné podmínky našeho počítače**. [Živý Binance Spot stream](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md) je vhodný pro měření zpoždění a výpadků u nás. Čas přijetí u dodavatele se může lišit. Pro budoucí vlastní archiv zaznamenávat počáteční snímky, změny hloubky, jednotlivé obchody, pořadí zpráv a oba časy. Kompletní archiv živých změn tato kontrola nezapínala.

## Co jsme skutečně ověřili

- [38 souborů knihy z CryptoHFTData](reports/learning24/sources/quality.csv) obsahovalo 17 825 637 řádků a 999 641 aktualizací. Soubory představují 38 kombinací páru a hodiny. Uvnitř souborů nebyl nalezen výpadek pořadových čísel. 28 souborů začínalo snímkem, zbývajících deset nelze samostatně přehrát od začátku.
- Vzorky pro všech osm párů z 1. listopadu 2026 v 00 UTC a 17. listopadu ve 12 a 13 UTC měly počáteční snímek. U všech osmi párů navazovalo poslední číslo aktualizace z 12. hodiny na počáteční snímek z 13. hodiny.
- U BTC a ADA chyběl snímek 17. července 2025 v 00 i 12 UTC a v poledních vzorcích ze 17. prosince 2025, 17. března a 17. června 2026. V poledních vzorcích ze 17. září a 17. prosince 2026 už byl přítomen. Z těchto bodů nelze odvodit přesný den změny.
- [Shoda s Tardisem](reports/learning24/sources/crosscheck.csv) se měřila v první hodině 1. listopadu 2026 na ADA, LINK a DOGE. Z každého zdroje jsme získali 9 329 snímků při výběru nejvýše jednoho za sekundu. 9 311 mělo stejný burzovní čas v milisekundách. U všech těchto dvojic se přesně shodovaly nejlepší ceny, prvních pět úrovní včetně množství i součty likvidity podle pravidel bota. Zbývajících 18 bodů z každého zdroje nelze přímo porovnat. Výsledek neověřuje každou jednotlivou aktualizaci.
- [Kontrola uskutečněných obchodů](reports/learning24/sources/trades.csv) zahrnula všech osm párů dne 1. prosince 2026 od 00.00.01 do 00.59.59 UTC bez poslední hranice. První a poslední sekundu jsme vynechali kvůli rozdílným časům rozdělení souborů. 319 328 obchodů z CryptoHFTData odpovídalo všem 81 531 skupinám z Binance podle rozsahů identifikátorů, celkového množství, ceny, směru a času na milisekundy.
- Místní minutové archivy obsahovaly po kontrolách 20 655 360 svíček za leden 2022 až listopad 2026. Z nich jsme odděleně vybrali 147 434 kandidátů na minutový odraz. Průběh uvnitř minuty, spread a čekající objednávky z těchto dat spolehlivě nezískáme.

## Běžící sběr archivu

[Stav stahování](reports/learning24/sources/archive.html) se přepočítává z místní evidence. Úloha Windows `BinancePaper-<uživatel>-history24` pracuje odděleně od simulací, s nízkou prioritou. Trénink se automaticky nespouští. Při výpadku naváže na dokončené soubory. Úloha se spouští po přihlášení a prvních 30 dní ji Windows kontroluje každých 15 minut. K provozu je třeba běžící počítač s přihlášeným uživatelem a internetem.

Z celkového rozpočtu 400 GB je 50 GB vyhrazeno na další data, přípravu tréninku, evidenci a režii. Stahování kontroluje před každým zápisem společnou velikost archivů USDC a USDT i prostor pro další soubor. Na oba archivy připadá až 350 miliard bajtů a na disku musí zbýt nejméně 40 GB. Při dosažení limitu se nic automaticky nemaže.

Jako první proběhne 1. až 7. listopad 2026. Po kontrole následují další týdny až do 19. prosince a pak starší týdny od konce října zpětně po nejstarší datum zdroje, dokud stačí místo. Každý plný týden obsahuje 1 344 hodinových souborů knihy a 56 denních souborů Binance aggTrades s kontrolními součty. Dalších 56 hodinových vzorků uskutečněných obchodů slouží ke kontrole první hodiny každého dne. Při porovnání vynecháváme první a poslední sekundu.

Soubory jsou v `data/history24`. Evidence v `index.sqlite3` označuje nesprávné pořadí, čas, měnu, chybějící či opakovaný snímek a mělkou knihu. Hodiny bez počátečního snímku vyřazujeme. Týden projde při stažení všech souborů, nejméně 23 ověřených hodinách na každý pár denně, ověření všech vzorků obchodů a nejvýše 14 nespojitých přechodech mezi ověřenými hodinami v plném týdnu. Výsledky jsou v `reports/learning24/sources/RRRR-MM-DD` podle počátku týdne. Soubory `pairs.csv`, `joins.csv` a `files.csv` obsahují denní výsledky, nenavazující hodiny a kontrolní součty. Před tréninkem je nutné dále kontrolovat obě strany knihy při přehrávání, včetně spojů mezi týdny a dostupnosti 100 úrovní. Přes mezeru nelze vyhodnocovat obchod.

Při neshodě s CryptoHFTData si úloha vyžádá přímo od Binance i jednotlivé obchody (`raw`). Kontroluje rozsah ID, cenu, přesný součet množství, milisekundu a směr vůči `aggTrades`. V přehledu náhradní ověření vykazuje zvlášť. Oba archivy pak pocházejí od jedné burzy. Původní neúplný vzorek a knihu dotčeného páru v první hodině vyřazuje. Při kontrole 5. listopadu 2026 kolem 00.24 UTC chybělo v CryptoHFTData 453 obchodů (ADA 6, XRP 3, BNB 12, ETH 296 a BTC 136). Všech pět náhrad prošlo kontrolou proti Binance.

### Rychlost stahování

Úloha má čtyři souběžné přenosy. Další odpovědi čekají v paměti, zatímco hlavní proces kontroluje předchozí soubor, dostupné místo a zápis na disk. Kontrola i evidence postupují ve stejném pořadí jako před úpravou. Pro Binance lze souběžně stahovat denní soubory včetně jejich kontrolních součtů.

Bez přihlášení dodržuje archiv společný odstup 1,03 sekundy mezi začátky požadavků na CryptoHFTData. [Poskytovatel stanoví limit](https://www.cryptohftdata.com/docs/rest-introduction) 60 požadavků za minutu pro jednu IP adresu bez přihlášení. Při odpovědi 429 nebo 503 úloha odloží další přenosy.

### Volitelný přístup k datům CryptoHFTData pro USDC

Příkaz `python -E -s history24_connect.py` otevře ve Windows místní okno. Patří sem pouze API klíč poskytovatele dat CryptoHFTData. Po ověření [přihlášení přes JWT](https://www.cryptohftdata.com/docs/rest-authentication) a stažení zkušebního souboru ADA/USDC jej program uloží do Správce pověření Windows pro aktuální přihlášení. Do souboru `data/history32/connect.json` zapisuje jen stav a čas. Klíč nepatří do příkazového řádku, Gitu ani chatu.

Úloha USDC načítá klíč při startu a JWT obnovuje při dalším požadavku po třech hodinách. Již běžící úloha potřebuje po připojení klíče znovu spustit. V `data/history32/status.json` ukazuje `access` režim a `authenticated_files` počet souborů přenesených s přihlášením od startu procesu. Kontrola kvality probíhá až po přenosu. Zamknutí počítače relaci zachová. Po odhlášení nebo restartu se bez nového zadání klíče archiv vrátí k anonymnímu režimu.

### Jak sběr zachází s mezerami

Týden, který neprojde kontrolou, dostane v evidenci `completed.ready=0`. Sběr pokračuje dalším týdnem. Po třech neúspěšných pokusech se ojedinělé nedostupné soubory zapíšou do `missing.csv`. Při rozsáhlém výpadku připojení se úloha pokusí obnovit sběr později.

Pro budoucí přehrávání slouží pouze úseky v týdenním `segments.csv`. [Průběžný seznam](reports/learning24/sources/current_segments.csv) se během stahování mění. Každý úsek platí pro jeden pár v jednom dni UTC s ověřenými obchody. Vadná nebo chybějící hodina úsek přeruší. Pokud čísla aktualizací sousedních hodin nenavazují, další úsek začíná od nezávislého ověřeného snímku. Časy jsou v milisekundách UTC. Začátek je včetně, konec bez posledního bodu. `Segment.permits` přijímá rozhodnutí až po 15 minutách historie a s více než 65 minutami do konce úseku. Také výsledek musí být uzavřený před koncem téhož úseku. Například 2. listopadu 2026 u BTC jsou hodiny 02 a 03 UTC vyřazené. Další možné rozhodnutí je ve 04.15 UTC.

Příkaz `powershell -File .\history24_task.ps1 status` zobrazí stav. Přepínač `pause` pozastaví pouze archiv, `resume` obnoví přerušený sběr. Soubor `data/history24/finished` odliší dokončení a dosažení limitu. Testy spustí `python -m unittest -q test_history24`.

## Odhad velikosti před tréninkem

Pro první souvislé ověření vybrat 1. až 7. listopad 2026 UTC na všech osmi párech. Jde o 1 344 hodinových souborů knihy. U tří zkontrolovaných listopadových hodin vyšel součet pro osm párů na 9,5 až 22,6 MB za hodinu. Prostý přepočet pro čtyři týdny je 6,4 až 15,2 GB jen pro knihu. Volatilní dny mohou být větší. Jde o odhad podle tří hodin, nikoli pevný rozpočet. Po ověření projít další týdny včetně klidných i prudkých pohybů. Nejnovější souvislé období vyčlenit před tréninkem pro závěrečnou kontrolu.

Ukládat zdroj, verzi a kontrolní součet. Každý úsek musí navazovat na známý stav knihy. Při mezeře vyřadit rozpracované příležitosti, počkat na nový snímek a naplnit historii. Kontrolovat obě strany knihy a pokrytí 100 úrovní i po pohybu trhu. Překryvy zdrojů použít ke kontrole, každou příležitost započítat jednou. Před vyhodnocením držet odděleně skutečně dostupné údaje a pozdější výsledek simulace.

## Opakování kontroly

- `python quality24_fetch.py` stáhne jen stanovené vzorky knihy a rozbalí starší soubory pomocí balíčku zstandard.
- `python quality24_check.py` vytvoří přehled souborů a porovnání s místními záznamy Tardis. Položka `breaks` měří nenavazující změny uvnitř souboru. Prázdné `first_id` znamená, že soubor nezačíná snímkem.
- `python quality24_trades.py --fetch` ověří vzorek obchodů proti dříve staženým souborům Binance. Další kontroly lze spustit bez přepínače.
- Kontroly používají DuckDB 1.5.6 v oddělené složce `data/quality24/packages`. `python mass24_minutes.py` pouze sestavuje oddělený archiv minutových kandidátů.
