# Poznáme výrazný čtyřhodinový výsledek a jeho směr?

**Rozpoznání velikosti se podařilo. U směru chybí přesvědčivá výhoda a na účtu zisk.** Oba modely zůstávají ve vývoji bez napojení na obchodování.

## Co jsme měřili

Z 539 dní od 29. 6. 2025 do 19. 12. 2026 jsme získali 1 013 320 situací. Každých pět minut od 00.00 do 19.30 UTC lze zvažovat osm spotových párů USDC. Simulujeme pokyn na 125 USDC, výstup za čtyři hodiny nebo po aktivaci 3% ochrany. Výrazný výsledek znamená zisk nebo ztrátu alespoň 1,25 USDC po nákladech. Nevyplněný vstup má nulu, neprodaný zůstatek se odepisuje. Měříme výsledek pokynu, který ovlivňují i náklady a dostupná likvidita. Samotné ceně takový výsledek přímo neodpovídá.

Ve třech čtvrtletních kolech jsme na starších datech trénovali dvojice modelů LightGBM. První odhaduje pravděpodobnost výrazného výsledku, druhý pravděpodobnost zisku za podmínky, že je výsledek výrazný. Odhady převádíme na očekávaný čistý výsledek pomocí průměrů pro velkou ztrátu, střed a velký zisk. Ke kalibraci a průměrům slouží dalších 60 dní před testem. Na každé hranici je jeden den vynechán. Srovnáváme stejný postup se 112 vstupy včetně údajů z knihy objednávek a se 107 vstupy po odebrání pěti denních ukazatelů BTC. Zůstávají i krátkodobé ukazatele BTC.

## Výsledky od 1. 4. do 19. 12. 2026

Z 494 440 možností mělo 54 383 výrazný výsledek (11,0 %). Mezi 49 444 nejvýše hodnocenými podle pravděpodobnosti velikosti jich bylo 41,1 % s denními ukazateli BTC a 41,5 % bez nich. Tato desetina slouží pouze ke kontrole řazení. Situace se překrývají, žádné jejich výnosy nesčítáme jako zisk účtu.

| Chyba pravděpodobností podle Briera, méně je lépe | Četnost z kalibrace | S denními daty BTC | Bez pěti denních údajů |
|---|---:|---:|---:|
| Velikost u všech možností | 0,10185 | 0,08076 | 0,07940 |
| Směr u výrazných výsledků | 0,22763 | 0,22760 | 0,22501 |

U varianty bez denních údajů vychází 95% interval zlepšení proti četnosti pro velikost +0,01587 až +0,03044 a pro směr −0,00064 až +0,00603. Používáme 5 000 výběrů 28denních bloků se zachováním všech měn v daném dni. Interval pro směr zahrnuje nulu. Testovací období jsme používali už v předchozích studiích. Intervaly nezohledňují výběr z mnoha pokusů.

## Virtuální účet

Účet začíná s 10 000 USDC. Když nic nedrží, vybere nejvyšší kladný odhad. Pokyn má limit 125 USDC a nejvýše 1,25 % hotovosti. Plnění ověřujeme ještě druhým výpočtem z transakcí. S denním kontextem nevyšel žádný kladný odhad. To nesplňuje minimum 30 aktivních dní.

Bez pěti denních údajů se uskutečnilo 60 obchodů ve 27 dnech, všechny v říjnu až prosinci. Ziskových bylo 25, ochranný výstup se spustil 12krát. Hrubý výsledek +1,96, poplatky 14,34 a skluz 7,17 daly čistých −19,55 USDC (−0,195 %). Největší propad hodnoty účtu byl 0,314 %.

| Plnění bez denních údajů BTC | Čistý výsledek v USDC | Po vynechání tří nejlepších dní |
|---|---:|---:|
| Běžné | −19,55 | −33,02 |
| Zpoždění tři minuty | −9,55 | −20,36 |
| Nižší likvidita a vyšší skluz | −31,56 | −43,68 |

## Kde se model spletl

U stejných 60 pokynů porovnáváme odhad s přesně stejným limitem 125 USDC, jaký používá trénink. Na účtu se limit mírně snižuje při poklesu hotovosti.

| Kategorie | Odhad počtu | Skutečný počet v simulaci | Odhad v USDC | Simulace v USDC |
|---|---:|---:|---:|---:|
| Ztráta alespoň 1,25 | 14,64 | 22 | −35,10 | −73,55 |
| Mezi hranicemi | 29,77 | 23 | −1,90 | −1,97 |
| Zisk alespoň 1,25 | 15,59 | 15 | +43,27 | +55,98 |
| Celkem | 60 | 60 | +6,27 | −19,54 |

Ztráty byly častější i hlubší, než model čekal. Další test má smysl zaměřit na předpověď výše ztráty v konkrétní situaci a porovnat ji s prostým omezením počtu obchodů. Těchto 60 pokynů už posloužilo k diagnóze a samo o sobě nestačí k potvrzení opravy.

## Reprodukce

Na místních ověřených datech 93 až 95 ve virtuálním prostředí postupně spustit `labels113.py`, `waves113.py` a `score113.py`. Plán je v `plan113.json`, výsledky v `reports/waves113/result.json`, pokyny v `orders.csv` a denní zisky ve `daily.csv` ve stejné složce. Testy spustí `python -m unittest test_waves113`.
