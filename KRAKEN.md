# Bot 97EU100C na Krakenu

**Bot obchoduje denně se 100 virtuálními dolary na skutečných cenách Krakenu.** Portfolio je vidět v prohlížeči. Skutečné pokyny neposílá a v této verzi je ani poslat neumí.

## Spuštění ve Windows

Potřebuje stejné prostředí `.venv94` jako bot 94 ([BOT94.md](BOT94.md)). Oba boti můžou běžet vedle sebe.

```powershell
.\.venv94\Scripts\python.exe eu_bot.py --once
```

```powershell
powershell -ExecutionPolicy Bypass -File .\eu_bot_task.ps1 install
```

Portfolio otevřete v prohlížeči, stránka se obnovuje každou minutu a bot ji přepisuje každých pět minut:

```powershell
start .\reports\bot97EU100C\portfolio.html
```

### Aktualizace

Stáhne novou verzi a restartuje oba boty, účty ani historie se neztratí:

```powershell
powershell -ExecutionPolicy Bypass -File .\aktualizace.ps1
```

### Přechod z verze 97EU100

Do 22. prosince 2026 tu běžel bot 97EU100 bez signálu z Coinbase. Po stažení nové verze ho vymění `pause` a potom `resume`. Nový bot začne s vlastním účtem 100 USD. Starý účet zůstane v `data/bot97EU100` a jeho dvojče běží dál v cloudu.

Pozastavení a obnovení: stejný příkaz jako instalace, jen s `pause` nebo `resume`. První průchod trvá asi minutu, protože stahuje čtyři měsíce cen. V prvních třinácti minutách každé hodiny `--once` čeká a napíše to.

- **Po zapnutí počítače** se může jednou objevit chyba 429. Oba boti se sešli u limitu požadavků Binance, za pět minut se to samo spraví.
- **Když bota zastaví ochrana účtu:** `pause`, potom `.\.venv94\Scripts\python.exe eu_bot.py --resume`, potom `resume`.
- **Když bot přestane běžet,** stránka s portfoliem to po dvaceti minutách sama oznámí červeně.

