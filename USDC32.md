# USDC · Detailní data a přesnost předpovědí

## Podmínka před novým tréninkem · 21. prosince 2026

Před novým tréninkem ověřujeme co nejlepší dostupná data. Chybějící soubory v jednotlivých hodinách samy o sobě neblokují celý výzkum. Mezeru v knize nepřeklenujeme odhadem ani jiným měnovým párem. Případná rekonstrukce má vlastní ověření a původ dat. Pro cenové modely mají zůstat dostupné také úseky s úplnými obchody Binance a nedostupnou knihou. Při měření přínosu knihy je třeba srovnat obě varianty ve stejných okamžicích a navíc vykázat výsledek na celé časové ose včetně výpadků.

`python coverage32.py` porovná plán pro všech 540 dní s databází a soubory na disku. Ověří velikosti, časy změny a přítomnost souborů kontrolních součtů. Výsledek kontroly obsahu přebírá z indexu při stažení. Uloží [chybějící nebo změněné soubory](reports/learning32/sources/missing32.csv) a [souhrn](reports/learning32/sources/coverage32.json). Návratový kód 1 znamená, že některé soubory chybějí nebo neprošly původní přísnou kontrolou. Kód 0 sám o sobě neověřuje návaznost mezi hodinami. Příkaz nic netrénuje.

### Ověření minutových dat a pětiminutových rozhodnutí

Pro období od 28. 6. 2025 do 19. 12. 2026 včetně očekáváme 6 220 800 minut a 1 244 160 pětiminutových záznamů napříč osmi páry USDC. [Stav minut](reports/market92/status.json) a [stav knihy](reports/learning32/sources/recovery32/status.json) sledujeme zvlášť. [Závěrečná kontrola](reports/market92/checks.json) má mít u obou částí stav `checked`. Tím se potvrzuje zpracování včetně řádně zaznamenaných výpadků. Trénování se automaticky nespouští.

1. `python -E -s candles92.py` načte a ověří 152 denních souborů minutových svíček pro prosinec. Starší měsíce jsou v archivu USDC28.
2. `python -E -s market92.py` ověří kontrolní součty, ID a pořadí časů jednotlivých obchodů, cenu a množství. Zkontroluje shodu začátku, maxima, minima a konce minuty, počtu obchodů, objemu v obou měnách a aktivních nákupů v USDC s veřejnými svíčkami Binance. Minuta bez obchodu přebírá jen poslední cenu pro ocenění. Objem je nulový a simulace v ní nesmí vyplnit objednávku.
3. `python -E -s replay32.py` rekonstruuje pět nejbližších cen na každé straně knihy. Postup a meze ověření jsou popsané níže.
4. `python -E -s quality92.py --wait` jednorázově čeká na obě části a každou po dokončení samostatně zkontroluje. Po šesti hodinách čekání skončí. Při chybě jedné části pokračuje kontrola druhé. Bez parametru zpracuje pouze dokončené části. Samotné kontroly lze zopakovat příkazy `python -E -s verify92.py` a `python -E -s availability92.py`. Přepínač `--preview` u těchto dvou příkazů vytvoří oddělené průběžné výsledky.

Ověření minut znovu načte všechny uložené bloky, zkontroluje jejich identitu, čas posledního obchodu a vztahy mezi součty, maximy a počty obchodů. Z každého měsíce a páru navíc vybere podle názvu souboru čtvrthodinu a jiným postupem s desetinnou aritmetikou spočítá všech 18 hodnot včetně nákupů a prodejů v posledních 5 a 30 sekundách. Tento přepočet je kontrola vzorku ze stejného zdroje. Čas obchodu na burze sám o sobě nedokládá čas přijetí u bota. V simulaci je nutné počítat se zpožděním.

Kontrola knihy ověřuje časové hranice, stáří a posloupnost cen, množství, chybějící údaje a shodu s indexem. V souboru `book-audit.json` udává položka `simultaneous` počet časů s 0 až 8 použitelnými páry. V `book-audit.csv` se dostupnost dělí podle páru, měsíce, dne týdne (pondělí = 1) a rozpětí posledních pěti uzavřených minut (maximum / minimum − 1). Hranice 0,5 % slouží jen k popisu rozložení mezer. Intervaly bez obchodu mají samostatnou kategorii. Zpracování začíná po sedmidenních rozestupech, takže první průběžné výsledky zahrnují pouze soboty.

Pro výzkum zachováme celou časovou osu. Referenční model může pracovat s ověřenými obchody i při výpadku knihy. Vliv knihy změříme pro každý pár zvlášť ve stejných okamžicích. Podmínka kompletní knihy všech osmi párů by vyřazovala i dostupné informace. Kontrola celé hodiny se smí použít pro zpětný rozbor kvality. Před testem obchodní strategie s knihou je nutné ověřit, že přepnutí na záložní variantu závisí jen na údajích dostupných do okamžiku rozhodnutí.

### Vstupy pro rozhodnutí každých pět minut

