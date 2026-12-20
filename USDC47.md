# USDC · Načasování nákupu BTC

20. prosince 2026 · Binance Spot · pouze virtuální obchody

**Rozhodnutí.** Obě varianty zůstávají výzkumné. Nejvyšší skóre nezachytilo dostatečný růst ceny BTC. Přidání dat z futures v tomto testu přesnost nezvýšilo. Žádné skutečné pokyny ani pozice na futures nevznikly.

## Pokusy 45 a 46

Výchozích 10 000 USDC, jedna pozice do 125 USDC a současně do 1,25 % hotovosti. Rozhodnutí přichází každou čtvrthodinu podle uzavřených svíček. Nakoupit lze pouze BTC, ostatní měny popisují situaci na trhu. Prodej se řídí pravidly [pokusu 40](USDC40.md) včetně uzavření pozice do půlnoci UTC. Poplatek v modelu činí 0,10 % za každou stranu, skluz 0,05 %. Testované období od ledna 2025 do listopadu 2026 už bylo použito při vývoji.

Model 45 se na začátku každého měsíce učí předpovídat pohyb ceny mezi vstupem a výstupem na BTC/USDC. Při učení i při rozhodnutí jej vyjadřuje v násobcích průměrného rozpětí posledních 14 svíček (ATR), s minimem 0,10 %. Větší realizované nákupy mají při trénování vyšší váhu. Trénovací okno pokrývá nejvýše 365 dní, poslední den před hodnoceným měsícem zůstává vynechaný. Skóre je očekávaný čistý výsledek vztažený k utracené částce. Při nulovém či záporném odhadu se nenakupuje.

