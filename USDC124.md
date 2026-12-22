# Poznáme při poklesu o 1,5 %, zda má smysl prodat?

**Model zpřesnil odhad rizika, ale hlavních 14 obchodů ponechal beze změny.** Ve větším testu prvních varování se při stejné váze každého dne dřívější prodej oproti původnímu držení nevyplatil. Pravidla virtuálních účtů zůstávají beze změny.

## Postup

Po [pokusu 123](USDC123.md) jsme pro [pokus 124](plan124.json) zvolili jediné rozhodnutí. Sledujeme první uzavřenou pětiminutovou cenu alespoň 1,5 % pod skutečnou simulovanou nákupní cenou. Pozice musí být stále otevřená. Minutová ochrana při poklesu o 3 % má přednost, stejně jako konec čtyřhodinového držení.

V každé z pěti časových etap jsme natrénovali tři modely. První odhaduje pravděpodobnost, že by původní obchod skončil ochranným prodejem. Zbývající dva samostatně odhadují, kolik by dřívější prodej ušetřil nebo stál při obou možných koncích obchodu. Při rozhodování se oba rozdíly váží odhadnutými pravděpodobnostmi. K prodeji stačí kladný očekávaný přínos. Pokud je přínos nulový nebo záporný, platí původní pravidla až do konce obchodu.

Podkladem je 107 tržních ukazatelů, osm údajů o pozici a zbývající doba držení. Zachovali jsme rozdělení v čase, oba jednodenní odstupy a 60 dní pro kalibraci z předchozí studie. Archiv obsahuje 165 746 prvních varování. Poslední trojice modelů využila 125 827 historických případů. V pozdějších etapách lze trénovat na již uplynulých testovacích obdobích. Počty příkladů proto nesčítáme.

## Původní nákupy od 1. listopadu 2025 do 19. prosince 2026

Čisté součty v USDC po poplatcích a skluzu při běžné simulaci. Rozpočet, čas a množství jsou u každé trojice stejné. Po prodeji nepřidáváme nový nákup. Počet vstupních ukazatelů určuje variantu pro nákup. Stejný prodejní model hodnotí všechny varianty. Sady nákupů se překrývají.

| Nákupy | Vyplněno | Varování | Prodej podle modelu | Původní výstup | Prodat při každém varování | Model |
|---|---:|---:|---:|---:|---:|---:|
| 107, přísné | 14 | 6 | 0 | +20,53 | +19,50 | +20,53 |
| 107, běžné | 16 | 8 | 0 | +17,67 | +14,63 | +17,67 |
| 62, přísné | 20 | 12 | 2 | +2,76 | +0,66 | +5,72 |
| 62, běžné | 26 | 15 | 3 | +3,20 | +3,51 | +7,47 |
| Kontrolní nákupy v poledne UTC | 398 | 108 | 59 | −41,94 | −50,66 | −36,27 |

- **Hlavní výsledek** vychází ze 14 nákupů v šesti dnech. Varování nastalo před všemi čtyřmi ochrannými prodeji i u dvou obchodů, které později doběhly do časového limitu. Model pokaždé vyhodnotil čekání jako výhodnější.
- **U 62 vstupů** přinesly dřívější prodeje v obou variantách zlepšení jen ve dvou dnech. Při tříminutové prodlevě zůstala přísná varianta ve ztrátě −2,67 USDC a běžná −4,93 USDC.
- **Kontrolní nákupy** vždy vybíraly nejslabší měnu za předchozí hodinu. Z 59 zásahů pomohlo 36. U obchodů směřujících k ochrannému prodeji ušetřily zásahy celkem 11,42 USDC, jinde ubraly 5,74 USDC. Rozdíl proti původnímu držení byl +5,67 USDC s 95% intervalem od −6,91 do +17,15. Při zpoždění na tři minuty se rozdíl obrátil na −6,19 USDC. Výsledky vycházejí z nezaokrouhlených částek.

## Rozdíl mezi předpovědí rizika a ziskem

V širší diagnostice jsme sledovali každý hypotetický nákup za nejvýše 125 USDC, který dospěl k prvnímu varování. V testovacích částech bylo 120 899 takových případů ve 397 dnech. Ve 32 768 případech by později přišel ochranný prodej. Průměrná kvadratická chyba odhadu pravděpodobnosti klesla z 0,19983 při použití samotné četnosti v kalibračním období na 0,17503. Při stejné váze dní byl odhad zlepšení 0,0270 s 95% intervalem 0,0224 až 0,0318.

Výhodnost prodeje závisí také na velikosti případného zotavení. Model doporučil prodat v 64 128 případech. Při stejných vahách všech varování a započtení nul za ponechané pozice činila změna +0,0256 USDC na varování. Dvacet dní s nejvyšším počtem varování přitom obsahovalo 21 741 případů. Po jejich odebrání vychází −0,0016 USDC na varování. Tento výběr dní je pouze zpětná kontrola.

Podle předem stanovené metriky nejdřív počítáme průměr na varování uvnitř každého dne a pak průměr přes dny. Model vyšel o **0,0412 USDC hůře než držení** s 95% intervalem od −0,0648 do −0,0177. Oproti prodeji při každém varování vyšel o 0,0530 USDC lépe. Přibližné intervaly používají 5 000 výběrů 28denních bloků se zachováním všech 414 kalendářních dní včetně dní bez varování a pevným jmenovatelem 397. Příklady se překrývají a nejsou výnosem jednoho účtu.

Dodatečně jsme spočítali varování za posledních 12 dokončených pětiminutových úseků daného dne, bez právě hodnoceného okamžiku. Hranici stanovil 90. percentil z tréninkových hodin příslušné etapy. Při vysokém počtu varování přišel ochranný prodej v 28,7 % případů, jindy ve 25,7 %. Kdybychom dovolili modelu zasáhnout jen v rušných obdobích, při stejném vážení dní by změna proti držení činila −0,0144 USDC na varování. Interval −0,0268 až +0,0013 nedokládá zlepšení.

## Kontrola a rozhodnutí

Znovu jsme vypočítali všech 120 899 testovacích předpovědí, prošli 1 471 pokusů o nákup napříč scénáři a ze známých cen a původních objednávek ověřili 439 varování. Všechny výsledky pocházejí z opakovaně použité vývojové historie. Podmínky pro nasazení zůstávají nesplněny. Pro další vývoj má větší smysl zjistit, zda lze stejným odhadem rizika pomoci už při výběru nákupu.

Spustit v prostředí projektu v pořadí `alerts124.py`, `model124.py`, `replay124.py`, `audit124.py`, `intensity124.py`.

[Trénink a diagnostika](reports/alerts124/fit.json) · [Výsledky](reports/alerts124/result.json) · [Obchody](reports/alerts124/trades.csv) · [Ověření](reports/alerts124/audit.json) · [Počet varování](reports/alerts124/intensity.json)
