# Přesné tréninkové obchody a prvních deset sekund výprodeje

**Na 20 velkých propadech za 539 dní model trénovaný z jednotlivých transakcí vydělal 78,63 USDC. Pevné čekání minutu vydělalo 96,81 USDC.** Prvních deset sekund obchodování navíc nezměnilo ani jedno z těchto rozhodnutí. [Podmínky studie](plan150.json) se nesplnily. Účty zůstávají beze změny.

## Jak velký prostor zbývá

U každé z 20 příležitostí jsme dodatečně vybrali výnosnější ze dvou časů nákupu při pevné částce do 500 USDC a stejném modelu prodeje. Se znalostí budoucnosti by součet dosáhl **129,27 USDC**. Rozdíl oproti čekání minutu je jen 32,46 USDC. S možností vynechat obchod, když obě varianty prodělají, by součet vzrostl na 134,83 USDC. Jde o zpětný výpočet na stejných 20 situacích s pevnými limity. Volby podle budoucího zisku nevstupují do tréninku ani simulovaných účtů. Výsledek platí jen pro tyto dvě časové možnosti, objem a způsob prodeje.

## Učení z jednotlivých transakcí

Pro rozhodování o nákupu jsme použili pouze páry USDC. Z archivu od 1. 4. 2024 do 28. 6. 2025 jsme vzali 103 různých prvních signálů z 85 dní s plošným poklesem o 2 nebo 3 %. Od 29. 6. 2025 do 19. 12. 2026 máme pro osm měn úplné transakce. Každých pět minut se při poklesu alespoň čtyř měn za 15 minut o 0,5 % nebo více posuzovala nejvíce zasažená měna. Tak jsme získali dalších 6 817 příkladů za 485 dní. Do pravidel obchodních účtů se z nich dostal první denní signál při prahu 3 %, souběžně jsme ověřili i samostatné pravidlo 2 %.

Každých 28 dní se modely učily ze všech dosud dostupných příkladů s vynecháním celého předchozího dne. Vzniklo 20 časových úseků, každý s předpověďmi na pozdější dny. Příklady z jednoho dne mají celkem stejnou váhu jako příklady z jiného dne. Historii jsme používali v předchozích studiích, výsledky tak stále vyžadují potvrzení na nových datech.

Pro každý příklad porovnáváme začátek nákupu po 15 sekundách s čekáním jednu minutu. Nákup končí po 60 nebo 120 sekundách od signálu. Trénink hodnotí rozdíl čistých zisků při rozhodnutí o prodeji po deseti minutách nebo při ochranném poklesu o 3 %. Shodné parametry a 14 vstupů ze [studie 149](USDC149.md) jsme použili u tréninku podle minut i jednotlivých transakcí. Třetí varianta k transakcím přidává vývoj ceny, převahu kupujících, relativní obrat a přítomnost obchodů ve dvou pětisekundových úsecích od signálu. Vylučuje transakce od 10. sekundy včetně. Pět sekund na příjem dat a rozhodnutí je předpoklad simulace.

## Kolik vydělaly virtuální účty

Výsledky v USDC po nákladech s počátečním kapitálem 10 000 USDC a nákupem do 500 USDC. Prodej řídí [model 134](USDC134.md) s minutovou prodlevou. Zátěž snižuje využitelný objem z 1 % na 0,5 % a zvyšuje skluz z 0,05 % na 0,15 % na každé straně. Poplatek je 0,1 % na každé straně.

| Volba nákupu | Při 3% propadu | Bez 3 nejlepších dní | Při 3% propadu v zátěži | Při 2% propadu |
|---|---:|---:|---:|---:|
| Vždy po minutě | +96,81 | +48,85 | +75,47 | +36,42 |
| Vždy po 15 s | +78,63 | +18,72 | +59,14 | +6,68 |
| Trénink z minut | +67,95 | +12,10 | +47,73 | −4,15 |
| Trénink z transakcí | +78,63 | +18,72 | +59,14 | +4,78 |
| Transakce a 10 s pozorování | +78,63 | +18,72 | +59,14 | +4,78 |

U 3% poklesů zvolil model s desetisekundovým pozorováním vždy rychlý nákup. Rychlejší vstup byl při pevném limitu lepší v 11 z 20 případů. U 2% poklesů zvolil rychlý nákup v 58 z 59 případů. Obě skupiny se překrývají. Pro hlavní rozdíl −18,18 USDC oproti čekání minutu vychází při převzorkování 28denních bloků 95% interval od −102,81 do +39,20 USDC.

## Kvalita předpovědí

U 988 z 6 817 příležitostí se mezi minutovou aproximací a jednotlivými transakcemi obrátilo pořadí obou možností. Ve 104 případech se alespoň jeden nákup neprovedl. Všechny jsme ponechali v hodnocení. V tabulce je průměr denních chyb. Menší čísla jsou lepší. Pravděpodobnost se týká výhody rychlejšího vstupu. Velikost výhody dělíme limitem nákupu a hloubkou poklesu.

| Trénink | Střední kvadratická chyba velikosti výhody | Brierovo skóre |
|---|---:|---:|
| Nulový rozdíl a průběžná tréninková četnost | 0,028852 | 0,246710 |
| Minutové odhady | 0,028834 | 0,246919 |
| Jednotlivé transakce | 0,028956 | 0,246640 |
| Transakce a 10 s pozorování | 0,029079 | 0,246521 |

Předpověď pravděpodobnosti se mírně zlepšila. Odhad velikosti výhody se zhoršil. Pro další vývoj má větší smysl využít přesné výpočty nákladů k hledání dalších příležitostí na širším souboru pohybů.

## Kontrola

Postupně spustit `corpus150.py`, `train150.py`, `score150.py` a `audit150.py`. Při první přípravě exportu se shodovaly názvy sloupce času a odhadu z minut. Po opravě a přidání kontroly jedinečných názvů se trénink zopakoval. Audit znovu spočítal 20 sad modelů, ověřil všech 6 817 předpovědí a 1 580 pokynů napříč účty a scénáři. Výsledky 32 kontrol se shodují se studií 149.

[Tréninková data](reports/prints150/corpus.csv) · [Předpovědi](reports/prints150/predictions.csv) · [Rozhodnutí](reports/prints150/choices.csv) · [Účty](reports/prints150/result.json) · [Audit](reports/prints150/audit.json)