`python -E -s panel93.py --preview` zkontroluje souvislou část již ověřených měsíčních souborů všech osmi párů. Zapíše jen [výsledky průběžné zkoušky](reports/signals93/preview.json). Příkaz bez přepínače nejdřív vyžaduje obě závěrečné kontroly z předchozího kroku. Poté vytvoří samostatné soubory v `data/signals93`. Ani jeden režim neobsahuje trénování, obchodní pravidla nebo napojení na účet.

Výpočet pro čas 12.05 UTC končí minutou od 12.04 včetně všech obchodů s časem před 12.05. Každý den má 288 takových časů. První den archivu poskytuje historii pro další den. Pro 539 následujících dní tedy očekáváme 1 241 856 kombinací páru a okamžiku. Překrývající se okna nedávají stejný počet nezávislých příkladů.

| Vstupy | Počet | Zdroj |
|---|---:|---|
| Technické indikátory a srovnání s ostatními páry | 32 | Posledních 96 uzavřených patnáctiminutových svíček. Jejich konec se každých pět minut posune. |
| Trend a volatilita BTC | 5 | Posledních 200 uzavřených dní BTC/USDC. Den rozhodnutí nevstupuje do výpočtu. |
| Pohyb ceny, objem, převaha nákupů či prodejů a koncentrace obchodů | 44 | Čtyři okna o délce 1, 5, 15 a 60 minut. |
| Nejnovější aktivita | 7 | Podíly nákupů a prodejů za posledních 5 a 30 sekund na objemu poslední minuty, stáří posledního obchodu do 3 600 sekund, relativní objem a tlak proti ostatním párům. |

Denní fáze trhu používá pravidlo z výzkumu 26. Růstová fáze vyžaduje cenu nad padesátidenním průměrem a ten nad dvousetdenním, pro pokles platí opačné pořadí. V ostatních případech jsou oba příznaky nulové. Počet dní od halvingu a zpětně určená kvalita knihy se mezi těchto 88 vstupů nezařazují.

Zkouška přesně porovnává výpočet v dávce se samostatným výpočtem z předcházejících 24 hodin. V prvním vyhodnoceném dni každého měsíce kontroluje všech 288 časů, v dalších dnech pět časů. Navíc v každém dni od jiné pětiminutové hranice skryje zbývající minuty i denní závěr BTC a ověří všechny výstupy až po hranici včetně. Kontroluje také shodu patnáctiminutových a hodinových výnosů počítaných dvěma cestami. Tato zkouška dokládá časovou správnost vstupů v testovaném rozsahu. O ziskovosti rozhodnou až samostatné testy po započtení nákladů.

### Ověření virtuálních nákupů a prodejů

`fills93.py` přehrává jednotlivé obchody pro jeden pár a den. Uvažuje 282 možných okamžiků nákupu po pěti minutách od 00.00 do 23.25 UTC. Ke každému přiřazuje samostatné možnosti pozdějšího prodeje. První ochranný výstup při poklesu o 3 % na minutovém závěru nebo uzavření dne ve 23.30 UTC má přednost. Objednávka čeká na plnění i po ochranném výstupu, takže ztráta může přesáhnout 3 %. Termín a parametry nákladů přebíráme ze studie 40 pro srovnatelnost.

| Varianta | Zpoždění pokynu | Nejvýše z objemu každého obchodu příslušného směru | Poplatek za stranu | Skluz za stranu |
|---|---:|---:|---:|---:|
| Základní | 1 minuta | 1 % | 0,10 % | 0,05 % |
| Pozdní | 3 minuty | 1 % | 0,10 % | 0,05 % |
| Nižší dostupný objem | 1 minuta | 0,5 % | 0,10 % | 0,15 % |

Model plnění předpokládá, že se lze podílet na příslušném historickém toku agresivních nákupů nebo prodejů. Skutečné pořadí ve frontě, dopad vlastní objednávky na trh ani přesné burzovní zaokrouhlení z veřejných obchodů neznáme. Částka 125 USDC je horní limit jednoho pokynu včetně nákupních nákladů. Výchozí test ponechává nevyplněný zbytek nákupu v hotovosti. Prodává postupně do vyčerpání pozice. Neprodaný zůstatek na konci dne má nulovou hodnotu v testu a musí zastavit simulaci účtu.

Pro každou drženou pozici lze porovnat čistý výsledek prodeje v daném okamžiku a při čekání dalších pět minut se stejnou ochranou. Kladné číslo znamená výhodu okamžitého pokynu. Chybějící nákup, ještě neotevřená pozice nebo již povinný prodej nemají platný cíl pro toto rozhodnutí. Výsledky alternativ jsou určené výhradně pro zpětné hodnocení. Nesmějí být mezi vstupy, sčítat se do výsledku účtu ani sloužit k výběru nejlepšího prodeje se znalostí budoucnosti.

