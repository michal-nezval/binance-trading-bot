# Proč zůstala simulace USDC ve ztrátě

20. prosince 2026 · Binance Spot · výhradně virtuální obchody

**Rozhodnutí.** Ponechat stávající účty beze změny. U pokusu 31 je průměrný pohyb při výstupu menší než odhadované náklady. U pokusu 34 nepomohlo započítat ochranný prodej už při učení. První dva dny knihy z pokusu 35 ukazují rozdíly v nákladech mezi páry. Pro závěr o ziskovosti potřebujeme knihu přímo z okamžiků obchodů.

## Pokus 33 · Výhled versus prodej

Přepočet znovu vytvořil 169 obchodů USDC a 172 obchodů USDT od ledna 2025 do listopadu 2026. U každého souhlasí měna, čas, důvod prodeje, ceny, náklady a výsledek. Počáteční kapitál každého účtu byl 10 000 jednotek příslušné měny. Jedna pozice má nejvýše 1,25 % kapitálu.

| Stejné simulované vstupy | Odhad | Průměr pohybů za 1, 4, 12 a 24 hodin | Pohyb při prodeji | Pohyb při prodeji vážený vklady |
|---|---:|---:|---:|---:|
| USDC | +0,675 % | +0,506 % | +0,250 % | +0,224 % |
| USDT | +0,642 % | +0,353 % | +0,002 % | +0,007 % |

Hodnoty jsou hrubé změny ceny. Původní hranice pokrytí poplatků a skluzu činí přibližně 0,300 %. Při stejných velikostech a cenách 169 obchodů se výsledek překlápí kolem 0,224 % souhrnných nákladů vyjádřených jako potřebný růst ceny. Z průměru pohybů ve čtyřech horizontech nelze odvodit zisk při delším držení. Pozice se mohou překrývat a změna okamžiku prodeje mění i dostupné nákupy.

**Oprava dřívějšího přehledu.** V lednu a únoru 2025 se vynuloval koeficient pro rozdíly mezi měnami. Nad hranicí nákladů tak vzniklo 197 shod všech osmi skóre na USDC. Simulátor volí při shodě první měnu v pořadí, tedy BTC. Starší statistika sledovala původního vítěze. Po opravě je z 2 064 signálů měřitelných 2 060 a průměr skutečných pohybů je +0,504 % místo původních +0,700 %. Tabulky výsledků a obchodů mají po přepočtu stejné kontrolní součty jako před opravou.

[Plán](plan33.json) · [Rozpad podle důvodu a měny](reports/attribution33/summary.csv) · [Jednotlivé obchody](reports/attribution33/USDC-entries.csv) · [Výběr signálů](reports/attribution33/selection.csv)

### Objem a neprodaná část

U všech 338 oken z veřejných sekundových svíček Binance souhlasí ceny a objemy s minutovou historií. Pro každou stranu simulace čeká minutu od rozhodnutí a využije jen podíl skutečného objemu ve stejném směru. Cena je odhad z průměru obchodů v sekundě váženého objemem. Při nákupu se čeká na plnění nejvýše 60 sekund, při prodeji 180 sekund. Rozpočet i čas rozhodnutí zůstávají stejné. Jde o přecenění již zvolených pokynů. Po částečném nákupu se další rozhodnutí znovu nepočítají.

| Scénář | Plné nákupy | Částečné | Bez nákupu | Vloženo celkem | Nedokončené prodeje po 3 min | Po doprodeji |
|---|---:|---:|---:|---:|---:|---:|
| 1 % objemu, skluz 0,05 % na stranu | 141 | 28 | 0 | 18 874,55 | 13 | −7,40 USDC |
| 0,5 % objemu, skluz 0,15 % na stranu | 125 | 44 | 0 | 17 490,70 | 23 | −46,93 USDC |

V obou případech se počítá poplatek 0,1 % na každé straně. V základním scénáři dvě částečná plnění nedosáhla 10 USDC, ve ztíženém jich bylo pět. Jsou vedená jako části většího pokynu. Při původně naplánovaném nulovém ocenění neprodaných zbytků je rozdíl hotovosti −564,56 a −1 055,39 USDC. Zbytky oceněné poslední cenou po nákladech představují 557,16 a 1 008,91 USDC. Pouhý rozdíl hotovosti proto výrazně nadhodnocuje ztrátu.

Doplňková kontrola pokračuje v prodeji podle minutového objemu maximálně hodinu a vždy jen před příštím vstupem. Všechny pozice se uzavřely za nejvýše dalších 11 a 13 minut. Výsledek stále závisí na předpokladech o plnění.

[Souhrn](reports/attribution33/execution.csv) · [Sekundové plnění](reports/attribution33/seconds.csv) · [Ocenění zbytků](reports/attribution33/inventory.csv) · [Doprodeje](reports/attribution33/unwind.csv)

## Pokus 34 · Ochranný prodej při učení

Při měsíční opravě výhledů jsme výnosy vzdálenějších horizontů nahradili výnosem při prvním dostupném ochranném výstupu po poklesu o 3 %. Používají se pouze uzavřené čtvrthodiny, dostupná plnění a předchozí známé výsledky. Váhy původního modelu, prodejní pravidla a ostatní podmínky zůstaly stejné.

Na USDC proběhlo 43 obchodů během 28 vstupních dní. Výsledek −30,41 USDC je o 14,81 USDC horší než u pokusu 31. Při tříminutovém zpoždění vychází −35,48 USDC a při zvýšených nákladech −9,58 USDC. Žádná ze šesti kombinací trhu a scénáře neprošla všemi požadavky.

[Plán](plan34.json) · [Výsledky](reports/risk34/simulation.csv) · [Měsíční koeficienty](reports/risk34/calibration.csv)

## Pokus 35 · Snímky knihy objednávek

Za 1. a 2. listopad 2026 jsme každých 15 minut, vždy minutu po začátku intervalu, změřili cenu okamžitého nákupu a prodeje 125 USDC ve stejném snímku. Započtena je viditelná hloubka, rozpětí a poplatek 0,1 % v každém směru. Výpočet nepřidává další skluz. Zohledňuje pouze změny, které do rozhodného okamžiku dorazily poskytovateli. Z 1 536 měření odpadlo 52 kvůli vyřazeným úsekům a 5 kvůli zastaralým cenám. Všech 1 479 zbývajících snímků mělo pro danou částku dost objemu.

Medián potřebného růstu ceny k pokrytí nákladů byl 0,209 %, 95. percentil 0,254 %. U BTC vyšel medián 0,200 %, u ADA 0,253 %. Jen ADA přesáhla původní hranici 0,30045 %, celkem ve 44 ze 170 použitelných snímků tohoto páru. Výpočet nezahrnuje pohyb během doručení pokynu. Pravidelné měření nezachycuje nutně podmínky při prudkém pohybu, kdy se objevují nákupní signály a ochranné prodeje. Hranici proto zatím zachováváme.

[Podle měn](reports/depth35/summary.csv) · [Měření](reports/depth35/probes.csv) · [Ověřené hodinové soubory](reports/depth35/inputs.json)

### Reprodukce

```powershell
.\.venv\Scripts\python.exe adjust31.py
.\.venv\Scripts\python.exe audit33.py
python windows33.py
python fills33.py
python unwind33.py
.\.venv\Scripts\python.exe risk34.py
python depth35.py
python -m unittest test_risk34 test_depth35
```

Pro doplnění chybějících sekundových oken slouží přepínač `--download` u `windows33.py`.
