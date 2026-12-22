# Pětiminutové rozhodování na Binance Spot USDC

**21. 12. 2026 · Simulace 95 až 97**

Žádná z variant nesplnila podmínky pro další virtuální účet. Účet 86 pokračuje beze změny.

## Data a rozhodování

Pro osm párů jsme zpracovali 540 dní od 28. 6. 2025 do 19. 12. 2026. Po prvním dnu potřebném pro výpočet ukazatelů zbývá 1 241 856 pozorování po pěti minutách. U 1 136 498 z nich bylo možné použít pět nejlepších úrovní na obou stranách knihy. U ostatních používáme pouze model s 88 ukazateli z cen, obchodů a objemu. Model s knihou přidává 24 ukazatelů. Historické výpadky zůstávají označené.

Prodejní model odhaduje výhodu prodeje oproti držení stejné pozice ještě pět minut s ochranným výstupem. Nákupní model se učí z následného čistého výsledku při použití tehdy dostupného prodejního modelu. Požadujeme kladný odhad čistého zisku. Odhad pravděpodobnosti zisku hodnotíme zvlášť. Váhy a převod odhadů na pravděpodobnosti během každého testovaného čtvrtletí zůstávají stejné.

## Výsledky na stejných 263 dnech

Od 1. 4. do 19. 12. 2026. Výchozí účet 10 000 USDC. Jedna pozice, nejvýše 125 USDC a 1,25 % zůstatku. Simulace zahrnuje částečná plnění, minutové zpoždění, účast nejvýše 1 % na příslušné straně uskutečněných obchodů, poplatek 0,1 % a skluz 0,05 % na každé straně. Pokud jsou údaje dostupné, měříme propad z minutového ocenění. Celé období je vývojové.

| Varianta | Obchody | Aktivní dny | Před náklady | Po nákladech | Max. propad |
|---|---:|---:|---:|---:|---:|
| 95 bez knihy | 28 | 12 | −5,71 | −15,51 | 0,183 % |
| 95 s knihou | 49 | 18 | −9,27 | −25,39 | 0,321 % |
| 97 s knihou a filtrem rizika | 40 | 15 | +2,24 | −10,54 | 0,148 % |
| Hotovost | 0 | 0 | 0,00 | 0,00 | 0 % |

Částky jsou v USDC. Držení BTC za 125 USDC se zbytkem v hotovosti skončilo po nákladech na −39,07 USDC. Při investici celého účtu do BTC by ztráta byla 31,26 %. Strategie měla mnohem menší expozici.

## Co se podařilo ověřit

- **Pravděpodobnosti jsou příliš optimistické.** U modelu s knihou v pásmu 70 až 75 % vyšlo 114 z 254 možných nákupů v devíti dnech, tedy 44,9 %. Žádný z 593 328 odhadů nepřekročil ani nedosáhl 75 %. Příležitosti se překrývají.
- **V okamžicích, kdy chtěl bot nakupovat, vybíral hůř než průměr osmi měn.** Při stejném rozpočtu 125 USDC a stejném prodejním modelu vychází u 107 kladných signálů průměr −0,538 USDC za vybranou měnu proti −0,345 USDC za rovnoměrný náhodný výběr. Jde o samostatné alternativy. Celý účet mohl provést 49 obchodů.
- **Prodejní model neprokázal přínos.** Ve studii 96 jsme zkřížili dva nákupní modely se čtyřmi výstupy a třemi způsoby plnění. Všech 24 výsledků bylo po nákladech záporných. Při stejném nákupním modelu s knihou a běžném plnění skončil výstup po hodině na −1,90 USDC. Změna výstupu ovlivňuje, kdy má účet volné peníze.
- **Ochranný výstup nezaručuje ztrátu nejvýše 3 %.** Spouští ho zavřená minuta a prodej probíhá se zpožděním. Sedm takových výstupů přineslo −41,68 USDC. Ostatní obchody přinesly dohromady +16,29 USDC. Tím není prokázáno, že by odstranění ochrany pomohlo.
- **Studie 97 využívá už prohlédnuté období.** Při předem zvoleném prahu 5 % filtr odmítl 10 původních vstupů včetně pěti ze sedmi ochranných výstupů a tří ziskových obchodů. Všech pět zachycených případů připadlo na 4. až 5. prosince. Největší ztráta na XRP dne 22. srpna filtrem prošla. Odhad rizika byl 0,14 %. Opakované přehrání celého účtu přineslo zlepšení o 14,86 USDC. Orientační 95% interval rozdílu při převzorkování 28denních bloků je 0 až 44,57 USDC.

| Čistý výsledek v USDC | Běžné plnění | Zpoždění 3 min | Nižší účast a vyšší skluz | Běžné bez tří nejlepších dnů |
|---|---:|---:|---:|---:|
| 95 s knihou | −25,39 | −40,35 | −32,94 | −30,92 |
| 97 s filtrem | −10,54 | −20,19 | −16,01 | −16,07 |

## Další vývoj

Následující test má oddělit předpověď pohybu ceny před náklady od předpovědi objemu plnění. U malého nebo neprovedeného nákupu se očekávaná ztráta v penězích může blížit nule i u špatného signálu. Nejprve ověřit, zda odhad směru překoná současný průměr měn a stačí na pokrytí nákladů. Předem zafixovat horizont i hodnocení. Výsledek na této historii bude vyžadovat následný test na nových datech.

## Podklady

Zadání jsou v [plánu 95](plan95.json) a [plánu 97](plan97.json). Lokální výstupy jsou v [připravenosti dat](reports/book94/ready.json), [výsledku 95](reports/decision95/portfolio/result.json), [kontrole účetnictví](reports/decision95/portfolio/review.json), [porovnání měn](reports/decision95/portfolio/selection.json), [studii výstupů](reports/decision95/portfolio/attribution96.json) a [studii rizika](reports/risk97/result.json). Pro opětovné ověření původní simulace bez trénování slouží následující příkazy z kořene projektu.

```powershell
.\.venv\Scripts\python.exe -E -s review95.py
.\.venv\Scripts\python.exe -E -s selection95.py
.\.venv\Scripts\python.exe -E -s attribution96.py
.\.venv\Scripts\python.exe -E -s -m unittest test_account95 test_model95 test_train95 test_replay95 test_selection95 test_risk97
```