`python -E -s audit_fills93.py` porovnává výpočet se starším postupem na pevně zvolených osmi dnech, jednom pro každý pár, ve třech variantách nákladů. V [kontrole plnění](reports/signals93/execution.json) bylo z 6 768 pokusů 3 585 plných, 2 856 částečných a 327 zcela bez nákupu. Z 19 026 srovnání prodejů se pětkrát lišil čas konce plnění. Dvakrát šlo o jinou minutu. Výpočet s desetinnou aritmetikou ve všech pěti případech potvrdil nový čas. Tento malý vzorek není odhadem četnosti plnění v celém archivu. Příkaz `python -E -s reconcile93.py` kontroluje samostatně původní záznamy studie 81 při zachování jejích objednávek.

[Přepočet studie 81](reports/signals93/legacy.json) zahrnul 701 záznamů napříč variantami a 79 kombinací páru a dne. Žádný čas plnění se nezměnil. Největší rozdíl čistého výsledku byl pod 0,000000000001 USDC.

### Objem dostupný pro nákup · celá historie

[Kontrola minut](reports/market92/verified.json) za všech 540 dní potvrdila shodu 937 229 222 obchodů s 6 220 800 minutovými svíčkami a návaznost ID přes 4 312 půlnocí. Z toho bylo 90 107 minut bez obchodu. [Druhý přepočet](reports/market92/audit.json) zahrnul 342 675 obchodů v 2 280 minutách.

`python -E -s liquidity93.py` změří [dostupný objem pro nákup](reports/signals93/capacity.csv) ve všech 1 215 984 kombinacích páru a přípustného času po prvním dni na rozehřátí ukazatelů. Počítá samostatné hypotetické objednávky bez ohledu na signál či aktuální pozici. Zahrnuje všechny minuty bez vhodných obchodů. Skutečná částka se zjistí až po skončení minuty plnění a do vstupů před nákupem nepatří.

| Varianta pro 125 USDC | Úplný nákup | Částečný nákup | Bez nákupu | Průměrná útrata včetně nul |
|---|---:|---:|---:|---:|
| Základní | 490 015 | 670 458 | 55 511 | 66,58 USDC |
| Pozdní | 479 369 | 676 655 | 59 960 | 65,53 USDC |
| Nižší dostupný objem | 371 648 | 788 825 | 55 511 | 55,10 USDC |

V základní variantě vyšel plný nákup pro ETH v 84,5 % případů, BTC v 83,6 % a LINK ve 12,1 %. Rozdíly patří k použitému pravidlu účasti na objemu. Samy neukazují, kde lze vydělat. U každého modelu vyhodnocujeme zvlášť pravděpodobnost zisku po nákladech, očekávaný výsledek na podaný pokyn a skutečně využitou částku.

### Samostatný archiv výsledků hypotetických prodejů

`python -E -s outcomes93.py` potřebuje úspěšně kontrolované minuty a původní obchody. První den poskytuje historii ukazatelů, zbývajících 539 dní pokrývá 4 312 kombinací dne a páru. Výpočet ve dvou procesech zohledňuje všechny tři scénáře a každý možný prodej po nákupu. Výsledných 516 185 208 kombinací zahrnuje i nevyplněné nákupy a opakované výsledky při vynuceném výstupu. Řádky se překrývají, počet nezávislých pozorování je výrazně nižší. [Stav výpočtu](reports/outcomes93/status.json).

V adresáři `data/outcomes93` má každý soubor oddělené tři scénáře. Nákupní slot 0 odpovídá 00.00 UTC. Prodejní slot 1 odpovídá 00.05 UTC. Index do pole vrací `position(buy, request)`. Pole `paid`, `qty` a `price` obsahují zaplacenou částku, získané množství a průměrnou cenu před náklady. Ta jsou známá až po nákupu. Pole `deadline` označuje budoucí povinný výstup. Pole `net` udává čistý výsledek od vstupu a `finish` poslední minutu prodeje v UTC. U chybějícího nákupu je výsledek nedefinovaný a minuta −1. Při zbytku pozice je minuta −2. V souhrnu na podaný pokyn se nezrealizovaný nákup započte jako nula. Žádné z těchto polí se nesmí předat modelu rozhodujícímu o nákupu. Při hodnocení prodeje jsou přípustné jen již známé údaje o držené pozici a historii trhu.

`python -E -s audit_outcomes93.py --wait` jednorázově vyčká na konec výpočtu a [spustí kontrolu](reports/outcomes93/verification.json). Bez přepínače kontroluje dokončený archiv, s `--preview` prověřuje pouze dny se všemi hotovými páry. Pro každý výstup kontroluje z minutových součtů, zda prodávané množství odpovídá účasti na objemu, zda bylo možné prodej dokončit právě v označené minutě a zda tržba odpovídá rozpětí cen. Ověřuje i čas prvního porušení stopu a zůstatek na konci dne. Minutové součty pocházejí ze stejných obchodů, jde o kontrolu jiným postupem.

