# Účet 25 a rozhodování podle provedených obchodů

[Živý přehled](reports/flow25/paper.html) zobrazuje čtyři varianty s vlastními virtuálními zůstatky po 10 000 USDT. Od 19. prosince 2026 v 19.20 pražského času dostávají ve stejném pořadí stejné knihy i časy příjmu. Před spuštěním všech čtyř větví žádná neobchodovala. Účty 23 a 24 mají vlastní dřívější začátky i vlastní datová spojení.

| Varianta | Přidané podmínky k pravidlům účtu 23 |
|---|---|
| [Kontrola](reports/flow25/control.csv) | Žádné |
| [Jen tok obchodů](reports/flow25/flow.csv) | Převažují aktivní kupující na daném páru |
| [Jen směr trhu](reports/flow25/breadth.csv) | Trh neklesá společně s BTC podle popsaného pravidla |
| [Účet 25](reports/flow25/trades.csv) | Obě podmínky současně |

### Historické srovnání

[Přehrání šesti samostatných dní](reports/flow25/replay/totals.csv) porovnává vždy první den měsíce od června do listopadu 2026 UTC na ADA, LINK a DOGE. Každá varianta každý den začíná s 10 000 USDT. Součet čistých zisků po nákladech je v USDT. Chybí souvislá časová řada pro odhad ročního výnosu.

| Varianta | Obchody | Ziskové | Celkem | Bez nejlepšího dne | Poslední tři dny vzorku |
|---|---:|---:|---:|---:|---:|
| Kontrola | 14 | 7 | +0,58 | −2,59 | −2,11 |
| Jen tok obchodů | 11 | 7 | +2,67 | −0,51 | −0,97 |
| Jen směr trhu | 14 | 7 | +0,43 | −2,60 | −2,12 |
| Oba filtry | 11 | 7 | +2,46 | −0,57 | −1,03 |

Samotný tok obchodů pomohl proti kontrole o 2,08 USDT. I při vynechání kteréhokoli jednoho dne zůstalo zlepšení vůči kontrole alespoň 0,90 USDT. Absolutní výsledek bez nejlepšího dne byl přesto záporný. Při prodloužení zpoždění dat o obchodech z jedné sekundy na tři se čistý výsledek obou filtrů společně nezměnil. Úsek 1. prosince od 00.00 do 03.00 UTC se všemi osmi knihami neobsahoval žádný vstup. V tomto kratším testu byly vstupy povoleny jen do 01.55 UTC kvůli vypořádání pozic.

