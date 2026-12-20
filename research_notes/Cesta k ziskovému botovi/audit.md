# Nezávislá kontrola virtuálních účtů 26 a 27

## Kolik zbývá po skutečně simulovaných nákladech?

### Takeaway

Při zachování stejných obchodů a množství nepomůže ani úplné odstranění skluzu, pokud poplatek zůstane 10 bp na stranu. Od ledna 2025 by účet 26 snesl celkově jen 2,03 bp na stranu, účet 27 je od té doby na uzavřených obchodech v minusu i bez nákladů. [Obchody 26](../../reports/regime26/grid/98a7f8736e7a534c/trades.csv) a [prodeje 27](../../reports/periodic27/exits.csv)

### Cited Findings

Přepočet v Pythonu po řádcích s chybou proti uloženému čistému výsledku menší než 1e−10 USDT. Období od 1. 1. 2024 do 19. 12. 2026 UTC, roky podle prodeje. Hrubý i čistý výsledek v USDT. Bod zvratu je souhrnný symetrický náklad v bp za jednu stranu. Záporná hodnota znamená ztrátu už před náklady. [26 average/swing/base](../../reports/regime26/grid/98a7f8736e7a534c/trades.csv), [27 free](../../reports/periodic27/exits.csv), [nákupy 27](../../reports/periodic27/entries.csv)

| Účet a rok | Uzavřeno | Hrubě | Čistě 10 + 5 bp | Bod zvratu | Pouze 10 bp |
|---|---:|---:|---:|---:|---:|
| 26 2024 | 136 | +73,93 | +23,28 | 21,89 | +40,16 |
| 26 2025 | 186 | +23,96 | −45,33 | 5,19 | −22,23 |
| 26 2026 | 82 | −10,47 | −40,63 | −5,21 | −30,58 |
| 26 vše | 404 | +87,42 | −62,68 | 8,74 | −12,65 |
| 27 2024 | 421 | +114,39 | −41,57 | 11,00 | +10,41 |
| 27 2025 | 502 | +11,45 | −173,64 | 0,93 | −111,94 |
| 27 2026 | 253 | −16,45 | −106,52 | −2,74 | −76,50 |
| 27 vše | 1 176 | +109,38 | −321,73 | 3,81 | −178,03 |