- **Signál** počítá verze 97 z veřejných dat Binance. Čtvrtinu skóre tvoří podíl Coinbase na obratu mince ([POKUS109.md](POKUS109.md)). **Nabídka mincí, ceny, nejmenší pokyny, skluz a financování** jsou z Krakenu.
- **Účet se 100 USD obchoduje celé kusy.** Zaokrouhlení jednotlivých mincí se navzájem vyrovnává, aby z něj nevznikla sázka na celý trh ([pokus 128](PLAN128.md)). Odchylka od ideálního portfolia tím klesla z 5,0 na 3,3 % ročně.
- Kontrakt, jehož konec Kraken ohlásil, bot tři dny předem zavře a znovu neotevře. Seznam je v `kraken-konce.json` a doplňuje se ručně z [jeho stránky](https://support.kraken.com/articles/7526425887508-derivatives-contracts-trading-suspensions-delistings).
- Denní změna portfolia proběhne po 1:13 našeho času, v létě po 2:13. Když je počítač vypnutý, udělá se po zapnutí.
- Každý den porovná své cíle a skluz se stejným účtem v cloudu. Výsledek je na stránce portfolia.
- Pozice jsou 1,5násobné. Při propadu 20 % se vše zavře. Pravidla jsou v [PLAN105.md](PLAN105.md).

### Druhý bot na dvou burzách

Bot 97EU2C má stejný signál, ale mince, se kterými se na Krakenu skoro neobchoduje, drží na OKX Europe. Vybírá tak asi z 80 mincí místo 60 ([pokus 157](POKUS157.md)). Běží vedle prvního bota, s vlastním virtuálním účtem 100 USD:

```powershell
powershell -ExecutionPolicy Bypass -File .\eu2_bot_task.ps1 install
start .\reports\bot97EU2C\portfolio.html
```

### Jak pravděpodobné je zastavení ochranou

Skutečné denní výnosy účtu 97EU100C od dubna 2022 do listopadu 2026 (bez násobku +10 % ročně, propad 10,8 %) se 20 000krát náhodně poskládaly po dvacetidenních úsecích. Otázka zní, jak často účet spadne o 20 % od svého maxima a ochrana vše zavře.

| Kolik z historického výnosu se zopakuje | Pozice 1násobné, za 1 rok / 2 roky | Pozice 1,5násobné, za 1 rok / 2 roky |
|---|---:|---:|
| Celý | 0 % / 1 % | 4 % / 11 % |
| Polovina | 1 % / 5 % | 9 % / 26 % |
| Nic | 3 % / 17 % | 20 % / 50 % |

Výsledky z historie bývají lepší než budoucnost ([pokus 146](POKUS146.md)), střízlivý odhad je proto spíš prostřední nebo spodní řádek. **Pro skutečné peníze se doporučují pozice bez násobku.** Virtuální bot zůstává na 1,5násobku, aby se jeho pravidla uprostřed měření neměnila. Počítá se s denními závěry, pohyb během dne může být horší.
- Stejný účet běží i v cloudu podle archivních cen. Rozdíl mezi nimi ukáže, kolik stojí skutečné provedení.

## Cesta ke skutečným 100 dolarům

Kraken svou veřejnou zkušební síť [v červenci 2026 zrušil](https://support.kraken.com/articles/360024809011-api-testing-environment-derivatives). Kód pokynů se proto zkouší na vlastní napodobenině burzy a proti skutečnému Krakenu jen čte.

| Krok | Stav |
|---|---|
| Virtuální účet na živých knihách | hotovo, spouští se výše |
| Podepsaná komunikace, plán pokynů, pojistky | hotovo, ověřeno na napodobenině |
| Zkouška nanečisto s klíčem jen pro čtení | připraveno, až budete chtít |
| Odeslání prvního skutečného pokynu | **zamčené v kódu**, odemkne se jen po výslovném souhlasu |

```powershell
.\.venv94\Scripts\python.exe obchod.py --nanecisto
```

Vypíše pokyny, které by dnes odešly. Klíč k tomu není potřeba. Na celé kusy zaokrouhluje stejně jako virtuální bot, jakmile bot po aktualizaci udělá první denní rozhodnutí. S prázdným účtem se výpis může o kus lišit, protože virtuální bot už pozice drží a zbytečně je nemění.

### Pojistky

- Na skutečnou burzu pokyn odejít nemůže, zámek je v jediné funkci, která pokyny posílá.
- **Ochrana před ztrátou běží vždy první.** Při ztrátě 20 % z obchodované částky se vše zavře a bot čeká na člověka. Funguje i bez dnešního rozhodnutí, s cizí pozicí na účtu nebo se špatným klíčem. Vklady ani kurz eura ji nespustí, bot si vede vlastní účetnictví. Když vyberete tolik, že na účtu zbyde méně než obchodovaná částka, limit se zmenší s ní.
- Zavře i tehdy, když ochrana zastaví virtuálního bota nebo když bot 36 hodin nerozhodne.
- Obchoduje se nejvýš se 100 USD, i kdyby na účtu bylo víc. Skutečná hrubá expozice nejvýš 1,55násobek, jeden nový pokyn nejvýš 16 %.
- Nové obchody odmítne s klíčem, který smí převádět peníze, na účtu s pozicemi, které sám neotevřel, s kryptoměnami jako zajištěním a s výplatou zisku v jiné měně než USD. Cizích pozic se nikdy nedotkne.
- Když po zavírání něco zůstane otevřené, skončí hlasitou chybou, ne tichem. Další průchod v zavírání pokračuje.
- **Účetnictví přežije pád programu.** Každý pokyn se zapíše dřív, než odejde. Po pádu nebo ztracené odpovědi se jeho skutečná cena dohledá v historii burzy podle čísla. Stejně se zaúčtuje i pozice, kterou někdo zavře ručně. Financování se bere z účetního deníku burzy, mezi jednotlivými čteními deníku platí odhad. Když historie burzy zrovna nejde přečíst, platí do příštího průchodu odhad podle současné ceny.
- Pokyn, který dorazí o víc než pět vteřin později, burza zahodí. Po ztracené odpovědi se nic neopakuje naslepo, nejdřív se přečte skutečný stav.
- Klíč je jen ve Správci přihlašovacích údajů Windows. Nikdy ho nevkládejte do chatu ani do souborů v repozitáři.

### Klíč, až na něj dojde

1. V Kraken Pro vytvořte klíč pro **Futures** s obecným přístupem **jen pro čtení** a převody **bez přístupu**.
2. `.\.venv94\Scripts\python.exe -m pip install -r requirements-obchod.txt`
3. `.\.venv94\Scripts\python.exe obchod.py --klic`
4. `.\.venv94\Scripts\python.exe obchod.py --kontrola`

Kontrola jen čte. Vypíše hodnotu účtu a částku, se kterou by se obchodovalo. Až bot něco podrží, vypíše i financování podle deníku burzy a podle vlastních čtení. Čísla si mají být podobná. Přesný tvar deníku Kraken u těchto kontraktů v dokumentaci neukazuje, proto se tohle musí ověřit na skutečném účtu jako první.
