# Bot 97EU100 na Krakenu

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
start .\reports\bot97EU100\portfolio.html
```

Pozastavení a obnovení: stejný příkaz jako instalace, jen s `pause` nebo `resume`. První průchod trvá asi minutu, protože stahuje čtyři měsíce cen.

- **Signál** počítá verze 97 z veřejných dat Binance. **Nabídka mincí, ceny, nejmenší pokyny, skluz a financování** jsou z Krakenu.
- Denní změna portfolia proběhne po 1:10 našeho času, v létě po 2:10. Když je počítač vypnutý, udělá se po zapnutí.
- Pozice jsou 1,5násobné. Při propadu 20 % se vše zavře. Pravidla jsou v [PLAN105.md](PLAN105.md).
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

Vypíše pokyny, které by dnes odešly. Klíč k tomu není potřeba.

### Pojistky

- Na skutečnou burzu pokyn odejít nemůže, zámek je v jediné funkci, která pokyny posílá.
- Obchoduje se nejvýš se 100 USD, i kdyby na účtu bylo víc. Hrubá expozice nejvýš 1,55násobek, jeden pokyn nejvýš 16 %.
- Při ztrátě 20 % z obchodované částky se vše zavře a bot čeká na člověka.
- Odmítne klíč, který smí převádět peníze, účet s pozicemi, které sám neotevřel, a účet, kde jsou jako zajištění kryptoměny.
- Pokyn, který dorazí o víc než pět vteřin později, burza zahodí. Po ztracené odpovědi se nic neopakuje naslepo, nejdřív se přečte skutečný stav.
- Klíč je jen ve Správci přihlašovacích údajů Windows. Nikdy ho nevkládejte do chatu ani do souborů v repozitáři.

### Klíč, až na něj dojde

1. V Kraken Pro vytvořte klíč pro **Futures** s obecným přístupem **jen pro čtení** a převody **bez přístupu**.
2. `.\.venv94\Scripts\python.exe -m pip install -r requirements-obchod.txt`
3. `.\.venv94\Scripts\python.exe obchod.py --klic`
4. `.\.venv94\Scripts\python.exe obchod.py --kontrola`

Kontrola jen čte. Vypíše hodnotu účtu a částku, se kterou by se obchodovalo.
