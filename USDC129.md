# Dohánějí altcoiny společný růst BTC a ETH?

**Výběr nejvíce zaostávající měny dlouhodobý přínos neprokázal.** Původní účet ztratil 6,22 USDC. Dodatečný pokus s čekáním na opakovaný signál vydělal 22,66 USDC a bez tří nejlepších dní 9,05 USDC. V novější části historie však po vynechání tří dní ztratil 7,34 USDC.

## Co jsme testovali

Podle [plánu 129](plan129.json) počítáme před začátkem každého dne, jak BNB, SOL, XRP, ADA, LINK a DOGE obvykle reagovaly na změny BTC a ETH. Pro každou měnu odhadujeme samostatný koeficient lineární regrese bez konstanty. Vysvětlující proměnnou je průměr logaritmických výnosů BTC a ETH. Používáme nepřekrývající se patnáctiminutové změny z 28 předchozích úplných dní s kladným obratem v obou krajních pětiminutových úsecích pro příslušnou měnu i oba lídry.

Od 26. července 2025 do 19. prosince 2026 proběhla každých pět minut od 0.20 do 22.15 UTC kontrola. BTC i ETH musely za čtvrt hodiny posílit alespoň o 1 % a všech osm měn muselo mít kladný obrat v obou krajních úsecích. Vybrali jsme měnu s největším rozdílem mezi obvyklou a skutečnou reakcí. Rozdíl musel dosáhnout alespoň dvojnásobku nákladů na běžný nákup a prodej, přibližně 0,60 % v logaritmickém vyjádření.

Ve 447 okamžicích byl splněn společný růst i podmínky obratu. Dostatečné zaostávání nastalo 166krát v 68 dnech. Každý účet začal s 10 000 USDC, držel nejvýše jednu pozici za maximálně 125 USDC a prodával za hodinu od signálu nebo při poklesu o 3 %. V běžném scénáři počítáme s minutovým zpožděním, poplatkem 0,1 % a skluzem 0,05 % na každé straně. Používáme skutečné transakce do 1 % jejich dostupného objemu.

## Předem určené srovnání

| Měna při signálu | Do března 2026 | Od dubna 2026 | Souvislý účet za 512 dní |
|---|---:|---:|---:|
| Nejvíce zaostávající podle modelu | +10,92 | −17,13 | −6,22 |
| Nejsilnější oproti obvyklé reakci | +1,81 | −15,67 | −13,86 |
| Nejslabší bez modelu | −1,02 | −16,65 | −17,67 |
| BTC | −4,44 | −22,30 | −26,72 |
| ETH | +16,57 | −22,97 | −6,42 |

Výsledky jsou čisté v USDC. Každé období a účet mají vlastní kapitál i obsazenost. Původní strategie vyplnila 95 obchodů, 43 se ziskem a 41 částečně. Pětkrát zasáhl ochranný prodej. Hrubý výsledek +18,97 USDC nestačil na poplatky 16,80 a skluz 8,40 USDC.

U všech 166 návrhů jsme navíc vyhodnotili stejnou částku 125 USDC na každé měně bez ohledu na otevřené pozice. Vybraná měna vynesla průměrně 0,123 USDC na návrh, ostatních pět altcoinů průměrně 0,187 USDC. Rozdíl −0,064 USDC má při převzorkování celých dní v 28denních blocích orientační 95% interval od −0,347 do +0,137. Po odečtení obvyklé reakce na další pohyb BTC a ETH činil průměrný logaritmický výnos vybrané měny za 5 minut +0,025 %, za 15 minut −0,007 % a za hodinu −0,194 %. Tyto změny cen před náklady neposkytují přesvědčivý důkaz dohánění.

## Dodatečný test opakovaného signálu

Během otevřené pozice vzniklo 71 dalších návrhů. V nezávislých simulacích daly v součtu +26,60 USDC. Na základě tohoto zjištění jsme vytvořili nový účet, který povolí nákup pouze tehdy, když už během předchozích 60 minut téhož dne nastal kvalifikovaný signál. Může jít o jinou měnu. Rozhodnutí využívá pouze známou minulost, ale pravidlo vzniklo po prohlédnutí výsledků. Zatím jde o vývojovou hypotézu.

| Plnění | Obchody | Čistý výsledek | Bez 3 nejlepších dní |
|---|---:|---:|---:|
| Běžné | 43 | +22,66 | +9,05 |
| Prodleva 3 minuty | 43 | +14,97 | +2,94 |
| Poloviční účast a trojnásobný skluz | 43 | +16,93 | +4,68 |

Z 43 obchodů v 35 dnech bylo 25 ziskových a 25 částečně vyplněných. Výnos činil 0,227 % za celé období při maximálním propadu 0,084 %. Odhadovaný 95% interval čistého výsledku při 5 000 výběrech 28denních bloků sahá od −0,78 do +50,50 USDC. Proti původnímu pravidlu byl rozdíl +28,88 USDC s intervalem od −1,61 do +67,27 USDC. Odhady nezohledňují dodatečný výběr pravidla.

V první části vydělalo čekání 21,48 USDC, od dubna jen 1,17 USDC. Na stejných 43 okamžicích daly nezávislé výpočty s rozpočtem 125 USDC při výběru relativně nejsilnější měny +37,43 USDC, průměr ostatních pěti altcoinů +27,28 USDC. Přínos zřejmě souvisí spíš s načasováním než s volbou zaostávající měny. Pro další test má smysl pravidlo předem zafixovat a vyhodnotit na dalších datech.

## Kontrola

Spustit v pořadí `catch129.py`, `score129.py`, `audit129.py`, `repeat129.py`. Všech 166 signálů jsme znovu sestavili s jinou implementací regrese. Kontrola ověřila 1 328 alternativních výsledků na nezávisle uložených simulacích plnění a součty 90 účetních variant hlavního testu. Při dodatečném přehrání kontrolujeme plnění druhým průchodem jednotlivých transakcí. Běžící virtuální účty se nezměnily.

[Pravidla a výsledky](reports/catch129/result.json) · [Jednotlivé příležitosti](reports/catch129/events.csv) · [Kontrola](reports/catch129/audit.json) · [Opakovaný signál](reports/catch129/repeat.json)
