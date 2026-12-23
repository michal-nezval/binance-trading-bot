# Pokus 149 · Hlídač oznámení o rušení mincí

23. prosince 2026 · **zamítnuto hned v prvním kroku, výnosy se nemusely počítat**

Myšlenka z [průzkumu](INSPIRACE.md): program by každou minutu četl oznámení Binance a při zrušení mince by pozici hned zavřel. Ceny po takovém oznámení často rychle padají. Kritik žádal aspoň pět zásahů ročně, jinak hlídač nemá smysl.

Od února 2021 do září 2026 je v archivu 190 oznámení o zrušení mince nebo jejího kontraktu. V den oznámení účet držel:

| Účet | Držených mincí za pět a půl roku | Z toho koupených | Průměrná velikost |
|---|---:|---:|---:|
| Verze 97 na Binance | 4 | 1 | 0,5 % účtu |
| 97EU100C na Krakenu | 2 | 1 | 0,8 % účtu |

**Proč tak málo:** Binance ruší mince, se kterými se už skoro neobchoduje. V den oznámení byly podle obratu většinou až kolem 270. místa, bot vybírá ze sta nejobchodovanějších. Ochrana je tedy už v samotném výběru.

Bot na Krakenu navíc sám zavře kontrakt tři dny před koncem, který ohlásí Kraken. Útoky na projekty se neměřily, spolehlivý archiv s časy nemáme.