V [průběžné kontrole](reports/outcomes93/preview-residual.csv) se rozlišují žádosti o prodej, různé nákupy, různé skutečné časy pokynu pro stejný nákup a případy, kdy by nevyšel ani nejčasnější prodej. Pozdní výstup u méně likvidního páru může být obtížný i po úspěšném nákupu. Vyřazování takových vstupů podle budoucího zůstatku by znehodnotilo test. Před modelováním je potřeba dokončit kontrolu knihy i kontrolu příslušných výsledků. Tyto příkazy nespouštějí žádný trénink.

### Kniha objednávek dostupná v okamžiku rozhodnutí

Původní přehrání 32 slouží k auditu celých hodin. Pro výzkum 94 zpracováváme zvlášť 6 552 přerušených či jinak nevyhovujících hodinových souborů a deset hodin, které byly vyřazené pouze kvůli záznamům obchodů jiného dodavatele. Každý soubor představuje jeden pár. Chybějících 504 souborů zůstává bez náhrady.

Příkaz `python -E -s overlay94.py` vytváří [samostatné opravy](reports/overlay94/status.json). Čistý úsek může navázat jen na dřívější zprávy v souvislé posloupnosti. Závada ve 12.50 nezneplatní rozhodnutí ve 12.05. Při chybě posloupnosti se zahodí stav při příslušném pětiminutovém rozhodnutí. Další výpočet začíná z prázdného stavu nebo nového ověřeného snímku. Při obrácení času přijetí se zbytek souboru nepoužije. Pozdější zpráva se starším razítkem nesmí změnit minulost. Po narušené hodině se znovu vyžaduje samostatně doložená hloubka. U deseti dodatečných hodin se přehrávají i následné úseky závislé na jejich stavu.

`python -E -s book94.py --preview` prověří dokončené dny všech párů včetně oprav. Průběžný výběr se během výpočtu mění podle dostupnosti souborů. Bez přepínače požaduje úplné kontrolní protokoly. Do první minuty dne převezme řez uzavřený o půlnoci. Aktuální řez má devět údajů o rozpětí, převaze poptávky, objemu, šířce a koncentraci pěti cenových hladin. Dalších patnáct ukazatelů zachycuje změny za 5, 15 a 60 minut. Po mezeře musí mít dané okno opět všechny řezy. Chybějící údaje mají hodnotu `NaN`. Příčina výpadku, výsledek celohodinové kontroly a původ rekonstrukce se do modelu neposílají.

`python -E -s ready94.py --wait` jednorázově počká na dokončení kontroly 92, přepočtu variant 93 a oprav 94. Sestaví zvlášť cenová data a data knihy, ověří jejich časy, pořadí měn, kontrolní součty a shodu s kontrolovanými výsledky. [Stav přípravy](reports/book94/status.json) má mít hodnotu `ready`. Podmínkou je společná časová osa 539 dní a 155 232 časů, včetně výpadků knihy. V každém čase je osm párů. Výsledek `ready` dokládá sestavení dat. Nepotvrzuje ziskovost a nespouští trénování.

### Pětiminutový model 95 · předem určené srovnání

[Plán experimentu](plan95.json) počítá se dvěma virtuálními variantami na stejné časové ose. Kontrolní varianta používá ceny a jednotlivé obchody. Hlavní varianta přidává knihu objednávek. Při chybějící knize jednoho páru převezme pro daný pár příslušnou předpověď kontrolní varianty. Pro drženou pozici přidají obě varianty osm údajů o jejím stavu, včetně nákupní ceny vyjádřené relativně k trhu, využitého objemu, stáří pozice a pohybu od dosavadního maxima a minima.

1. U prodeje je kladným příkladem vyšší čistý výnos z okamžitého pokynu oproti čekání dalších pět minut se stejnou ochranou. Za každou možnou koupi vybereme nejvýše dvě rozhodnutí o prodeji. První možný čas a jeden další čas určený bez znalosti výnosu. V obou musí být pozice ještě otevřená při respektování ochranného výstupu. Tím omezíme opakování téměř stejných situací. Při samotné simulaci se kontroluje každý následující pětiminutový okamžik.
2. První prodávající model má 78 dní učení. Od listopadu 2025 vytváříme zpětné výsledky nákupů s tehdy dostupným modelem prodeje. Model nákupu se učí na těchto výsledcích. Kladný příklad znamená zisk po nákladech. Nevyplněný nákup má nulový zisk.
3. Na každé rozhodnutí připadá klasifikace pravděpodobnosti a samostatný odhad očekávaného čistého výsledku. Kalibrace pracuje s pozdějším odděleným obdobím 45 dní a po obou stranách ponechává jeden celý den volný. Spolehlivost posuzujeme podle Brierova skóre, skutečných četností a počtu různých dní v pásmu. Samotné vysoké procento ke koupi nestačí.
4. Společný test účtu zahrnuje 263 dní od 1. dubna do 19. prosince 2026. Modely mají během každého čtvrtletí pevné parametry. Část historie už byla použita v dřívějším výzkumu. Pro potvrzení výsledků potřebujeme i nové, dopředu zaznamenané virtuální obchody.