- Z 1 177 nákupů účtu 27 je 1 176 spárováno přes start_ms, měnu, cenu a částku. Zbytek je ETH z 18. 12. za 120,9784 USDT, cena 1 490,19, poslední ocenění 1 565,00 po aplikaci prodejních nákladů dává +5,6927 USDT. Proto účet 27 vykazuje −316,04 celkem a −100,83 v roce 2026. Účet 26 se v obou souborech obchodů shoduje na všech 404 řádcích. [Nákupy](../../reports/periodic27/entries.csv), [historie](../../data/periodic27/history.npz), [roční souhrn](../../reports/periodic27/annual.csv), [periodic27.py, ř. 87–126](../../periodic27.py#L87), [kontrolní kniha 26](../../reports/regime26/grid/98a7f8736e7a534c/comparison-trades.csv)
- Nákupní faktor B = 1,001 × 1,0005, prodejní S = 0,999 × 0,9995. Za každý obchod X = cost/B, Y = proceeds/S u 26 nebo X × exit_px/entry_px u 27. Součty X a Y jsou 49 989,05451 a 50 076,47437 u 26, 143 649,99231 a 143 759,37656 u 27. Hrubý výsledek G = Σ(Y−X), čistý Σ(SY−BX). Poplatek = 0,001 Σ(1,0005X + 0,9995Y) činí 100,07 a 287,41, skluz = 0,0005 Σ(X+Y) činí 50,03 a 143,70. Při symetrické sazbě c bp by zbylo G − c Σ(X+Y)/10 000. Bod zvratu je 10 000 G/Σ(X+Y). [Plnění 26](../../waves26.py#L79), [plnění 27](../../periodic27.py#L21), [parametry](../../reports/periodic27/manifest.json)
- Při stejných množstvích a cenách by 5 bp celkem za stranu znamenalo +37,39 / −34,32, při 7,5 bp +12,37 / −106,17, při 16 bp −72,68 / −350,47 USDT. Poslední varianta přibližuje dodatečný plný spread 2 bp při vstupu i výstupu, účtovaný polovinou na každé straně. Historické minutové první ceny nejsou středy rozpětí a simulace explicitně nesleduje spread. Současný model 27 požaduje pohyb 10 000(B/S−1) = 30,045 bp za celý obchod, pozorovatel navíc od předpovědi odečítá aktuální spread a nakupuje za ask, prodává za bid. [Data 27](../../periodic27_data.py#L35), [pravidlo](../../periodic27.py#L25), [pozorovatel](../../periodic27_watch.py#L70)
- Při skutečném přehrání s tříminutovým zpožděním vyšly výsledky −96,90 / −345,44, při 15 bp skluzu plus 10 bp poplatku −163,59 / −371,78 USDT včetně otevřených pozic. V posledním scénáři má 27 jen 628 uzavření, protože se mění i práh nákupu. [Souhrn 26](../../reports/regime26/grid/98a7f8736e7a534c/summary.csv), [souhrn 27](../../reports/periodic27/summary.csv)
- Popisná nejistota při výběru celých měsíců s vracením. Pro každý účet zvlášť 36 měsíčních součtů uzavřeného čistého P&L v pořadí od ledna 2024, včetně nuly u dubna 2026 pro 26 a neúplného prosince. Indexy NumPy `default_rng(26).integers(36,size=(10000,36))`, percentily 2,5 a 97,5 součtů −168,57 až +40,17 pro 26 a −542,17 až −115,64 pro 27. Bez opravy na výběr strategie, změny režimu a vztahy mezi měsíci. [Zdroj 26](../../reports/regime26/grid/98a7f8736e7a534c/trades.csv), [zdroj 27](../../reports/periodic27/exits.csv)

### Inferences

- Změna poplatku nebo pasivní plnění může změnit i to, které obchody se provedou. Zde jde o citlivost již provedených transakcí. Případná simulace pasivního příkazu musí zahrnout neprovedené pokyny a nepříznivý pohyb po plnění.
- Ve 2026 je znaménko obou hrubých součtů záporné. To stačí k odmítnutí hypotézy, že současné ztráty vysvětlí pouze cena exekuce. Nepotvrzuje to trvalou změnu procesu.

### Gaps

- Skutečné sazby, oboustranná hloubka, čekání ve frontě a dosažitelný spread v těchto okamžicích nejsou v minutových knihách. Odhad 5 bp skluzu nelze bez měření interpretovat jako dodatečný skluz nad celý spread nebo jako jeho přesnou náhradu.

## Proč 27 ztrácí a co se dá ověřit bez nového modelu?

### Takeaway

Výstup za jinou příležitostí zvyšoval obrat. Pouhé vypnutí této větve by ztrátu snížilo o 112,37 USDT a ponechalo všechny tři roky záporné. Výsledek je dodatečná diagnostika známých dat. [Předpovědi](../../reports/periodic27/predictions.npz), [tržní data](../../data/periodic27/history.npz), [rozhodnutí a simulace](../../periodic27.py#L30)

### Cited Findings

- Součet výstupů podle důvodu. Při nekladném výhledu 574 prodejů, 321 ziskových, čistě +550,74 USDT. Při výhodnější alternativě 351, z nich 189 ziskových, čistě +338,58. Při ochranném výstupu 251, žádný ziskový, −1 211,05. Nejhorší pohyb vstupní vůči výstupní ceně byl −9,50 % před náklady. Po 321 z 351 prodejů za alternativou následuje nový nákup hned při další čtvrthodině, 28 z těchto nákupů se vrátilo ke stejné měně. [Prodeje](../../reports/periodic27/exits.csv), [nákupy](../../reports/periodic27/entries.csv)
- Vlastní přehrání z uložených dat ověřilo kontrolní součet historie a obou skriptů podle manifestu, časovou návaznost 104 064 kontrol a všech 1 176 základních uzavření podle obou časů, měny, důvodu a čistého výsledku s tolerancí 1e−8 USDT. Měním jen větev prodeje kvůli alternativě na držení. V normálním scénáři zůstává 841 uzavření, hrubě +99,73, konečný výsledek s oceněním ETH −203,67, propad 2,37 % proti 3,62 %, po letech −45,74 / −66,93 / −91,00. Zlepšení v roce 2025 činí 106,71 ze 112,37 USDT. Při zpoždění 3 minut −241,95 a při dražším skluzu −243,77. [Manifest](../../reports/periodic27/manifest.json), [kontrola základu](../../reports/periodic27/annual.csv), [vstupy](../../data/periodic27/history.npz), [skóre](../../reports/periodic27/predictions.npz)
- Pro reprodukci v samostatném procesu v kořeni projektu lze použít i původní funkci replay. Následující kód nic neukládá. [Zdroj simulátoru](../../periodic27.py#L87)

```python
import numpy as np
import periodic27 as p
with np.load("data/periodic27/history.npz") as a, np.load("reports/periodic27/predictions.npz") as b:
    t, w = b["t"], b["scores"]
    use = a["t"] >= t[0]
    assert np.array_equal(a["t"][use], t)
    m, v = a["marks"][use], a["fills"][use]
original = p.decide
def hold_instead(scores, held, *args, **kwargs):
    row = original(scores, held, *args, **kwargs)
    return ("hold", held, "positive") if row[2] == "alternative" else row
try:
    for p.decide in (original, hold_instead):
        for delay, slip in [(1,.0005), (3,.0005), (1,.0015)]:
            buys, tx, curve, asset, dd, missed = p.replay(t,w,m,v,slip=slip,delay=delay)
            cuts = [t.searchsorted(p.stamp(f"{year}-01-01")) for year in range(2024,2028)]
            print(len(tx), dd, curve[-1]-10000, np.diff(curve[cuts]))
finally:
    p.decide = original
```

- Účet 27 se učí průměr hrubých pohybů v 1, 4, 12 a 24 hodinách. Pro všech 1 177 vstupů free sedí uložený cíl y s průměrem 10 000 × (cena za k kontrol / vstupní cena − 1), k = 4, 16, 48, 96. Ceny z fills[i+k,asset,0,0], kladný objem fills[i+k,asset,0,2] vč. k = 0. I poslední ETH má všechny budoucí ceny, poslední 19. 12. V 912 z 1 176 sousedních dvojic začíná další obchod před uplynutím 24 h. [Cíle](../../periodic27_data.py#L119), [historie](../../data/periodic27/history.npz), [nákupy](../../reports/periodic27/entries.csv)
- Po letech v pořadí průměr předpovědí a průměr skutečných cílů v bp u těchto vstupů. Rok 2024 měl 421 vstupů a 56,23 proti 96,34, 2025 měl 502 a 91,24 proti 32,79, rok 2026 měl 254 a 104,81 proti 30,67. Celkem 81,65 proti 55,07. Od 2025 pouze 95,80 proti 32,08 bp a hypoteticky 2,03 bp čistě po přepočtu (1 + y/10 000) × S/B − 1 na bp. Po odebrání jediného UTC dne s největším součtem y v tomto úseku zbývá průměr 21,18 bp hrubě. [Predikce](../../reports/periodic27/entries.csv), [historie](../../data/periodic27/history.npz)

### Inferences

- Podmíněný průměr cíle není obchodovatelná bilance. Rozdělení pozice do čtyř prodejů by změnilo obsazenost účtu, nové vstupy, minimální velikost pokynu a riziko. Výběr obchodů je dán původními výstupy. Ekonomický přínos jiného řízení pozice lze vyčíslit pouze novým přehráním celé cesty.
- Ztráty spojené s ochranou neříkají, co by se stalo bez ochrany. Ochranný prodej je z definice reakcí na ztrátu. Stejná logika vysvětluje, proč kladný součet prodejů za alternativou nesvědčí o užitečnosti pravidla.

### Gaps

- Po hodnocení známých roků chybí nové nezávislé období a rozlišení vlivu predikce, odlišných výstupů a měnící se skladby příležitostí.

## Kterému směru dát přednost a čemu nevěřit?

### Takeaway

Nejvíc smyslu má ověřit stávající hlavní signály účtu 11 bez povinných doplňků za srovnatelných limitů a realistických podmínek. [Srovnání rozvrhů](../../UCET_20_TYDNY.md#L5), [výsledky 11](../../reports/strength/summary.csv)

### Cited Findings

- U 26 modely používají dvě jednotlivá předchozí léta, vstupy z uzavřených minut a cíle uzavřené do půlnoci. U 27 je jeden dvouletý trénink s vynecháním příkladů do 24 h + 1 min před hranicí, okna přes mezery jsou rozpojena. Historie použitá k vývoji se opakuje. [26 data](../../grid26_data.py#L23), [26 rozdělení](../../grid26.py#L43), [27 příprava](../../periodic27_data.py#L132), [27 rozdělení](../../periodic27.py#L55), [omezení](../../VYLEPSENI.md#L103)
- Porovnání 26 se stejnou vahou obchodů. Výběr měny proti průměru všech osmi v témže okamžiku vynesl +14,79 bp, popisný interval z měsíců +2,19 až +25,99, ale skutečný průměr byl čistě −13,04 bp. Po letech přínos výběru +30,24 / +11,53 / −3,41 bp, poslední interval −37,96 až +35,41. Přínos načasování +4,65 s intervalem −10,21 až +19,11. Měřeno jen v obchodovaných okamžicích a dnech, alternativy zahrnují zvolenou měnu. RMSE modelu ve všech třech ročnících nepatrně horší než konstantní průměr. [Atribuce](../../reports/regime26/grid/98a7f8736e7a534c/attribution.csv), [výpočet](../../grid26_selection.py#L15), [metriky](../../reports/regime26/grid/98a7f8736e7a534c/metrics.csv)
- U 26 přesáhlo 32 obchodů 1 % skutečného obratu minuty na jedné nebo obou stranách, maximum 37,41 %. U 27 stejné kritérium splňuje 64 uzavřených obchodů po sjednocení obou stran, maximum 61,53 %. Historie omezí nákup předchozím obratem a zohlední nenulový objem minuty plnění, cenu ale bere z jejího začátku. Pozorovatel čeká na novější snímek alespoň minutu po rozhodnutí, záměr vyprší po čtyřech minutách, kontroluje nabídku, poptávku, spread při nákupu a hloubku při prodeji. Rozhodnutí se může opozdit vůči čtvrthodině. [Plnění 26](../../waves26.py#L79), [historie 27](../../periodic27.py#L87), [pozorovatel 27](../../periodic27_watch.py#L70), [deník 26](../../reports/regime26/grid/98a7f8736e7a534c/trades.csv), [nákupy 27](../../reports/periodic27/entries.csv), [prodeje 27](../../reports/periodic27/exits.csv)
- U 26 je propad 0,95 % počítán jen po uzavření obchodů. U 27 jsou ocenění každých 15 minut. Oba mají jednu pozici nejvýše 1,25 % z 10 000 USDT na začátku. [Výpočet 26](../../waves26.py#L171), [výpočet 27](../../periodic27.py#L87), [srovnání](../../VYLEPSENI.md#L9)
- Účet 11, main/both/normal, leden 2022 až listopad 2026, 330 obchodů, 18,03 % ročně, maximální propad 8,17 %, horší plnění 13,09 % ročně. Po vynechání vstupů v listopadu 2024 vyšlo 12,57 % a 8,10 %. Nový start od 2025 vychází 12,30 % a 9,40 % oproti 12,17 % a 9,71 % u předchůdce fixed. Rok 2026 do listopadu v souvislé simulaci +2,72 % a +1,92 % za období. [Výsledky](../../reports/strength/summary.csv), [roky](../../reports/strength/years.csv), [metodika](../../README.md#L287)
- Nezávislý součet pnl u 330 řádků main/both/normal souhlasí s +12 588,17 USDT. Průměr 10 000 × pnl/basis je +181,38 bp, v roce 2026 jen +44,86 bp na 34 obchodech. Prostý součet 125 × pnl/basis dává +748,20 za celé období, v roce 2026 +19,07. Tím se pouze srovnává nominál, beze změny souběhů a plnění. [Deník 11](../../reports/strength/trades.csv)
- Týdenní doplňky účtu 20 zvýšily počet kladných týdnů ze 49 na 192 z 256 a snížily konečný zůstatek o 64,24 USDT. Cíl 30 % ročně při propadu do 20 % je původní kontext. Účet 11 jej v běžném scénáři splnil jen ve 12 ze 48 překrývajících se ročních testů. [Týdenní srovnání](../../UCET_20_TYDNY.md#L3), [překrývající se okna](../../README.md#L301)

### Inferences

- Ve zkoumaných funkcích není patrný přímý únik budoucích cen do prediktorů. Větší hrozbou je opakované vybírání z mnoha modelů na známých datech, pevný výběr měn a rozdíl mezi historickou aproximací a proveditelným příkazem.
- U kandidáta 11 držet pravidla předem pevná, současně sledovat předchůdce a hotovost a měřit změny od času rozhodnutí po skutečně dostupnou kotaci. Při změně pravidel začít novou kohortu. Testovat na stejné expozici i při původním riziku odděleně.

### Gaps

- Nový výkon účtu 11 po sjednocení limitů, včetně příležitostí vypadlých kvůli souběhu pozic a nedostatku hloubky, dosud nebyl tímto přepočtem změřen. Stejně tak chybí skutečně neviděná série pro výsledný výběr.

## Je účet 11 přenositelný na BTC/USDC či BTC/EUR?

### Takeaway

BTC je hlavně ukazatel tržního režimu. Samostatný pár stačí pro kontrolu příjmu dat a plnění. Přenos hypotézy 11 vyžaduje více měn, dostatečnou likviditu a explicitní kontrolu hlavních ziskových dnů. [Program strategie](../../strength_plan.py#L48), [výpis simulace](../../reports/strength/trades.csv)

### Cited Findings

- Hlavní koš obsahuje BTC, ETH, BNB, SOL, XRP, ADA, LINK, DOGE. Archiv sestavuje symbol připojením USDT a názvy v generátoru používají poslední čtyři znaky jako kotaci. U EUR je nutné změnit i převod mezi označením aktiva a páru. [Koš a stahovač](../../spot_archive.py#L14), [výběr](../../strength_plan.py#L48), [objednávky](../../shape_screen.py#L33)
- Jsou to nákupy za dostupnou hotovost a prodeje vlastněného množství v jednom denním bloku bez půjček a krátkých pozic. V souboru main/both/normal připadá na 165 aktivních dní 330 plnění, jen 36 dní má jediný vstup. Nejvyšší součet basis za den dělený zůstatkem na začátku dne je 60 %. Výpočet velikosti používá RSI, dělení rozpočtu, přesun části mezi lídry, omezení pro slabou likviditu a poloviční limit po stopu v příštích sedmi dnech daného páru. [Účetní kontrola](../../exits.py#L412), [RSI](../../technicals.py#L32), [historie stopů](../../risk_policy.py#L40), [velikost](../../strength_plan.py#L48), [deník](../../reports/strength/trades.csv)
- Na 31 koncích dne BTC se testuje růst přes 5 % týdně i 10 % za 30 dní a oba logaritmické výnosy po dělení denním kvadratickým průměrem logaritmických výnosů a odmocninou počtu dní přes 1. Při chybějícím průběžném denním závěru může historická funkce přejít na pevná kritéria. V růstovém režimu se vybírají týdenní lídři a zohledňují dvoudenní lídři, jinak první společný termín prudkých propadů vůči historii nebo trhu při vysokém obratu. Odrazy pracují s průměrem celého koše. [Síla BTC](../../btc_strength.py), [plán](../../strength_plan.py#L48), [výpočet odrazů](../../walkforward.py#L35), [první termín](../../exits.py#L84), [dokumentace](../../README.md#L289)
- Rozdělení P&L v původním běhu podle součtu pnl, bez přepočtu dalších pozic. Z růstů je +6 834,44 USDT a z odrazů +5 753,73. Samotných 34 BTCUSDT obchodů dalo +128,19 USDT z celkových +12 588,17 při běžném plnění, při horším plnění BTCUSDT −12,82. ADA, XRP a DOGE dohromady +8 477,98 USDT v běžném scénáři. Šest souběžných odrazů dne 10. října 2025 od 21.31 UTC přineslo +2 176,66 USDT. [Deník main/both](../../reports/strength/trades.csv)
- Základ má minutovou prodlevu, váženou cenu obchodů, až 2 % objemu minuty, poplatek 10 bp a skluz 5 bp na každé straně. Thin používá 0,5 % objemu a 20 bp skluzu, late tři minuty prodlevy. Běžné pravidlo pro odrazy počítá s limitem 210 minut a růstové do konce dne, obě zahajují postupný odprodej s předstihem 30 minut. [Náklady](../../engine.py#L39), [typy a scénáře](../../exits.py#L40), [plnění](../../exits.py#L220), [odrazy](../../strength_replay.py#L19), [růsty](../../strength_plan.py#L70)
- Důležitá negativní kontrola od ledna 2025 do konce listopadu 2026. Při vynulování tří nejlepších denních procentních výnosů klesá kumulativní výkon main/both/normal/recent z 24,86 % na 4,88 %, thin z 18,75 % na 0,22 %. U sekundového vstupu po 10 sekundách s trváním 60 sekund omezeného směrovým objemem thin/side/strict/recent je výnos 8,13 % ročně, po odebrání tří nejlepších dnů −0,27 % kumulativně. Jde o součin zbývajících denních faktorů beze změny budoucích rozhodnutí. Tato kontrola má jinou jednotku než roční výnos. [Minuty](../../reports/strength/summary.csv), [výpočet](../../exits.py#L470), [sekundy](../../reports/strength/seconds.csv), [mapování strict na both](../../strength_seconds.py#L40), [výpočet](../../second_replay.py#L168)
- Slabší osmička blind/both na stejném období zkoušky dává jen 1,53 % ročně při běžném a 0,37 % při horším plnění. Ve druhém scénáři zůstal jeden nedokončený obchod. Jde o známá vývojová data. Čekání na první nákup z překrývajících se startů v 07.10 UTC má v recent medián 22,71 dne a jen 36,9 % startů vedlo do 14 dní k nákupu. [Kontrolní výsledky](../../reports/strength/checks.csv), [omezení](../../README.md#L303), [čekání](../../reports/strength/wait.csv), [metodika](../../waiting_time.py#L44)

### Inferences

- Zafixovat účet 11 jako hypotézu, ověřit na společných úsecích původní USDT versus všechny dostupné páry cílové kotace. Pokud chybí byť jediný člen, udělat i shodný zúžený kontrolní koš USDT. Rozdíl způsobený vynecháním aktiva jinak splývá s efektem kotace. Přepočítat veškeré indikátory i obraty v cílové měně. Zvlášť lze testovat zachování USDT jako zdroje signálů s následným nákupem na jiném trhu. Pro samotné BTC vytvořit vlastní hypotézu s odpovídajícím benchmarkem.
- Nejmenší rozumná datová sada zahrnuje synchronizované 15minutové ceny a objemy všech členů včetně objemu agresivních nákupů s historií na rozběh, nejméně 31 denních závěrů BTC před startem, minutové ceny a obraty v oknech exekuce, časově platné dostupnosti párů a parametry pokynů. Bez reálné knihy přiznat aproximaci a otestovat zvlášť skutečné nabídky, zpoždění a částečná plnění. U prudkých návratů, zejména 10. 10. 2025, ověřovat i odchylku od dosažitelné nákupní ceny.

### Gaps

- Ve výpisu cest pod data se nepodařilo najít USDC ani BTCEUR. Obsah všech databází a komprimovaných archivů nebyl rozbalen. Podle názvů nelze vyloučit dílčí podklady. Chybí důkaz úplné překrývající se historie, historické i aktuální způsobilosti jednotlivých trhů a poplatků uživatelova účtu.
