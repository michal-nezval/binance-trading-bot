# Pokus 159 · Každou pozici držet na burze s lepším financováním

23. prosince 2026 · plán v [PLAN159.md](PLAN159.md) · **jako pravidlo pro bota neprošel, přinesl ale důležité zjištění**

| 6. října až 28. listopadu 2026, bez násobku pozic | Ročně |
|---|---:|
| Financování účtu dnes | +2,3 % |
| Financování s chytrým výběrem burzy | +4,5 % |
| Náklady navíc (dražší OKX a stěhování pozic) | −1,3 % |
| **Čistý přínos** | **+1,0 %** |
| Čistý přínos při dvojnásobném rozpětí OKX | −0,3 % |

Plán žádal aspoň +1,5 %, oba měsíce kladné a zisk i při dvojnásobném rozpětí. Říjen vyšel na nule, listopad +0,14 %. Bot mění pozice příliš často na to, aby se mu dražší burza vyplatila.

## Zjištění

**Krátké pozice na OKX X-Perps dostávaly v mediánu 10,5 % ročně, na Krakenu se za totéž platilo 3,3 %.** Rozdíl 13 % ročně byl kladný u 88 % ze 69 společných mincí a v každém z osmi týdnů (7,8 až 17,3 %). Důvod je ve vzorcích: OKX má v sazbě pevnou úrokovou složku asi 11 % ročně, Kraken ne.

Kdo jen drží a neobchoduje, platí náklady jednou. Tím se zabývá [pokus 160](PLAN160.md).

Výpočet nejdřív vypsal náklady jako neplatné číslo kvůli chybě v pomocném řádku. Po opravě běžel jednou, pravidlo ani období se neměnily. OKX vydává sazby jen tři měsíce zpět, proto je období tak krátké.
