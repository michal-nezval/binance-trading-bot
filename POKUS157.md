# Pokus 157 · Druhá burza pro bota

23. prosince 2026 · plán zapsaný předem v [PLAN157.md](PLAN157.md) · **podmínky splnil, důkaz je ale slabý · vznikl virtuální účet 97EU2C**

Bot na Krakenu vybírá asi ze 60 mincí, na Binance ze 100. Od dubna 2026 nabízí [OKX Europe](https://www.okx.com/en-eu/learn/okx-x-perps-mifid-regulated-crypto-futures-derivatives-europe) drobným klientům v EHP regulované kontrakty X-Perps. Mince, které se na Krakenu téměř neobchodují, proto bot může držet tam. **Signál se vůbec nezměnil**, přibyla jen nabídka.

| Bez násobku pozic, po nákladech | Jen Kraken | Kraken a OKX | Rozdíl při stejném kolísání |
|---|---:|---:|---:|
| Duben 2022 až prosinec 2024, ročně | +9,5 % | +14,7 % | **+2,5 %** |
| Leden 2025 až listopad 2026, ročně | +10,3 % | +14,0 % | **+3,6 %** |
| z toho 2026 | −2,0 % | +1,8 % | +4,2 % |
| Největší propad 2025 a 2026 | 10,2 % | 5,8 % | |

Přidané mince jsou drahé: poloviční rozpětí má medián 29 bodů, na Krakenu 2,9. Výpočet s tím počítá.

## Pokusy o vyvrácení

| Zkouška | 2022 až 2024 | 2025 a 2026 |
|---|---:|---:|
| Rozpětí na obou burzách dvojnásobné | +1,1 % | +2,7 % |
| Mince z OKX ještě o 30 bodů dražší | −1,3 % | +2,1 % |
| Přidat úplně všechny chybějící mince, bez výběru podle dneška | +3,9 % | +3,0 % |
| 24 náhodných výběrů stejně velké části mincí, průměr | +2,4 % | +1,1 % |

- **Pomáhá samotná šířka nabídky**, ne to, které mince OKX zrovna má. Dnešní seznam OKX ale výsledek v letech 2025 a 2026 asi trochu přikrášluje.
- **Střízlivý odhad je kolem +1 % ročně, v rozmezí 0 až +2 %.** Tolik vychází nezávislému oponentovi, který výsledek přepočítal vlastním kódem.
- Skutečné ceny X-Perps od uvedení se hýbou jako na Binance (souvislost 0,99). Sazby financování mají na obou burzách podobné pořadí (0,95), na OKX jsou jen o něco vyšší.
- Většina mincí tam je teprve od léta 2026, obrat bývá pod 0,1 milionu USD denně. Pro účet za stovky dolarů to stačí, pro desítky tisíc ne.

## Co našel oponent

- **Zisk za roky 2025 a 2026 stojí na dvou mincích.** Bez ACT a WLFI zbývá +0,7 % ročně místo +3,5 %, bez samotné WLFI +1,5 %.
- **Roky 2022 a 2023 o dnešku moc neříkají.** Kraken tehdy nabízel jen 14 až 21 mincí koše, dnes 56 až 62. Přidané mince tehdy hlavně zvětšily obsazenost účtu z 0,52 na 0,77. V letech 2025 a 2026 tenhle vliv není.
- **Chyba v mém výpočtu nákladů** zhoršovala základ: správně je rozdíl +2,25 a +3,5 % místo +2,5 a +3,6 %.
- Náhodné výběry stejně velké části mincí se stejnými náklady dávají v průměru +1,0 a +1,75 %. Dnešní seznam OKX je tedy trochu lepší než náhodný a 23 % náhodných výběrů ho překoná.
- **Účet se 100 USD část výhody nevyužije:** 10 z 24 pozic na OKX se nevejde do nejmenšího pokynu.
- Rozdíl byl kladný ve všech pěti letech, směr je tedy věrohodný. Jistý není: t-statistika je 0,6 až 1,3.

## Opravy kódu po kontrole

Dva další oponenti prošli kód obou botů. Jednotky, znaménka plateb ani ocenění chybu neměly. Opraveno:

- **Cloudový účet bral i hodiny, kdy se na OKX neobchodovalo** (35 % hodin), a plnil pokyny zastaralou cenou. Teď počká na hodinu s obchodem.
- **Držená mince mohla zdarma přeskočit na druhou burzu**, když se změnilo pravidlo výběru. Teď zůstává, kde byla otevřena.
- Zrušený kontrakt nebo prázdná odpověď OKX už nezastaví průchod bota.
- Bot v počítači mohl obchodovat minci s rozpětím nad 60 bodů, když ji zrovna povoloval Kraken.
- Cloudový účet začíná až 24. prosince, den po uložení pravidel.

## Virtuální účet 97EU2C

Začíná se 100 virtuálními dolary, 1,5násobnými pozicemi a stejnými pravidly jako 97EU100C, aby se daly přímo porovnat. Obchoduje nanečisto na skutečných knihách obou burz. Mince jde na Kraken, když se tam aspoň v polovině posledních třiceti dní obchodovalo dost, jinak na OKX. Drženou minci bot mezi burzami nepřesouvá.

```powershell
powershell -ExecutionPolicy Bypass -File .\eu2_bot_task.ps1 install
```

```powershell
start .\reports\bot97EU2C\portfolio.html
```

Stejný účet běží od 23. prosince i v cloudu (`eu157.py`). Ten bere z OKX skutečné hodinové ceny a sazby, rozpětí ale jen jednou změřené. Bot v počítači čte skutečné knihy a denní kontrola oba porovná.

**Než by šlo o skutečné peníze,** musel by mít uživatel účet i na OKX Europe a projít jejím dotazníkem. Záloha by se dělila mezi dvě burzy. U účtu se 100 USD se navíc část mincí z OKX nevejde do nejmenšího pokynu.