Model 46 navíc používá rozdíl cen BTC na trhu futures a spotu vůči stejné měně USDT, jeho změnu a poměr obratu a agresivních nákupů za 5, 15 a 60 minut. Srovnávací spotové ceny jsou z našeho archivu. [Veřejný archiv Binance](https://github.com/binance/binance-public-data#futures) poskytl 32 měsíčních souborů BTCUSDT USD-M za duben 2024 až listopad 2026. Celkem 59 321 864 bajtů a 1 402 560 minut. U každého souboru jsme ověřili kontrolní součet, časovou návaznost, ceny a objemy. Ve 126 minutách futures nebyl obchod. Nové vstupy končí celou minutu před rozhodnutím. Pokud v posledních 61 použitých minutách některý trh neměl obchody, danou příležitost vynecháme. V hodnoceném období vypadlo 19 z 65 706 čtvrthodin. Žádná z nich neměla u modelu 45 kladné skóre. Opakování původního výpočtu vytvořilo shodný soubor předpovědí.

| BTC/USDC | Obchody | Vstupní dny | Čistý výsledek | Leden až listopad 2026 | Bez tří nejlepších dní | Maximální propad |
|---|---:|---:|---:|---:|---:|---:|
| 45 základ | 47 | 23 | −14,77 | −1,69 | −23,38 | 0,24 % |
| 45 prodleva 3 minuty | 47 | 23 | −18,21 | −1,94 | −24,88 | 0,25 % |
| 45 vyšší náklady | 47 | 23 | −26,07 | −2,43 | −33,54 | 0,31 % |
| 46 základ | 53 | 25 | −23,09 | −3,80 | −32,24 | 0,29 % |
| 46 prodleva 3 minuty | 53 | 25 | −27,26 | −4,54 | −34,94 | 0,32 % |
| 46 vyšší náklady | 53 | 25 | −35,68 | −4,68 | −43,39 | 0,39 % |

U modelu 45 přinesly pohyby cen +2,78 USDC před náklady, u modelu 46 to bylo −3,27 USDC. Při použití stejných vah na BTC/USDT oba scénáře v základu také prodělaly (−20,24 a −23,46 USDT). Samostatný přepočet z původních minutových archivů potvrdil 318 a 321 uskutečněných obchodů napříč oběma měnami a třemi variantami nákladů. Žádný scénář nesplnil podmínky.

### Byly okamžiky nákupu výjimečné?

Pro každou kladnou předpověď porovnáváme simulovaný výsledek BTC se stejnou čtvrthodinou v předchozích 28 dnech. Druhá kontrola vybírá sedm z nich s nejpodobnějším ATR. Hypotetické příležitosti se mohou překrývat. V tabulce uvádíme průměr na plánovanou částku v bazických bodech. Jeden bod je 0,01 %.

| Model | Kladná skóre | Čistý výsledek | Stejná denní doba | Podobná kolísavost | Rozdíl proti podobným dnům |
|---|---:|---:|---:|---:|---:|
| 45 | 133 | −40,79 | −28,73 | −32,46 | −8,33 |
| 46 | 144 | −47,72 | −29,52 | −33,08 | −14,64 |

U rozdílu proti podobným dnům zasahuje rozpětí 2,5. až 97,5. percentilu při opakovaném výběru 28denních bloků na obě strany nuly. Zvláště v roce 2026 byly signály řídké. U modelu 45 jich bylo pět ve třech dnech. Z tohoto období nelze vyvozovat stabilní účinek.

Na 65 644 společných příležitostech s alespoň částečným plněním činila průměrná absolutní chyba odhadu hrubého pohybu vážená podle plnění 37,42 bodu u modelu 45 a 37,43 bodu u modelu 46. Prostá předpověď nulové změny měla chybu 37,31 bodu. V nejvyšší desetině skóre odhadoval model 46 růst o 10,17 bodu před náklady, simulace vykázala pokles o 1,26 bodu.

[Plán 45](plan45.json) · [Plán 46](plan46.json) · [Archiv futures](data/futures46/manifest.json) · [Výsledky 45](reports/timing45/simulation.csv) · [Výsledky 46](reports/pressure46/simulation.csv) · [Kontrola času 45](reports/timing45/timing.csv) · [Kontrola času 46](reports/pressure46/timing.csv) · [Porovnání chyb](reports/pressure46/errors.csv)

## Pokus 47 · Ověření nákladů na druhém týdnu

V archivu za 8. až 14. listopad 2026 jsou všechny soubory. Kontrolou prošlo 1 305 z 1 344 hodinových knih, všech 56 denních archivů obchodů, 56 denních archivů agregovaných obchodů i 56 kontrol prvních hodin. Používáme jen souvislé úseky s ověřenými daty. Na rozběh mediánu je povolen poslední den prvního týdne. Výsledky níže obsahují pouze druhý týden.

Z 5 376 čtvrthodin na osmi párech prošlo dvojím přepočtem nákupní knihy po minutové prodlevě 5 123 záznamů. Z toho u 5 013 známe i stav před rozhodnutím, dřívější náklady páru a plnění po dalších 15 minutách. Výpočet zahrnuje poplatek 0,10 % za každou stranu a průchod viditelnými cenami pro nákup za 125 USDC. Pohyb ceny před vstupem a zmizení objednávek před jejich provedením nejsou v odhadu zahrnuty.

| Průměrná absolutní chyba v bazických bodech | První týden | Druhý týden |
|---|---:|---:|
| Pevný odhad pokusu 40 | 8,48 | 8,26 |
| Poslední známá kniha | 0,40 | 0,48 |
| Medián páru za předchozích 24 hodin | 0,32 | 0,40 |

Medián měl ve druhém týdnu nejnižší chybu celkově, po všech osmi párech i po všech sedmi dnech. Průměrná modelová nákladová hranice činila 21,83 bodu, pro BTC 20,05 a pro ADA 27,08 bodu. Dva týdny zatím nestačí ke snížení nákladů v dlouhém testu. Při dodatečném přepočtu stejného množství BTC za stejné časové ceny, s nulovým skluzem a jen s poplatky vychází model 45 na −8,92 USDC a model 46 na −16,48 USDC. Jde o citlivost již provedených simulací, bez nového výběru obchodů.

Přepočet [pokusu 41](reports/book41/comparison.csv) za oba týdny nyní pokrývá 24 z 26 obchodů modelu 40 v šesti dnech. Dva chybějí kvůli mezerám. Minutový model na shodných obchodech utratil 1 298,65 USDC a prodělal 11,78 USDC. Přepočet knihy na stejnou částku ukázal −10,47 USDC. Při původně zamýšleném objemu 2 984,38 USDC vyšel −15,56 USDC. Velikost plnění má na ztrátu větší vliv než samotné zpřesnění ceny.

[Plán 47](plan47.json) · [Porovnání po párech a dnech](reports/block47/errors.csv) · [Porovnatelné okamžiky](reports/block47/matched.csv) · [Kontroly souborů](reports/block47/result.json)

**Další směr.** Zachovat medián jako kontrolní odhad nákladů. Před další změnou předpovědi ověřit na totožných nákupech, jestli výstup po dvou klesajících svíčkách předčasně ukončuje větší pohyb. Zkusit jedinou alternativu s pohyblivou hranicí podle volatility, zachovat uzavření během dne a do porovnání zahrnout i otevření dalších obchodů po změně doby držení.

### Opakování výpočtů

Příkaz pro archiv stáhne pouze chybějící veřejné soubory. Ověření týdne předpokládá existující panel z [pokusu 43](USDC44.md) a dokončené první dva bloky historie USDC.

```powershell
python futures46.py
.\.venv\Scripts\python.exe timing45.py
python review45.py
.\.venv\Scripts\python.exe pressure46.py
python review46.py
python book41.py
python block47.py
```