Knihy pocházejí z místního archivu Tardis. [Veřejná data Binance](https://github.com/binance/binance-public-data#spot) dodávají agregované obchody a u pěti měn bez knih také poslední uzavřené sekundové ceny se sekundovou prodlevou. Tyto ceny zastupují nejlepší nabídku k nákupu pouze při hodnocení směru trhu. Skutečné časy příjmu agregovaných obchodů nemáme. [Deník testu](reports/flow25/replay/orders.csv) přesně zopakoval všech 14 obchodů [dřívější kontroly účtu 23](reports/websocket/replay/latency/trades.csv) ve variantě s čekáním po příjmu dat. Žádná pozice v šesti dnech neprošla mezerou v knize daného páru.

Model výstupu zmrazený k 2. srpnu využil 476 dokončených dvojic ze 46 hodin v předchozích 60 dnech. Na [747 pozdějších dvojicích](reports/flow25/replay/forecasts.csv) ze září až listopadu dosáhlo prahu pro časný prodej nula odhadů. Jen pět z těchto příkladů pocházelo ze vstupních signálů účtu. Zatím chybí důvod zapnout automatické dřívější výstupy.

Test lze zopakovat příkazy `python archive25.py`, `python replay25.py` a `python review25.py`. Předpokládá přítomnost původních archivů hloubky a dřívějšího deníku účtu 23. První příkaz stahuje chybějící denní soubory Binance a ověřuje kontrolní součty. Další dva příkazy pracují místně bez zásahu do běžících účtů.

## Test výstupů

[Interaktivní srovnání](reports/flow25/exit-check/index.html) rozšiřuje test na první den každého měsíce roku 2026, vždy do 23.59 UTC. Zachovává tři páry ADA, LINK a DOGE, denní limit tří nákupů, přednost ochranného prodeje a cíle a nejméně sekundové čekání na další knihu po rozhodnutí. Tady je výchozí strategií větev s filtrem provedených obchodů bez filtru směru trhu. Výsledky jsou čisté v USDT. Každý den začíná s 10 000 USDT. Dodatečných šest dní tvoří leden až květen a prosinec. Nejde o šest po sobě jdoucích budoucích dní.

| Časový limit | Původních šest dní | Dalších šest dní | Celkem | Bez nejlepšího dne |
|---|---:|---:|---:|---:|
| 60 min | +2,67 | +1,89 | +4,56 | +0,05 |
| 5 min | −2,14 | −2,78 | −4,92 | −5,18 |
| 15 min | −5,19 | +2,51 | −2,68 | −4,32 |
| 30 min | +3,03 | +3,35 | +6,38 | +2,95 |
| 15 min jen při slabosti | +1,51 | +0,67 | +2,19 | −2,32 |

Slabost zde znamená nejlepší nákupní cenu pod vstupem a současnou převahu aktivních prodejců po 15 minutách. Pokud podmínka nenastane nebo nejsou čerstvá data, zůstává standardní hodinový limit. Při běžném přehrání může po dřívějším prodeji vzniknout jiná další pozice. Třicetiminutová varianta získala proti hodinové celkem 1,82 USDT navíc. Po vynechání 1. dubna by ale zaostala o 0,14 USDT. Rozdíl proto ještě není dost přesvědčivý pro změnu výchozího limitu.

Při samostatném přecenění přesně stejných 23 nákupů se stejným množstvím pomohl třicetiminutový limit u 12 pozic, sedmi uškodil a čtyři nechal beze změny. U původních ztrát získal zpět 4,16 USDT a z původních zisků ukrojil 2,63 USDT. Výsledek se zlepšil o 1,53 USDT. Tento výpočet nezahrnuje nové možnosti vstupu.

V samostatném testu modelu od září do listopadu byla korelace jeho odhadu s rozdílem výsledků po pěti minutách jen 0,018. Z 747 odhadů bylo 24 kladných, ale žádný nepřekonal 0,10 %. Ani u jednoho z pěti skutečných vstupních signálů v tomto vzorku nebyl odhad kladný. Pouhé snížení prahu na nulu by u nich nic nezměnilo.

Po přípravě původních dat spustí `python exit25_archive.py` stažení dalších dní. Příkazy `python exit25_replay.py base` a `python exit25_replay.py new` přehrají obě skupiny. Příkaz `python exit25_review.py` ověří deníky včetně přesné shody původních vstupů a prodejů s dřívějším testem a připraví přehled.

## Hodinový směr trhu

[Přehled osmi trhů](reports/reversal/paper.html#hourly) zobrazuje směr za poslední uzavřenou hodinu. [Historické srovnání](reports/flow25/regime/index.html) odděluje popis trhu od pravidla pro obchodování. Za pokles se považuje ztráta BTC nejméně 0,40 % a současný pokles alespoň šesti z osmi párů včetně BTC. Růst má opačná znaménka se stejnými hranicemi. Ostatní situace řadíme do pohybu do strany. Smíšený vývoj může zahrnovat i výrazné pohyby jednotlivých párů.

Používáme poslední dostupnou uzavřenou čtvrthodinovou svíčku a svíčku uzavřenou o hodinu dříve. Při přehrávání zpřístupníme novou svíčku až minutu po uzavření. Živý přehled během první minuty čeká na potvrzení, data starší než 150 sekund označí jako neaktuální. Ukazatel nezadává žádné pokyny a je oddělený od již běžícího pětiminutového filtru účtu 25.

Simulace testuje zákaz nákupů v poklesu proti větvi s filtrem skutečných obchodů při limitech 30 a 60 minut. Ochranný prodej a cíl se nemění. Obchodované páry jsou ADA, LINK a DOGE. Dalších pět párů dodává pouze kontext. Každý den účet začíná znovu s 10 000 virtuálními USDT. Z původního vzorku máme dvanáct prvních dní měsíců roku 2026. Další vzorek tvoří první dny lichých měsíců roku 2025, tedy starší oddělená data. Jde o výběr podle dostupnosti knih. Celý rok ani běžný týden nepokrývá.

Kontrola znovu porovnává nákupy, prodeje, množství peněz a časy s původním deníkem. [Nezávislý přepočet z minutových svíček](reports/flow25/regime/minute-check.csv) potvrdil všech 1 632 kontrolovaných čtvrthodin ze 17 dní. Prosincový den roku 2026 neměl místní měsíční minutový archiv, a proto ho tento přepočet vynechal.

| Varianta s převahou aktivních kupujících | Původních 12 dní | Dalších 6 dní | Všech 18 dní | Ziskové obchody |
|---|---:|---:|---:|---:|
| 60 min | +4,56 | −1,05 | +3,51 | 19 z 38 |
| 60 min se zákazem v poklesu | +0,35 | −2,44 | −2,09 | 16 z 35 |
| 30 min | +6,38 | −4,07 | +2,31 | 19 z 38 |
| 30 min se zákazem v poklesu | +2,21 | −2,46 | −0,26 | 17 z 35 |

Částky jsou v USDT po nákladech. U žádné z těchto čtyř variant nedošlo během pozice k zaznamenané mezeře v knize příslušného páru. V pomocné kontrole bez filtru obchodů se jedna taková mezera vyskytla. Výsledek bez nákupů při poklesu zahrnuje i vstupy, které původně blokovala obsazená pozice nebo povinná přestávka.

**Rozhodnutí z 19. prosince 2026.** Hodinový zákaz nezapínáme. U obou limitů sice výsledek po zákazu klesl, po vynechání samotného 1. února 2026 by však vyšel o něco lépe. To je známka citlivosti na jednotlivé dny. Ponecháváme limit 60 minut. Jeho výsledek po vynechání nejlepšího dne činí −1,00 USDT, u 30 minut −1,12 USDT. Ani jeden limit zatím neposkytuje spolehlivý důkaz kladného výnosu.

V hodinové variantě bez zákazu skončilo při poklesu pět z osmi vstupů v zisku, při pohybu do strany čtrnáct z 25 a při růstu žádný z pěti. Poslední údaj je podnět pro nové měření na jiných datech. Pět historických vstupů nestačí pro zavedení opačného zákazu.

Po testu výstupů se pro doplnění archivů spustí `python regime25_archive.py`. Výpočty `python regime25_replay.py known` a `python regime25_replay.py check` spouštějte postupně. Následuje `python regime25_crosscheck.py` a `python regime25_review.py`. Historické procesy pro stažení a přehrávání těchto vzorků používají sníženou prioritu, aby nechaly prostor sběru dat.

## Podmínky nákupu

Základem je odraz po poklesu s převahou nákupních objednávek. Účet 25 navíc před vysláním virtuálního signálu vyžaduje následující podmínky.

1. Za posledních 60 sekund musí v USDT převažovat obchody iniciované kupujícími. Z [veřejného proudu Binance aggTrade](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#aggregate-trade-streams) se používají pouze již přijaté události s časem obchodu nejvýše rovným času knihy. Příznak `m=false` označuje nákup iniciovaný kupujícím. Po začátku či mezeře v pořadí musí uplynout minuta sledování. V okně musí být aspoň tři agregované obchody a nejnovější nesmí být starší než 15 sekund.
2. K dispozici musí být pětiminutová změna ceny BTC a alespoň pěti dalších párů. Používáme poslední dostupnou nákupní cenu v okamžiku rozhodnutí starou nejvýše pět sekund a cenu známou před pěti minutami.
3. Vstup se zamítne při současném poklesu BTC o alespoň 0,40 %, poklesu alespoň 75 % dostupných párů a poklesu mediánu alespoň o 0,30 %. Prahy jsou experimentální. Zamítnutí se zapisuje nejvýše jednou za minutu pro stejný trvající důvod a pár. Při změně podmínek je možný pozdější vstup.

Každá větev může mít jednu pozici a nejvýše tři nákupy za den UTC. Limit nákupu je 1,25 % hotovosti. Po uzavření pozice následuje 30 minut bez nového nákupu. Na každé straně simulujeme poplatek 0,10 % a rezervu na skluz 0,05 %. Po rozhodnutí čekáme alespoň sekundu na další knihu podle času burzy i lokálního času. Ochranný prodej při poklesu o 0,8 %, čistý cíl 1,5 % i časový limit 60 minut platí i při chybějícím toku obchodů, pokud máme čerstvou knihu.

## Jak měříme dřívější výstup

Při signálu účtu 25 a na pravidelných čtvrthodinových vzorcích sledujeme hypotetické obchody s rozpočtem do 125 USDT. Pět minut po naplnění vstupu u stále otevřené pozice rozdělíme simulaci na dvě větve. První se pokusí prodat v další způsobilé knize. Druhá pokračuje podle standardních pravidel. Trénink použije pouze dokončené dvojice bez přerušení knihy daného páru. Pokud chybí údaje při rozhodování nebo již nastal běžný výstup, dvojice se do tréninku nedostane.

Po půlnoci UTC se z dokončených dvojic za předchozích 60 dní sestaví model rozdílu čistých výsledků v poměru k ceně vstupu včetně nákladů. Používá průběžný výnos, podíl agresivních nákupů, převahu v knize, spread, změnu BTC, medián změn a podíl klesajících párů. Nejméně 24 různých hodin UTC musí obsahovat dokončené výsledky. Každá hodina dokončení má stejnou celkovou váhu napříč měnami. To omezuje vliv souběžných ztrát, ale nezaručuje nezávislost pozorování.

**Model nerozhoduje o prodeji.** Odhad se uloží před zjištěním výsledků. Přehled zvlášť hodnotí doporučení s očekávanou výhodou nad 0,10 % na signálech vstupu účtu 25. Vzorky mohou být souběžné a nepostihují změnu dalších vstupů po dřívějším prodeji. Výsledek portfolia lze posoudit až v samostatné simulaci s těmito prodeji.

## Reakce altcoinů na bitcoin

[Samostatný historický test bodu 5](reports/flow25/lead/index.html) zkouší nákupy po minutovém pohybu BTC. Vstupy účtu 25 se tím nemění. Od ledna 2022 do listopadu 2026 prošlo kontrolou 1 783 dní. Dva dny vyřazujeme kvůli neúplným datům a deset dalších kvůli [neshodám s patnáctiminutovými svíčkami](reports/flow25/lead/differences.csv). Kontrola vyžaduje shodu cen, obratu a objemu zahájeného kupujícími na všech osmi párech.

Při pohybu BTC alespoň o 0,20 % a převaze alespoň 55 % obratu v jeho směru vybíráme nejpomalejší souhlasně reagující měnu včetně nulové změny. Musí zaostávat alespoň o 0,10 procentního bodu. Nejrychlejší měna musí dosáhnout alespoň změny BTC v jeho směru. Shody rozhoduje pořadí ETH, BNB, SOL, XRP, ADA, LINK, DOGE. Mezi 00.30 a 22.30 UTC přijímáme první tři vyhovující signály za den s odstupem alespoň 100 minut, společně pro oba směry. Každý účet pouze nakupuje a následně prodává.

Při růstu BTC v 1 734 úplných trojicích se rozdíl mezi zaostávající a nejrychlejší měnou během minuty před nákupem zmenšil v průměru o 0,0151 procentního bodu. Během následujících pěti minut vyšel rozdíl výnosů +0,0028 procentního bodu s orientačním 95% intervalem od −0,0180 do +0,0222. Výpočet opakuje výběr celých kalendářních týdnů se signály 2 000krát. Chybějící budoucí ceny vyřazují trojici pouze z měření cenových změn. Simulace účtů využívá všech 1 736 příležitostí k nákupu po růstu. Počet uskutečněných nákupů se liší podle obratu.

| Nákup po růstu BTC | Obchody | Hrubě v USDT | Náklady v USDT | Čistě v USDT |
|---|---:|---:|---:|---:|
| Zaostávající měna | 1 731 | +58,58 | 623,50 | −564,92 |
| Nejrychlejší měna | 1 733 | +69,12 | 624,29 | −555,16 |
| BTC | 1 736 | +12,51 | 629,62 | −617,11 |

Každý účet začínal s 10 000 USDT. Používáme simulaci z `ws_minutes.py` se zpožděním jedné minuty, poplatkem 0,10 % a skluzem 0,05 % na každé straně. Při 195 z 1 731 obchodů zaostávající měny přesáhl nákup nebo prodej 1 % skutečného minutového obratu. Plnění může být optimistické. V období 2022–2024 tato varianta ztratila 399,95 USDT a od ledna 2025 do listopadu 2026 dalších 164,97 USDT. Období už byla použita v dřívějším výzkumu. Test nedokáže posoudit reakce v řádu sekund ani hloubku knihy.

Příkaz `python lag25.py` načte místní měsíční archivy 1m a 15m. Následný `python lag25_review.py` ověří párování, časy a účetnictví, poté vygeneruje přehled s oběma směry a citlivostí na zpoždění a skluz. Testy spustí `python -m unittest -q test_lag25`.

## Velikost pozice podle volatility

[Přehled bodu 7](reports/flow25/sizing/index.html) porovnává tři oddělené virtuální účty. První nakupuje nejvýše za 1,25 % hotovosti, druhý za 0,9375 % a třetí mění limit podle volatility. Při signálu počítáme odmocninu součtu čtverců 14 posledních minutových logaritmických výnosů. Do hodnoty 0,8 % platí plný limit. Nad ní se limit násobí podílem 0,8 % a naměřené volatility. Při volatilitě 1,6 % tak klesne na 0,625 % hotovosti. Jde o výzkumné nastavení, nikoli odhad maximální možné ztráty.

### Objednávková kniha

Na 18 samostatných dnech s počáteční hotovostí 10 000 USDT jsme přehráli variantu účtu 25 s filtrem toku obchodů a hodinovým limitem na ADA, LINK a DOGE. Pro každou minutovou hranici bereme poslední dostupnou nejlepší nabídku nákupu starou nejvýše 15 sekund. Limit se stanoví před nákupem, skutečné plnění dál omezuje hloubka knihy. Každá varianta přehrává vlastní vstupy a výstupy včetně poplatků a skluzu. Původních 38 obchodů se shoduje s dřívějším testem.

| Limit | Čistý výsledek v USDT | Nejhorší den | Bez nejlepšího dne |
|---|---:|---:|---:|
| 1,25 % | +3,51 | −2,88 | −1,00 |
| 0,9375 % | +2,64 | −2,16 | −0,74 |
| Podle volatility | +2,13 | −2,88 | −2,37 |

Volatilita snížila limit ve třech případech. Všechny tři nákupy vydělaly. Na vzorku tří zásahů nelze odhadnout, zda by pravidlo snižovalo ztráty v jiných obdobích. Do běžících účtů jsme ho nezapojili.

### Delší kontrola bez knihy

Od ledna 2022 do listopadu 2026 jsme použili 1 783 dní po vyřazení neúplných nebo rozporných archivů. Zůstatek od 10 000 USDT navazuje mezi dny. Minutový test osmi měn simuluje odraz s nejméně 55 % obratu zahájeného kupujícími a měří volatilitu ze zavíracích cen. Knihu, její převahu ani přesný okamžik plnění z těchto dat nelze zjistit. Výsledky nelze přičíst účtu 25.

Při minutovém zpoždění vzniklo v každé variantě 5 167 obchodů. Plný limit ztratil 1 654,56 USDT, pevný nižší limit 1 280,15 a proměnlivý limit 1 585,19. Proměnlivý limit se snížil 899krát. U 717 obchodů této varianty nákup nebo prodej přesáhl 1 % skutečného obratu minuty a plnění může být optimistické.

Pro rozlišení vlivu celkové velikosti nákupů a jejich načasování přepočítáváme výsledek pevné varianty na stejný součet nákupních částek jako u proměnlivé. Rozdíl proti pevnému nižšímu limitu vychází +4,97 USDT s orientačním 95% intervalem od −18,21 do +25,91. Po přepočtu podle součtu nákupních částek násobených volatilitou vychází −81,16 USDT. Druhé měřítko je jen přibližný ukazatel rizika. Oba přepočty využívají konečné součty a slouží pouze k vyhodnocení. Intervaly vznikají ze 2 000 párových výběrů celých kalendářních týdnů u minutových dat a jednotlivých dní u knihy.

Příkaz `python sizing25_replay.py` vytvoří výsledky z místních archivů knihy a obchodů. Příkaz `python sizing25_minutes.py` používá kalendář kontroly z `lag25.py`. Příkaz `python sizing25_review.py` ověří průběh účtů, časy cen a shodu s původní variantou z `regime25_replay.py`. Výstup obsahuje [obchody s knihou](reports/flow25/sizing/book-orders.csv), [minutové obchody](reports/flow25/sizing/minutes-orders.csv) a [přepočty](reports/flow25/sizing/effects.csv). Testy spustí `python -m unittest -q test_sizing25`.

## Nákupní podpora na stejných cenách

[Přehled bodu 8](reports/flow25/support/index.html) dovoluje pro každý nákup původní varianty rozbalit pět cenových úrovní. Výchozí strategie používá filtr toku obchodů s hodinovým limitem. Porovnáváme ji se dvěma změnami na 18 izolovaných dnech pro ADA, LINK a DOGE.

Přibližně 34 sekund před signálem vezmeme pět nejlepších nákupních cen. Čtyři sekundy před signálem ověříme jejich množství mezi dvaceti nejlepšími cenami. Oba snímky musí být z příslušné hranice nebo z nejvýše dvou sekund před ní. Při mezeře přes tři sekundy se měření začne znovu. Množství pod nejnižší sledovanou cenou na konci okna zůstává neznámé.

Pro každou cenu zvlášť započítáme jako zachovaný nejvýše původní objem. Pokles na této ceně mohou vysvětlit prodeje zahájené prodávajícími. Při odečítání těchto prodejů přidáváme na obě strany okna jednu sekundu kvůli časovému rozdílu mezi aktualizací knihy a obchodem. Žádný takový prodej nesmí být mladší tří sekund v okamžiku signálu. Zbytek je nevysvětlený úbytek. Objem lze doplnit novými příkazy a z jednotlivých cen nelze určit totožnost ani úmysl obchodníků.

| Varianta | Obchody | Ziskové | Čistě v USDT | Bez nejlepšího dne |
|---|---:|---:|---:|---:|
| Původní vstupy | 38 | 19 | +3,51 | −1,00 |
| Vynechat při nevysvětleném úbytku alespoň 50 % | 38 | 18 | +1,96 | −2,54 |
| Vyžadovat potvrzenou podporu | 24 | 10 | +2,98 | −0,18 |

Potvrzená podpora znamená, že prodeje na sledovaných cenách uvnitř okna bez časové rezervy dosáhly alespoň 5 % původní hodnoty a na stejných cenách zůstalo alespoň 50 %. Při zamítnutí se daná měna na minutu vynechá. Každý účet počítá samostatná plnění. Přísná varianta měla 10 společných signálů s původní strategií za +8,16 USDT a 14 dalších za −5,18. Toto zpětné rozdělení teprve navrhuje hypotézu pro další test.

Příkaz `python support25_replay.py` přehraje místní knihy a obchody. Příkaz `python support25_review.py` ověří časové hranice, přiřazení prodejů z původních archivů a shodu základních plnění s dřívějším testem `regime25_replay.py`. Vytvoří přehled, [signály](reports/flow25/support/checks.csv) a [obchody](reports/flow25/support/orders.csv). Volitelný `python support25_probe.py` měří veřejná data 95 sekund bez změny účtů. Po něm opakujte generování přehledu pro zobrazení poslední zkoušky. Do živé zkoušky přijímáme jen čerstvá data včetně alespoň jednoho obchodu v posledních třech sekundách. Překrývající se měření nejsou nezávislé vstupy. Filtry neřídí žádný z běžících účtů.

## Kvalita a uchování dat

Příkaz `python coverage25.py` čte databáze účtů 23 až 25 pouze pro čtení a aktualizuje [souhrn](reports/flow25/coverage/summary.csv), [překrývající se výpadky](reports/flow25/coverage/episodes.csv) a [mezery jednotlivých párů](reports/flow25/coverage/intervals.csv). Výpočet zahrne jen společný interval dostupný pro všechny tři účty a všech osm měn za posledních sedm dní. Výstup je jednorázový a obsahuje datum a čas UTC. Vyhodnocuje rozestupy nad 15 sekund mezi uloženými přibližně pětisekundovými snímky. Překrývající se intervaly se spojují. Rozpětí měří čas mezi vzorky, nikoli přesnou nedostupnost připojení. Do mezer se promítají i plánované restarty. Na chybějící data na konci sledování upozorňuje stáří nejstaršího posledního snímku.

Pro BTC a ETH se načítá [úvodní snímek knihy](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#order-book) s 1 000 úrovněmi na každé straně. Při poklesu pod 500 známých úrovní se zkusí obnova s nejméně 15sekundovým odstupem. Na ostatních párech zůstávají parametry 500 a 220 úrovní. Přepnutí vyžaduje shodu obou knih na stejném ID ve 100 nejlepších úrovních na každé straně. Staré knihy a mezery se nedoplňují odhadem.

Proces `paper25` používá [společný plánovač](README.md), vlastní data v `data/flow25.sqlite3` a [deník účtu](reports/flow25/trades.csv), [kontroly](reports/flow25/control.csv) a [posledních 2 000 porovnání](reports/flow25/exits.csv). Po restartu ponechá pozice, zruší čekající nákupy a vyřadí nedokončené dvojice. Záznamy o vzorcích a signálech obsahují agregované údaje. Neskladují celý proud obchodů.

Ověření proběhne příkazy `python -m unittest -q test_paper25` a `node --test test_ws_refresh.cjs test_ws_flow.cjs`. Příkaz `node ws_feed.cjs --flow --probe-refresh` krátce otestuje připojení k veřejným datům bez virtuálních nákupů.