`python -E -s model95.py` vypíše časové rozdělení. `.\.venv\Scripts\python.exe -E -s train95.py` vyžaduje hotové vstupy a zaznamená modely, kalibrace a předpovědi. Soubor předpovědí a soubor skutečných historických výsledků jsou oddělené. Porovnání samostatných pokusů nenahrazuje simulaci celého účtu s jedinou otevřenou pozicí.

#### Simulace účtu a srovnání s BTC

Příkaz `python -E -s tape95.py` připravuje [rychlé přehrávání jednotlivých obchodů](reports/tape95/status.json) na 263 vyhodnocovaných dnech. Pro všech 2 104 kombinací páru a dne ponechá přesný čas a kumulativní objemy všech obchodů na obou stranách. Příkaz `python -E -s performance95.py` samostatně vypočte [srovnání s držením BTC](reports/decision95/benchmark.json). Příkaz `.\.venv\Scripts\python.exe -E -s replay95.py` vyžaduje hotový trénink i kontrolované obchodní záznamy.

Účet začíná s 10 000 USDC. Při kladném očekávaném čistém výsledku vybere jediný nejlepší pár a na nákup vyčlení nejvýše 125 USDC a současně nejvýše 1,25 % hotovosti. Částka předpovědi je vztažená k referenčnímu pokynu 125 USDC. Pro skutečné vyúčtování virtuálního účtu se pokaždé znovu spočítá nákup i prodej podle zůstatku. Při nevyplnění nákupu čeká do dalšího pětiminutového rozhodnutí. Dokud drží pozici nebo ji doprodává, nesmí nakoupit znovu.

Propad měříme na minutových závěrech proti dosavadnímu maximu hodnoty celého účtu. Při otevřené pozici se započte čistá hodnota zbývajícího množství po předpokládaných nákladech na výstup i již provedená část prodeje. Propad 2 % zastaví další nákupy, otevřená pozice se dál řídí pravidly prodeje. Tento limit není zárukou maximální možné ztráty.

Pro každou kombinaci modelu a nákladů se vyhodnotí základní účet, opakování bez jeho tří nejlepších dní a diagnostická simulace bez zastavení nákupů při propadu účtu. Neprodaný zůstatek na konci dne zastavuje i diagnostickou simulaci. Rozdíly denních zisků proti hotovosti a proti variantě bez knihy přepočítáme na 5 000 výběrech shodných 28denních bloků s opakováním. Zahrnuty jsou i dny bez vstupu.

Držení BTC měříme od posledního závěru před začátkem období do posledního minutového závěru v období. Ukazujeme změnu ceny, modelový nákup a prodej za celý účet po základních nákladech a tutéž variantu za 125 USDC s ponecháním zbytku v hotovosti. Jde o výpočet podle cen s okamžitým nákupem a prodejem, bez limitu účasti na objemu. Hotovost je bez úročení. Roční přepočet je geometrická extrapolace z těchto 263 dní. Sám nevypovídá o budoucím ročním výnosu.

### Bezplatné náhradní zdroje · kontrola 21. prosince 2026

