# Ověření nákupních a prodejních cen

20. prosince 2026 · Binance Spot · historická simulace

Pro stejné signály jako v [pokusu 65](USDC65.md) vyšlo po zpracování jednotlivých obchodů +29,22 USDC za 973 dní od 2. dubna 2024 do 30. listopadu 2026. **Bez tří nejlepších dní by účet ztratil 5,61 USDC.** Změnil se odhad plnění pokynů. Obchodní pravidla zůstala stejná.

## Pokus 66 · Kniha objednávek

Pouze šest z 32 obchodů běžného účtu spadalo do dostupného období. Stáhli jsme 12 hodin knihy včetně obou stran každého obchodu. Ve všech chyběl počáteční snímek. Pro hlavní kontrolu tedy nemáme žádný úplný případ.

Pro doplňkovou kontrolu jsme využili souvislé aktualizace na doložitelných cenových hladinách. Vyloučili jsme hodinu BTC se dvěma mezerami a u LINK chyběla podpora celé požadované částky. Vyžadujeme čerstvost do tří sekund a doručení před simulovaným obchodem. Procházíme nabídky a poptávky do vyčerpání potřebné částky, účtujeme 0,1 % na každé straně. Rozdíl mezi nákupní a prodejní cenou a dostupnou hloubku započítáváme přímo, bez paušálního skluzu.

Na stejných čtyřech nákupech v původní výši vyšla metoda 65 na +21,88 USDC a metoda 67 na +27,66 USDC. Změny knihy ukazují +28,64 USDC při původní prodlevě, +28,11 při přidání jedné sekundy a +27,09 při přidání tří sekund na obou stranách. Jde o čtyři výhry včetně největšího zisku na SOL. Výběr je příliš malý a jednostranný pro odhad celého účtu.

[Plán 66](plan66.json) · [Kvalita hodin](reports/depth66/inventory.csv) · [Všechny pokusy](reports/depth66/orders.csv) · [Shodné obchody](reports/sequence67/paired.csv)

## Pokus 67 · Přehrání jednotlivých obchodů

Pro 90 signálů splňujících podmínky objemu jsme znovu získali stejných 41 denních archivů s 18 751 540 obchody. Ověřili jsme kontrolní součty, minutové počty i objemy odděleně podle strany obchodu. Od minuty po rozhodnutí používáme až 1 % každého záznamu iniciovaného kupujícím v pořadí podle času a ID. Po dosažení částky včetně nákladů nákup končí, zbytek po minutě rušíme. Po prodejním signálu a prodlevě používáme stejný postup u aktivních prodejů až do uzavření pozice nebo půlnoci UTC. Jde o odhad dostupnosti podle historických obchodů. Skutečné pořadí ve frontě a provedení vlastní objednávky neznáme.

| Účet od 10 000 USDC | Obchody | Ziskové | Čistý výsledek | Bez tří nejlepších dní | Max. propad |
|---|---:|---:|---:|---:|---:|
| Běžný | 32 | 18 | +29,22 | −5,61 | 0,349 % |
| Prodleva tři minuty | 31 | 15 | +20,74 | −7,54 | 0,392 % |
| Účast 0,5 % a vyšší skluz | 32 | 16 | +23,19 | −10,36 | 0,379 % |

Účet obchodoval ve 25 dnech. V části roku 2024 vydělal 1,24 USDC, v roce 2025 vydělal 0,30 a v prvních jedenácti měsících 2026 vydělal 27,68 na pěti obchodech. Nákup se podařil jen zčásti v 15 případech. Od povoleného začátku plnění do poslední použité transakce uplynulo při nákupu v mediánu 15,30 s a při prodeji 17,64 s. Nejdelší prodej trval 189,20 s.

Při 5 000 výběrech 28denních bloků vychází orientační 95% interval čistého výsledku od −13,75 do +81,55 USDC. Rozdíl vůči 65 je +7,95 s intervalem od −5,39 do +23,29. Nezávislý výpočet přímo ze souborů ZIP ověřil všech 95 plnění ve třech scénářích. Ve srovnání s 65 se nezměnila množina vstupů ani důvody prodeje.

[Plán 67](plan67.json) · [Výsledky](reports/sequence67/simulation.csv) · [Obchody a časování](reports/sequence67/trades.csv) · [Intervaly](reports/sequence67/intervals.csv) · [Kontrola](reports/sequence67/audit.json)

Pro zopakování se zachovanými lokálními daty ze 65 a staženými hodinami knihy slouží následující příkazy. Skript source67.py doplní chybějící denní archivy.

```powershell
python depth66.py
python source67.py
python sequence67.py
python audit67.py
python -m unittest test_sequence67
```
