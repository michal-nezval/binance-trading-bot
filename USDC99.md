# Dokáže bot předpovědět pohyb na hodinu dopředu?

21. prosince 2026 · pokusy 98 a 99 · vývojové období 1. dubna až 19. prosince 2026

**Žádná z pěti variant nepokryla náklady.** U původního rozdělení odhadu na trh a jednotlivé měny se 350 z 365 kladných signálů soustředilo do tří dnů. Vynechání pěti denních ukazatelů BTC snížilo koncentraci, ale čistý výsledek zůstal záporný.

## Podmínky

Z 539 dnů s úplnými cenovými ukazateli jsme posledních 263 přehráli po čtvrtletích. Na začátku každého čtvrtletí se modely učily pouze ze starších dat a poslední celý den před hranicí jsme vynechali. Toto období jsme již použili při předchozích pokusech.

Každých pět minut od 00.00 do 22.30 UTC bot porovnal osm měn. Cílem učení byla procentní změna ceny vážené objemem od minuty začínající jednu minutu po rozhodnutí do minuty začínající 61 minut po rozhodnutí. U prázdné minuty se pro měření ceny použila poslední známá hodnota. Simulace vyžadovala pro uskutečnění nákupu skutečný obchod.

Nákup vyžadoval odhad růstu přes 0,30045 %. Účet začínal na 10 000 USDC. Mohl otevřít jednu pozici nejvýše za 125 USDC a 1,25 % zůstatku. Běžné plnění počítalo s jednou minutou zpoždění a nejvýše 1 % odpovídajícího zobchodovaného objemu. Poplatek činil 0,1 % a skluz 0,05 % na každé straně. Prodej po hodině nebo při poklesu o 3 % na uzavřené minutě podléhal stejnému zpoždění. Zastavení nových vstupů při propadu účtu o 2 % se neaktivovalo.

## Výsledky v USDC

| Model | Dny s obchodem | Obchody | Hrubě | Čistě | Bez 3 nejlepších dní | Zpoždění 3 min | Nižší objem a vyšší skluz |
|---|---:|---:|---:|---:|---:|---:|---:|
| 98 přímý odhad | 20 | 156 | −1,07 | −32,24 | −43,85 | −33,08 | −43,47 |
| 98 trh a odchylka měny | 7 | 41 | +6,47 | −3,81 | −5,73 | −4,24 | −12,54 |
| 99 bez denních ukazatelů | 17 | 33 | +5,77 | −2,40 | −14,09 | −7,23 | −5,79 |
| 99 nepřekrývající se hodiny | 3 | 8 | −4,70 | −5,94 | −5,96 | −0,93 | −4,90 |
| 99 obě změny současně | 4 | 11 | −0,67 | −3,74 | −4,97 | −3,40 | −4,66 |

Přímý odhad se učil celý pohyb měny. Ostatní varianty ho rozdělily na průměr osmi měn a odchylku konkrétní měny. U řidšího tréninku se počátek každého dne střídal mezi dvanácti možnými pětiminutovými posuny. Minimální počet pozorování v listu stromu zůstal 800, takže řidší trénink zároveň vyžaduje delší časovou historii pro rozdělení dat. Všechny účty rozhodovaly stejně často. Tabulka uvádí výsledek za 263 dní.

## Co se pokazilo

- **Očekávaný pohyb byl příliš vysoký.** U 365 signálů rozděleného modelu 98 byl průměrný odhad +0,558 %, skutečný pohyb +0,065 %. Při omezení rozboru na 360 okamžiků s obchody na obou koncích u všech měn vychází opět +0,065 %. Tyto možnosti se překrývají, účet uskutečnil 41 obchodů.
- **Jeden pomalý ukazatel ovlivnil mnoho rozhodnutí.** Dne 5. prosince připadlo v rozkladu průměrného odhadu trhu +0,562 % na vzdálenost BTC od 200denního průměru přibližně +0,530 procentního bodu. Jde o příspěvek v konkrétním modelu. Po odebrání všech pěti denních ukazatelů se do tří nejaktivnějších dnů soustředilo 103 ze 147 signálů. Z toho nevyvozujeme, že fáze trhu obecně nehraje roli.
- **Výběr měny nestačil.** Rozdělený model 98 překonal průměr osmi měn přes všech 71 273 okamžiků o 0,00385 procentního bodu na hodinu. Orientační 95% interval při převzorkování 28denních bloků zahrnuje nulu. Na 569 454 nenulových pohybech trefil směr v 49,996 % případů, stálá předpověď poklesu v 50,440 %.
- **Kontrola plnění souhlasí.** Nezávislý postup prošel jednotlivé transakce v pořadí, ověřil výběr měny, okamžiky nákupu a prodeje, poplatky, skluz i denní zůstatky. V 30 přehráních souhlasilo 1 382 pokusů a 1 358 plnění. Jde o opakovaná přehrání stejných dat.

## Rozhodnutí

Žádný další virtuální účet nespouštíme. Nemá smysl snižovat náklady v simulaci kvůli výsledku ani volit hranici podle tří prosincových dní. Pro další krok je potřeba jiný důvod k nákupu, který lze ověřit na více nezávislých dnech.

[Plán 98](plan98.json) · [Plán 99](plan99.json) · [Simulace 98](reports/direction98/result.json) · [Simulace 99](reports/stability99/result.json) · [Vliv denních ukazatelů](reports/stability99/context.csv) · [Kontrola](reports/stability99/audit.json)

Z kořene projektu lze zopakovat kontrolu uložených výsledků bez trénování.

```powershell
.\.venv\Scripts\python.exe -E -s -m unittest test_direction98 test_stability99
.\.venv\Scripts\python.exe -E -s audit99.py
```
