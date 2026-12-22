# Další postup po studii 164

Návrh k 21. 12. 2026. Pouze virtuální obchody na Binance Spot USDC. Žádné nové úlohy ani změny stávajících účtů. Autonomní vývoj zůstává pozastavený.

**Doporučení pro příští samostatné zadání**

Ověřit, jestli by se při prudkém pohybu dal za podmínek trhu uskutečnit simulovaný nákup i prodej. Předem určit pravidla, změřit rozdíl proti stávající simulaci, vyčíslit nejistotu a skončit zprávou. Bez tréninku a bez hledání výnosnějšího nastavení.

## 1. Co nás vede k tomuto rozhodnutí

Účet začíná s 10 000 USDC. Stejný limit nákupu 2 000 USDC, společný pokles alespoň čtyř z osmi měn o 3 % za 15 minut, nejvýše jeden vstup denně. Výsledky po nákladech. Novější období se počítá od samostatného startu. Všechny výsledky jsou vývojové.

| Pravidlo | 993 dní | Roční přepočet | Posledních 539 dní | Stejných 539 dní ve ztížených podmínkách |
|---|---:|---:|---:|---:|
| Všechny signály, rozhodnutí o prodeji v 10. minutě od signálu | +1 099,62 | 3,91 % | +342,06 | −25,38 |
| Všechny signály, naučený prodej | +1 156,94 | 4,11 % | +352,80 | −41,19 |
| Filtr nákupů a naučený prodej | +1 187,66 | 4,21 % | +379,97 | −15,45 |

V tabulce jsou částky v USDC. Zátěž mění prodlevu z jedné na tři minuty, snižuje účast na objemu z 1 % na 0,5 % a zvyšuje skluz z 0,05 % na 0,15 % na každé straně. Poplatek v simulaci je 0,1 % na každé straně. Všechny varianty mají ochranný prodej. [Prodeje 135](reports/size135/result.json) · [Filtr 158](reports/capacity158/result.json)

- Zjednodušená pravidla zachytila 92,6 % zisku obou modelů. Deset minut bylo zvoleno při vývoji podle doby držení modelu. I tento výsledek potřebuje nové ověření.
- Filtr omezil nákupy z 54 na 36 a objem nákupů z 67 085 na 47 009 USDC. V 18 dnech s rozdílem vynechal 7 ztrát a 11 zisků. Celkový přínos +30,72 USDC, po odečtení největšího denního přínosu +6,25. Jde o rozklad hotové časové řady. Výhodou filtru může být i menší obrat.
- U filtrovaného účtu změnila samotná delší prodleva na obou stranách výsledek z +1 187,66 na +563,47 USDC. To měří citlivost na načasování. Nevíme, jak často by takové zpoždění nastalo. [Rychlejší vstup](USDC148.md) při 500 USDC také nepomohl.
- Z novějších 14 přijatých nákupů bylo při rozhodnutí v prvních pěti úrovních vidět celých 2 000 USDC v 8 případech. Ve 3 byla vidět menší částka a u 3 snímek chybí. Poslední trojice přinesla v simulaci +141,54 USDC. Snímek v okamžiku rozhodnutí nedokazuje dostupnost o minutu později. Původní simulace připouští částečné plnění v čase. Z těchto počtů nelze odvodit chybu ceny ani je používat k vyřazení obchodů.
- [Kombinace 164](USDC164.md) zvyšuje roční přepočet na 4,65 % při propadu 1,09 % proti 0,54 %. Interval přínosu zahrnuje i ztrátu. Na účtu 160 se růstová část neměří.

### Jak čísla zkontrolovat

Použité řady pocházejí z [deníku 135](reports/size135/daily.csv) a [deníku 158](reports/capacity158/daily.csv). Vybrat standardní běh, stejné období, scénář a limit 2 000. U filtru odečíst den po dni výsledek all od regime. Pro hloubku spojit přijaté [pokyny 158](reports/capacity158/orders.csv) v období prints, režimu normal a variantě standard se [snímky 135](reports/size135/depth.csv) při 2 000 podle dne, měny a minuty. Rozlišit prázdné ask_full od False.

## 2. Co běží a co vyhodnotit během pauzy

- [105](reports/forward105/stav.md) předem zaznamenává společné poklesy. Po vynechané kontrole se další vstupy toho dne přeskočí. Počítač musí být zapnutý, přihlášený a vzhůru. Při prvním provozním přezkumu zkontrolovat souvislost kontrol, čekající denní archivy, odchylky a dostupné místo.
- [139](reports/forward139/stav.md) srovnává prodeje včetně deseti minut při 500 USDC. [160](reports/forward160/stav.md) měří účinek nákupního filtru při 2 000 USDC. Porovnat filtered s timely kvůli výběru a timely s all kvůli zmeškaným rozhodnutím. Tyto účty používají společné události. Nepočítat je jako nezávislé vzorky.
- Od 22. 12. 2026 se předem zaznamenávají vstupy. Vyúčtování a rozhodování o prodeji probíhá až po vydání archivu. Do týdne ověřit technický stav, po 30 kalendářních dnech zkontrolovat pokrytí. Bez automatického přeučení.
- V 964 překrývajících se 30denních oknech historie od 1. 4. 2024 do 19. 12. 2026 nenastal žádný provedený nákup po filtru ve 40,6 % oken. V 61,6 % se nelišily dny s nákupem proti kontrole. V 90 dnech byl medián čtyři dny s kontrolním nákupem a jediný den odlišného nákupu. Počítáno z vyplněných pokynů 158 ve variantě combined, normal a standard včetně neaktivních dní. Popis minulosti, nikoli odhad pravděpodobnosti pro příští měsíc.
- První ruční posouzení 160 vyžaduje 30 úplných dní s včasným odhadem a kontrolním nákupem podle [plánu 160](plan160.json). Při tempu 54 takových nákupů za 993 dní by bez výpadků trvalo asi 552 dní. Počet skutečně rozdílných rozhodnutí uvést zvlášť. Třicet kontrolních nákupů samo o sobě nepotvrdí přínos filtru.

