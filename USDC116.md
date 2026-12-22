# Cena a množství dostupné k nákupu

**Dostupnou částku umíme odhadnout lépe než z historického průměru dané měny. Žádná ze tří variant nedosáhla zisku.** Na virtuálních účtech se nic nemění.

## Co jsme srovnali

Na 414 již zkoumaných dnech jsme porovnali tři postupy. Každých pět minut od půlnoci do 19.30 UTC model vyhodnotil osm měn vůči USDC. Vybral nejvyšší kladný odhad, pokud byl účet volný. Každá varianta prošla stejnou simulací s limitem 125 USDC a nejvýše 1,25 % hotovosti, s ochranným výstupem při propadu o 3 % a plánovaným prodejem za čtyři hodiny.

1. Cenový model při hodnocení návrhů předpokládá plný nákup.
2. Druhá varianta počítá s odhadovanou částkou dostupnou k nákupu. Změní se tím pořadí příležitostí.
3. Hlavní varianta navíc učí předpověď ceny s větší vahou historických případů, ve kterých se podařil větší nákup. Skutečné budoucí plnění do rozhodnutí nevstupuje.

Každá z pěti časových etap má čtyři vlastní modely LightGBM. Dva předpovídají výnos, třetí podíl vyplněného pokynu a čtvrtý pravděpodobnost, že růst ceny překoná běžné náklady. Poslední odhad slouží pouze ke kontrole. Vstupy zahrnují 107 charakteristik včetně objemu, toku obchodů a dostupných dat z knihy objednávek. Po tréninku následuje 60 dní ke kalibraci, na obou hranicích je jednodenní mezera.

## Výsledky při běžném plnění

Pro každé období začíná samostatná simulace s 10 000 USDC. Částky zahrnují poplatky i skluz. Každé provedení jsme přepočítali z jednotlivých transakcí. Částky nákupů při běžné simulaci navíc souhlasí s výpočtem z minutových objemů.

| Metoda | 1. 11. 2025 až 31. 3. 2026 | 1. 4. až 19. 12. 2026 |
|---|---:|---:|
| Pouze předpověď ceny | −105,69 USDC | −37,82 USDC |
| Cena a odhad nakoupené částky | −102,46 USDC | −60,15 USDC |
| Navíc vážení při tréninku | −139,97 USDC | −46,17 USDC |

Hlavní varianta provedla 638 a 136 nákupů. Už před náklady ztratila 15,64 a 13,07 USDC. Při zpoždění na tři minuty skončila po nákladech na −131,27 a −38,85 USDC. Při zhoršené likviditě na −181,91 a −58,90 USDC. Po vynechání tří nejlepších dní při běžném plnění na −174,59 a −66,10 USDC. Intervaly rozdílu proti oběma srovnávacím variantám zahrnují nulu.

## Co model skutečně předpovídá

Průměrná absolutní chyba odhadu nakoupené částky počítaná přes všechny uvažované pokyny klesla ve starším období z 37,82 na 23,16 USDC a v novějším z 27,70 na 20,55 USDC. Srovnáváme s průměrem pro danou měnu za předchozí kalibrační období. Odhadujeme plnění podle pravidel simulace, která dovolují použít jen část objemu uskutečněných obchodů na trhu. Skutečné plnění na burze může být jiné.

V novějším období se u 2 007 kladně hodnocených vítězů hlavní varianty cena v průměru zvýšila o 0,136 %. Běžný model nákladů vyžaduje 0,30045 %. Průměrná předpověď nákupu činila 89,31 USDC a simulace 89,44 USDC. Tyto průměry zahrnují překrývající se návrhy i při obsazeném účtu.

Pravděpodobnost se vztahuje k růstu mezi objemově váženými cenami vstupní a výstupní minuty přes hranici nákladů. Při prázdné minutě se přenese poslední cena. Ochranný prodej či částečné plnění mohou výsledek konkrétního pokynu změnit. Brierova chyba v novějším období klesla z 0,22487 na 0,22291. Ve starším období byl rozdíl neprůkazný.

## Kontrola vysokých pravděpodobností

Znovu jsme vypočítali všech 778 320 předpovědí pravděpodobnosti z uložených modelů. Dodatečný průzkum ukázal 2 294 případů s odhadem nejméně 60 %. Průměrný odhad činil 63,49 %, hranici růstu ceny překonalo 70,31 % případů, při stejné váze dní 62,68 %. Bez 5. prosince s 1 233 případy to bylo 72,38 %.

Všechny tyto případy pocházejí z pouhých 12 dní poslední etapy. Před říjnem 2026 model nikdy nepřekročil 52,8 %. Pevná hranice 60 % by dříve neposkytla žádné obchody. Hranici jsme zkoumali až po výpočtu, při rozhodování ji žádný účet nepoužil. Další test má smysl zaměřit na to, zda vyšší pravděpodobnost přináší vyšší čistý výsledek i v rámci jednotlivých starších etap při zohlednění velikosti zisků a ztrát.

## Reprodukce

Na místních ověřených datech ve virtuálním prostředí postupně spustit `separate116.py`, `score116.py` a `reliability116.py`. Plán je v `plan116.json`. Ve složce `reports/separate116` jsou modely, `fit.json`, `result.json`, `orders.csv`, `daily.csv`, `calibration.csv` a `audit.json`. Testy spustí `python -m unittest test_separate116`.
