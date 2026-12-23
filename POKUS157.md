# Pokus 157 · Druhá burza pro bota

23. prosince 2026 · plán zapsaný předem v [PLAN157.md](PLAN157.md) · **prošel, vznikl virtuální účet 97EU2C**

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
- **Střízlivý odhad je +1 až +2,5 % ročně.** Náhoda u období 2025 a 2026 je 10 %, u staršího 24 %, samotná čísla tedy důkaz nejsou. Širší výběr ale dává smysl i bez nich.
- Skutečné ceny X-Perps od uvedení se hýbou jako na Binance (souvislost 0,99). Sazby financování mají na obou burzách podobné pořadí (0,95), na OKX jsou jen o něco vyšší.
- Většina mincí tam je teprve od léta 2026, obrat bývá pod 0,1 milionu USD denně. Pro účet za stovky dolarů to stačí, pro desítky tisíc ne.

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
