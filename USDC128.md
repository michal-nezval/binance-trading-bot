# Zmenší postupný prodej citlivost na okamžik nákupu?

**Ano, ale zisk se nezvýšil.** V průměru se při posunu nákupu o jednu sekundu změnil celkový výsledek o 3,24 USDC oproti původním 4,54 USDC. Největší rozdíl klesl z 31,50 na 10,69 USDC. Po vynechání tří nejlepších dní nevyšla ziskově žádná z 61 prodlev.

## Srovnání stejných 119 příležitostí

Simulace využívá původních 42 aktivních dní z 539 kalendářních dní od 29. června 2025 do 19. prosince 2026. Účet začíná s 10 000 USDC. Vycházíme z [nákupu po uzavření pětiminutového úseku](USDC127.md) a prodlevy 60 sekund při nákupu i prodeji. V tabulce uvádíme čistý výsledek v USDC po poplatcích a skluzu a maximální propad účtu.

| Varianta | Celkem | Bez 3 nejlepších dní | Propad | Průměrná absolutní změna při posunu o 1 s |
|---|---:|---:|---:|---:|
| Původní ochrana při poklesu o 3 % | +67,53 | −23,35 | 0,83 % | 4,54 |
| Pouze menší nákupy při vyšší volatilitě | +58,73 | −22,65 | 0,78 % | 3,94 |
| Menší nákupy a širší ochranná hranice | +69,00 | −22,09 | 0,77 % | 4,42 |
| Menší nákupy a postupný prodej po třetinách | +65,94 | −17,83 | 0,73 % | 3,24 |

Podle [plánu 128](plan128.json) měříme kolísání za uplynulou hodinu odmocninou ze součtu čtverců minutových výnosů. Střed ochranného pásma má šířku 3 až 4,5 % podle tohoto měření. Při šířce 3 % se prodává po třetinách při poklesu o 2, 3 a 4 %. Při šířce 4,5 % se hranice posunou na 3, 4,5 a 6 %. Při rychlém propadu se prodejní pokyny slučují. Každou skutečnou transakci lze použít k plnění jen jednou.

U 43 nákupů se plánovaná částka snížila ze 125 USDC. Částka krát střední šířka pásma činí nejvýše 3,75 USDC. Skutečná ztráta může být kvůli skokům ceny, prodlevě a nákladům vyšší. V přehledu plnění jsme opravili rozlišení záměrně sníženého rozpočtu od nedostatečného plnění.

## Co obstálo při změně podmínek

Postupný prodej přinesl v první části +38,78 a od dubna 2026 +27,16 USDC. Ve scénáři s horší likviditou a vyšším skluzem přinesl celkem +39,81 USDC. Při prodlevě tří minut ztratil 20,46 USDC. Při posunech nákupu od 30 do 90 sekund zůstaly výsledky před vynecháním tří nejlepších dní kladné ve všech 61 případech. Jde o opakované simulace téže historie. Při běžné prodlevě vyšel 95% interval čistého výsledku při výběru 28denních bloků od −79,05 do +216,05 USDC. Rozdíl proti původní ochraně má interval od −24,31 do +20,54 USDC.

Podmínky pro nasazení nebyly splněny. Virtuální účty zůstávají beze změny. Pro zopakování spustit v projektovém prostředí `score128.py` a `audit128.py`. Druhý výpočet ověřil 1 428 pokusů o nákup a 1 503 prodejních úseků v běžném a obou zátěžových scénářích. Součty sedí v 72 účetních simulacích.

[Výsledky](reports/ladder128/result.json) · [Nákupy](reports/ladder128/trades.csv) · [Prodeje](reports/ladder128/sales.csv) · [Citlivost](reports/ladder128/jitter.csv) · [Kontrola](reports/ladder128/audit.json)