## 3. Jediný navržený technický experiment

**Otázka**

Jak se změní výsledek stejných signálů, pokud použijeme objem viditelný na správné straně knihy v okamžiku simulovaného provedení a započteme naměřenou dobu zpracování?

1. Před prvním výpočtem uložit verzi pravidel. Základ je desetiminutový prodej a stejné signály 105, limit 2 000 USDC. Srovnat i oba modely při stejném limitu. Nemíchat velikosti účtů. Zachovat stávající ochrany. Nový výpočet v oddělené složce, vstupy stávajících účtů jen ke čtení.
2. **Nejdřív proveditelnost.** Prověřit surovou historii u všech 20 novějších příležitostí. Zjistit, zda lze rekonstruovat obě strany knihy v potřebných okamžicích. Pětiminutový výřez nestačí. Kde chybí časová návaznost, vykázat nepokrytou část zisku i ztrát. Pokud nelze ověřit zásadní události, historické ověření uzavřít jako neúplné.
3. **Sedmidenní technická zkouška, pokud ji zadáme.** Na veřejných datech bez klíčů a bez odesílání pokynů měřit čas burzy, příjem, dokončení výpočtu a první dostupnou cenu. Udržovat průběžnou lokální knihu s kontrolou návaznosti aktualizací podle [dokumentace Binance](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly). Zaznamenávat výpadky a obnovu. Použít průběžnou paměť a ukládat jen úseky kolem měření. Předem ověřit místo ve společném rozpočtu 400 GB.
4. V pevně určených časech zkusit výpočet nákupu i prodeje na všech osmi párech, i když obchodní signál nepřišel. Zvlášť měřit výpadky a 50., 95. a 99. percentil zpoždění. Tato pozorování prověří techniku, nezapočítají se do výnosu ani mezi prudké propady. U skutečných signálů archivovat záznam až do ukončení simulovaného prodeje.
5. Oddělit plánované minutové čekání od skutečného překročení termínu. Pro nákup počítat nabídky prodávajících a pro prodej poptávku kupujících. Předem zamknout rozvrh dílčích plnění. Nečerpat tentýž viditelný objem opakovaně bez doloženého doplnění. Porovnat nejprve stejnou částku a stejné časy, pak samostatně přepočítat celý účet včetně částečných plnění a změny okamžiku prodeje. Samostatně vykázat poplatky, spread, dopad velikosti a dodatečný skluz bez dvojího účtování. Veřejná kniha je stále aproximace.
6. Zakončit jednou zprávou s rozdíly po dnech, chybějícími případy a výsledkem po nákladech. Když bude chybět návaznost knihy nebo měření prodejů, nejprve řešit sběr. Když na spolehlivě pokrytých případech při konzervativním plnění zmizí zisk obou variant, další ladění tohoto vstupu nedoporučuji. Kladný výsledek opravňuje k pokračování ve virtuálním měření.

## 4. Kdy vrátit do hry další model

Na nových událostech srovnat čistý výsledek za každý kalendářní den včetně nul, maximální propad, obrat, nenaplněné pokyny a rozdíl proti jednoduchému pravidlu. Ukázat také držení BTC za celý účet a za 20 % kapitálu se zbytkem v USDC za přesně stejné období po nákladech. Uvést, jak dlouho byl každý účet vystaven riziku. Jde o rozdílné expozice.

Před vyhodnocením stanovit jedinou hlavní dvojici pro rozhodování o dalším vývoji. Navrhuji porovnat oba modely společně s desetiminutovým pravidlem při stejném limitu. Hodnotit i výsledek bez tří nejlepších dní, horší plnění a orientační 95% interval rozdílu po blocích kalendářních dní. Při nejistém rozdílu ponechat jednodušší pravidlo jako základ výzkumu. Průběžné kontroly nemají sloužit k výběru okamžiku, kdy výsledek vypadá nejlépe. [Bailey a kol. o riziku opakovaného výběru na stejné historii](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253).

Pro častější obchodování zvážit jedinou samostatnou hypotézu až po ověření plnění. Při menších plošných poklesech ověřit, zda návrat dostupné nákupní poptávky po její výrazné ztrátě předpovídá čistý odraz lépe než samotný pohyb ceny. Předem popsat čas, horizont, srovnání s cenovým pravidlem a pravidla vynechání. Nejprve ověřit, zda vzniká dost nových událostí mimo dny velkých propadů a zda je odraz větší než náklady. Teprve potom má cenu trénovat. Sloučit překrývající se signály jednoho výprodeje a oddělit celé časové úseky. [Obecný model na 1 138 368 příkladech](USDC151.md) při přímém výběru nákupů ztrácel.

Nic z tohoto návrhu není autorizací k obchodování se skutečnými penězi.