Z 103 680 plánovaných hodinových souborů L2 chybí 504. Jde o 63 hodin UTC současně u všech osmi párů USDC, celkem 0,49 % plánu. Stav se týká přítomnosti souborů. Použitelnost je samostatná kontrola. [CryptoHFTData](https://www.cryptohftdata.com/exchanges/binance) uvádí výpadky knih i pro dubnová data. Přesné časové úseky pro naše páry vycházejí z místního indexu.

| Den UTC | Chybějící hodiny L2 na pár | Soubory L2 |
|---|---:|---:|
| 28. 6. 2025 | 6 | 48 |
| 4. 4. 2026 | 20 | 160 |
| 5. 4. 2026 | 20 | 160 |
| 9. 4. 2026 | 7 | 56 |
| 10. 4. 2026 | 10 | 80 |

Navíc chybí osm kontrolních souborů obchodů z 28. 6. 2025 od 00.00 do 01.00 UTC. [Veřejný archiv Binance](https://github.com/binance/binance-public-data) obsahuje 24 331 obchodů právě v této hodině. Za celý den jsme znovu ověřili kontrolní součty, návaznost ID a shodu všech 547 176 obchodů s agregacemi. [Výpis podle párů](reports/learning32/sources/binance_fallback32.csv) dokládá burzovní obchody. Časy jejich přijetí u původního poskytovatele ani nezobchodované objednávky z těchto dat získat nelze.

| Prověřený zdroj | Výsledek pro chybějící úseky |
|---|---|
| [Crypto Lake](https://crypto-lake.com/free-data/) | Ve veřejném vzorku Binance pokrývá tabulka změn knihy pouze AVAX/USDT a BTC/USDT. |
| [Hugging Face · mad0g4](https://huggingface.co/datasets/mad0g4/l2_orderbook_binance/tree/main) | V názvech souborů jsou i BTC, ETH, BNB a SOL s USDC. Rozsah je od 15. 4. do 14. 5. 2026. |
| [Hugging Face · predict-quant](https://huggingface.co/datasets/predict-quant/binance-spot-orderbook/tree/main) | První datum 10. 4. 2026, pouze páry s USDT. |
| [Kaggle · BTCUSDC](https://www.kaggle.com/datasets/gyeongjunchae/btcusdc-lob-qa-stop-benchmark) | Obsahuje souhrnné metriky, chybí jednotlivé cenové úrovně. |
| [Coin Metrics Community](https://download.coinmetrics.io/market-orderbooks) | Dotazy pro BTC/USDC na 28. 6. 2025 od 00.00 UTC a 4. 4. 2026 od 04.00 UTC vrátily HTTP 403 pro zvolený trh. |
| [CryptoStruct](https://cryptostruct.com/download) a [Tardis](https://docs.tardis.dev/faq/billing-and-subscriptions) | Veřejné vzorky ani uvedené zkušební období Tardis nepokrývají cílové dny. |

### Ověření měsíčních snímků Tardis · 21. prosince 2026

[Tardis pro Binance Spot](https://docs.tardis.dev/historical-data-details/binance) zpřístupňuje vzorky pro první den měsíce. Získali jsme 144 úvodních snímků pro osm párů od července 2025 do prosince 2026 a nezávisle zaznamenané kontrolní hodnoty pěti nejbližších cen na každé straně knihy. Vzorky trvají dvě hodiny plus krátký přesah pro kontrolu konce. Všech pět dní s chybějícími soubory leží mimo tyto termíny.

Zkouška se týká období, kde máme změny objednávek bez úvodního snímku. Počáteční snímek musí předcházet prvnímu pětiminutovému řezu. Od jeho `lastUpdateId` vyžadujeme [návaznost změn podle Binance](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly). Hodiny s výpadkem, obráceným pořadím nebo dalším snímkem řadu ukončí. Pro každý soubor znovu kontrolujeme SHA-256 proti původnímu indexu. Nezapočítáváme údaje přijaté až v okamžiku rozhodnutí ani později, údaje starší než tři sekundy ani hloubku za hranicí původního snímku.

Z celkem 144 kombinací páru a měsíce šlo navázat 103. U dalších 41 byl na začátku měsíce místní snímek nebo nevyhovující posloupnost. V [seznamu návazností](reports/learning32/sources/anchor32/chains.csv) je 1 244 hodin jednotlivých párů. Nejdelší sled trval 28 hodin. Různé páry se časově překrývají.

V prvních dvou hodinách každé navázané řady jsme provedli 2 472 kontrol. U 1 690 z nich jsme našli jediný odpovídající čas burzy po převodu na milisekundy. Ceny i množství prvních pěti úrovní na obou stranách ve všech těchto případech souhlasily. Kontrolní CSV neobsahuje ID aktualizace, proto je shoda časů jen dodatečnou kontrolou. Výběr podle burzovního času nesmí sloužit jako vstup do obchodního rozhodnutí.

Při srovnání poslední dostupné zprávy u každého dodavatele před stejnou pětiminutovou hranicí bylo porovnatelných 2 341 případů. V 1 271 se shodovalo všech deset cen i množství, v 1 070 se alespoň jedna hodnota lišila. Medián rozdílu času přijetí u shodných burzovních časů byl 122 ms ve prospěch Tardis. Oba zdroje poskytují stejný trh v různých časech, proto není vhodné zaměňovat jejich časové značky. [Jednotlivá měření](reports/learning32/sources/anchor32/checks.csv) · [Souhrn](reports/learning32/sources/anchor32/validation.json).

Z 1 070 rozdílů se 696 týkalo výhradně množství, 197 cen až za nejlepší nabídkou a 177 i samotné nejlepší ceny nákupu nebo prodeje. Rozdílné časy přijetí mohou vysvětlit část rozdílů. Měření neurčuje příčinu každého jednotlivého rozdílu.

V [přehrání celých navazujících řad](reports/learning32/sources/anchor32/replay.csv) vzniklo 14 928 pětiminutových řezů. Dostatečnou známou hloubku a čerstvost mělo 13 599 z nich (91,1 %). U 1 227 byla hloubka nedostatečná, u 102 chyběla čerstvá zpráva. Jen první dvě hodiny v každé řadě mají externí kontrolní vzorek. [Kontrola výsledku a kontrolní součty](reports/learning32/sources/anchor32/audit.json). Výstup je oddělen od původního archivu a nezvyšuje počet kompletních dnů.

Příkazy pro zopakování kontroly

```powershell
python -E -s anchor32_fetch.py --references
python -E -s anchor32.py --full
python -E -s anchor32_audit.py
python -E -s -m unittest test_anchor32
```

### Rekonstrukce pouze ze změn a kontrola 540 dní

V [kontrolním vzorku bez úvodních snímků](reports/learning32/sources/recovery32/blind.csv) pracujeme vždy s prvními dvěma hodinami prvního dne v měsíci, všemi osmi páry a pětiminutovými hranicemi. Změny započítáváme jen v pořadí potvrzeném indexem a s časem přijetí přísně před danou hranicí. Jestliže v souvislé řadě existovala například poptávka za 100, nemohla na trhu současně ležet nezměněná prodejní nabídka pod 100. Tím lze postupně doložit známý rozsah cen na obou stranách. Samotné zrušení objednávky rozsah nerozšiřuje. Při mezeře v ID a o půlnoci UTC začínáme znovu.

Z 3 456 časů a párů se podařilo doložit pět nejbližších cen a množství na obou stranách ve 2 567 případech. V 654 chyběla potřebná hloubka, v 216 byla vyřazená hodina a v 19 byly údaje zastaralé. [Výsledky](reports/learning32/sources/recovery32/blind.json) rozlišují tři částečně se překrývající kontroly.

| Porovnání | Shoda | Rozdíl | Nelze porovnat |
|---|---:|---:|---:|
| Tardis, jedinečná shoda času burzy na milisekundu | 1 721 | 0 | 1 735 |
| Tardis, poslední dostupná hodnota před stejnou hranicí | 1 329 | 1 206 | 921 |
| Přehrání stejných změn od měsíčního snímku | 1 890 | 0 | 1 566 |

Shoda ve stejném burzovním čase není důkazem stejné dostupnosti informací v reálném čase. Kontrolní vzorek navíc nepokrývá rovnoměrně celý měsíc. Pro živou simulaci je rozhodující skutečný čas přijetí. Zpětný výběr podle shody dvou zdrojů by byl pro trénink nevhodný.

Příkaz `python -E -s recovery32.py` reprodukuje zkoušku s ukrytými snímky. Příkaz `python -E -s replay32.py` zpracuje čtyřmi procesy s nízkou prioritou všech 4 320 kombinací dní a párů. Vstupem je 21 273 hodin se snímkem a 75 341 hodin s předem zkontrolovanou posloupností změn. Každý výsledek má čas rozhodnutí, zdroj, stav a u použitelných záznamů také čas burzy, čas přijetí a pět nejbližších cen a množství obou stran. Prázdné výstupy se nevyplňují. Jde o kontrolu kvality archivu. Vyřazení celých hodin je retrospektivní filtr, který nesmí řídit živé rozhodování.

[Stav kontroly](reports/learning32/sources/recovery32/status.json) se aktualizuje po dávkách. Soubory jsou v `data/recovery32/`. Soubor `data/recovery32/pause` pozastaví běh po dávce. Po jeho odstranění a opětovném spuštění příkazu lze navázat na shodné kontrolní součty. Kontrola nemění původní archiv ani modely.

### Původní přehled z 20. prosince 2026

Binance Spot · výhradně virtuální obchody

## Archiv 32

**Stahování má přednostně pokrýt USDC.** Plán zahrnuje 540 dní od 28. června 2025 do 19. prosince 2026 včetně. Začínáme 1. listopadem 2026, postupujeme do 19. prosince a poté po týdnech zpět před listopad. Osm párů BTC, ETH, BNB, SOL, XRP, ADA, LINK a DOGE znamená až 103 680 hodinových souborů knihy. Jde o cíl sběru. [Poskytovatel uvádí výpadky](https://www.cryptohftdata.com/exchanges/binance), například v dubnu a září 2026. Ani kompletní fronta souborů proto nezaručuje souvislou historii.

| Zdroj | Rozsah a kontrola |
|---|---|
| [Binance Spot](https://github.com/binance/binance-public-data#spot) | Denní archivy jednotlivých i agregovaných obchodů. Kontrola SHA-256, návaznosti ID, času na milisekundy, směru, ceny a přesného součtu množství. |
| [CryptoHFTData](https://www.cryptohftdata.com/exchanges/binance) | Počáteční snímky a změny knihy L2 po hodinách. Kontrola páru, časů, čísel aktualizací, platnosti cen a objemů. Navíc porovnání obchodů z první hodiny každého dne s Binance kromě krajních sekund. |

První vzorek z 1. listopadu prošel pro všech osm párů a obě první hodiny. Za 1. až 7. listopad prošlo 56 denních souborů jednotlivých obchodů, celkem 11 468 902 obchodů odpovídajících 8 020 812 agregacím. Knihy se dál doplňují. Úplná data obchodů za den sama o sobě nepotvrzují úplnost knihy.

U každé měny se při mezeře přeruší souvislý úsek. Prvních 15 minut je vyhrazeno pro historii a posledních 65 pro výstup v hodinových pokusech. Pro delší horizonty je třeba znovu ověřit délku pokrytí včetně případného přechodu přes půlnoc. Chybějící údaje o plnění se nesmějí nahradit daty USDT.

### Provoz a místo

- [Místní průběžný stav USDC](reports/learning32/sources/archive.html), [aktuální úseky](reports/learning32/sources/current_segments.csv) a [číselný stav](data/history32/status.json). Dosavadní mobilní přehled čte stav USDT a nadále ukazuje jeho pozastavení.
- Ponecháno 43,15 GB USDT. Po navýšení celkového rozpočtu na 400 GB zbývá na archiv USDC až 306,85 GB. Dalších 50 GB je určeno na ostatní data, přípravu tréninku a režii. Sběr navíc hlídá 40 GB volného místa na disku. Odhad pro všech 540 dní se mění podle skutečných velikostí souborů.
- Obě fronty mají společný zámek. Archiv USDC podporuje anonymní stahování i [volitelné přihlášení ke CryptoHFTData](ZDROJE_DAT_24.md#volitelný-přístup-k-datům-cryptohftdata-pro-usdc). Při omezení poskytovatelem přenosy pozastaví. Ověřené soubory a samostatný index jsou v `data/history32`. Stávající úloha archivace ve Windows po spuštění bez parametrů volí USDC, pokud existuje `data/history24/pause` a v `data/history24/preferred_quote` je `USDC`. Pro pozastavení i druhé fronty slouží `data/history32/pause`. Žádný nový přístup k účtu ani automatické zadávání pokynů.

## Pokus 31 · Kalibrace účtu 27

[Předem uložená pravidla](plan31.json) · [Měsíční koeficienty](reports/adjust31/slopes.csv) · [Chyby předpovědi](reports/adjust31/errors.csv) · [Všechny scénáře](reports/adjust31/simulation.csv) · [Obchody](reports/adjust31/exits.csv)

Každý měsíc se z předcházejících 365 dnů USDT odhadnou dvě čísla mezi nulou a jedničkou. První upravuje očekávaný výnos celého koše, druhé rozdíl dané měny vůči průměru. Používají se pouze výhledy modelů spočítané mimo jejich trénovací období, u kterých do začátku měsíce uplynulo více než 24 hodin a dvě minuty. Stejná oprava platí pro oba trhy. Pro srovnání jsme reprodukovali původní předpovědi i výsledek účtu 27 za leden 2025 až listopad 2026.

| USDC, počátečních 10 000 | Původní | Po opravě |
|---|---:|---:|
| Uzavřené obchody | 715 | 169 |
| Vstupní dny | 319 | 109 |
| Hrubý výsledek | +10,05 | +45,77 |
| Poplatky a skluz | 244,33 | 61,37 |
| Čistý výsledek | −234,28 | −15,60 |
| Z toho leden až listopad 2026 | −116,98 | +17,38 |
| Maximální propad účtu z čtvrthodinových ocenění | 3,05 % | 1,00 % |

**Pokus neprošel.** Zlepšení o 218,68 USDC tvoří z větší části úspora nákladů. Po vynechání nákupů ve třech nejlepších vstupních dnech a novém přehrání vychází −34,11 USDC. Při prodlevě tři minuty je výsledek −24,95 USDC. Při skluzu 0,15 % na každé straně vychází −0,84 USDC, protože vyšší požadovaný výnos omezil počet nákupů na 89. V běžném scénáři USDT se ztráta zmenšila z 262,09 na 62,19 USDT. Všech šest scénářů skončilo v minusu.

Na USDC se průměr nejsilnějších původních výhledů s pozorovaným výsledkem upravil z +0,789 % na +0,282 % při skutečném průměru +0,105 %. [Kontrola v pokusu 33](USDC35.md) opravila výběr měny při shodě skóre. U 2 060 měřitelných signálů nad hranicí nákladů vychází odhad +0,731 % a pozorovaný průměr +0,504 %. Starší údaj +0,700 % pro 2 059 případů sleduje původně nejlepší měnu i při shodě nových skóre. V tabulce zůstává jako samostatná kontrola `retained_original_asset`. Výhledy se časově překrývají a zahrnují i chvíle, kdy už účet držel pozici. Jde o průměr pohybů za 1, 4, 12 a 24 hodin. Skutečné simulované prodeje mají jiný čas.

Upravená varianta na USDC uzavřela 69 pozic ochranným výstupem se součtem −337,86 USDC. Ostatních 100 výstupů přineslo +322,26 USDC. Tato čísla sama o sobě neukazují, co by se stalo bez ochrany. Při 16 nákupech a 29 prodejích by objem pokynu přesáhl 1 % skutečného objemu minuty. Výpočet používá minutové odhady plnění. Nový archiv L2 do těchto výsledků ještě nevstupuje.

Další kontrola má porovnat výhled a skutečný okamžik prodeje u stejných vstupů a vyčíslit vliv nedostatečného objemu. Žádné automatické změny účtu 27. Současné období zůstává vývojové.

### Reprodukce z kořene projektu

```powershell
.\.venv\Scripts\python.exe adjust31.py
python -m unittest test_adjust31 test_history24 test_history24_pair
```
