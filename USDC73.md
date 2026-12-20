# Kdy nakoupit a kdy raději počkat

20. prosince 2026 · Binance Spot · historické simulace · 1. ledna 2025 až 30. listopadu 2026

**Po potvrzení růstu vydělal účet 2,21 USDC za 699 dní.** Při delším čekání na provedení, vyšších nákladech i po vynechání tří nejlepších dní skončil ve ztrátě. Výhoda zatím není průkazná. Běžící účty se nemění.

Všechny varianty začínají s 10 000 virtuálními jednotkami měny účtu. Nákup omezujeme na 125 a současně 1,25 % hotovosti. Běžné náklady na každé straně činí 0,1 % poplatku a 0,05 % skluzu. Prodleva je jedna minuta. Zátěžové testy používají prodlevu tři minuty nebo polovinu dostupného objemu a trojnásobný skluz. Účet smí držet jedinou pozici. Při obsazení vynechá další příležitosti. [Pravidla prodeje a rizika](plan40.json) zůstávají společná.

## Pokus 70 · Naučená volba mezi dvěma časy

Ze starších [příkladů 51](USDC53.md) počítáme rozdíl čistých výsledků nákupu teď a nákupu téže měny o 15 minut později. Na posledním rozhodnutí dne je alternativou zůstat v hotovosti. Účet smí v obou případech prodat jen podle předem daných pravidel. Model dostal 34 údajů o trhu a 12 dalších z poslední jedné a pěti uzavřených minut. Na každé čtvrtletí se učil jen na starších dnech s jednodenní mezerou. Odhad hodnoty čekání vznikl před nákupem.

Nejdřív jsme ověřili shodu s původními simulacemi všech tří modelů na minutových datech. Potom jsme postavili vedle sebe čtyři způsoby práce se stejnými návrhy. Částky jsou v USDC po nákladech.

| Model | Hned | Vždy za 15 minut | Zvolit čas podle odhadu | Při odmítnutí znovu posoudit trh |
|---|---:|---:|---:|---:|
| 68 hlavní test | −37,30 | −76,89 | −80,19 | −10,74 |
| 53 kontrola | +1,61 | +16,29 | −5,32 | −11,01 |
| 69 kontrola | −138,97 | −92,29 | −136,41 | −57,76 |

Při závazném odkladu zůstane rezervovaná stejná měna a následující čtvrthodina. Při novém posouzení nemá původní návrh přednost. U modelu 68 vyšlo zlepšení novým posouzením o 26,56 USDC s orientačním 95% intervalem od −8,27 do +63,67. Ztráta v lednu až listopadu 2026 se přitom zvýšila z 8,46 na 15,37. Žádný ze 72 účtů nesplnil podmínky. Nezávislý výpočet potvrdil 13 816 obchodů.

[Plán](plan70.json) · [Trénink](reports/timing70/models.csv) · [Účty](reports/timing70/simulation.csv) · [Rozhodnutí](reports/timing70/decisions.csv) · [Intervaly](reports/timing70/intervals.csv) · [Kontrola](reports/timing70/audit.json)

## Pokus 71 · Čekání na nižší cenu

Pro všech 584 návrhů modelu 68 jsme ověřili 116 denních archivů Binance o velikosti 688,05 MB. Obsahují 47 883 732 transakcí. Souhlasily kontrolní součty, posloupnost ID, čas, minutové ceny, počty i objemy. Při okamžitém vstupu čerpáme až 1 % jednotlivých nákupů od uplynutí prodlevy během jediné minuty. Po dosažení plánované částky končíme. Výsledek se tím změnil z −37,30 na −27,81 USDC. Rozdíl způsobila změna odhadu plnění.

U limitní varianty jsme zvolili cenu o 0,30 % pod posledním známým závěrem. Od uplynutí prodlevy do další čtvrthodiny započítáváme jen část objemu prodejů přísně pod hranicí. Bot platí celou limitní cenu a běžné modelové náklady. Na prodej používáme postupně skutečný objem aktivních prodejů po prodejním signálu. Ani jednotlivé transakce nedokládají pořadí ve frontě, množství dostupné vlastnímu příkazu či přesné plnění. Jde o simulaci bez zaokrouhlení na burzovní krok.

Na stejných 163 původních vstupech a při původních rozpočtech by limitní nákup minul 53 příležitostí, z toho 30 ziskových. Jejich čistý součet při okamžitém nákupu činil +43,55 USDC. U 110 proveditelných nákupů se výsledek zlepšil z −71,35 na −61,53 USDC. Poté jsme nechali účty rozhodovat samostatně včetně nových příležitostí po odmítnutých nákupech. Kontrola přímo z úplných denních souborů potvrdila 903 provedených a 183 neprovedených nákupů.

[Plán](plan71.json) · [Archivy](reports/limit71/archives.csv) · [Rozsah](reports/limit71/coverage.csv) · [Shodné vstupy](reports/limit71/fixed.csv) · [Účty](reports/limit71/simulation.csv) · [Náklady](reports/limit71/costs.csv) · [Kontrola](reports/limit71/audit.json)

## Pokus 72 · Potvrzení směru

Při volném účtu sledujeme po návrhu první uzavřenou minutu s obchody, kdy cena stoupne nebo klesne alespoň o 0,30 % oproti závěru před návrhem. Pokud první přijde růst, začne běžet prodleva a až potom bot může nakoupit. První pokles tuto možnost ruší. Pro opačný směr vedeme samostatný kontrolní účet. Nákup musí proběhnout do následující čtvrthodiny. Pohyb před samotným obchodem botovi nepřičítáme.

| Účty s přehráním transakcí | Obchodů | Ziskové | Běžný výsledek | Tři minuty | Menší objem a vyšší skluz | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| Hned | 163 | 66 | −27,81 | −26,06 | −51,64 | −63,39 |
| Limitní cena | 140 | 50 | −53,39 | −59,05 | −85,85 | −80,73 |
| První pohyb nahoru | 120 | 51 | +2,21 | −7,05 | −15,93 | −38,76 |
| První pohyb dolů | 117 | 44 | −17,12 | −27,02 | −30,98 | −47,91 |

Po potvrzení růstu účet nakoupil ve 42 dnech. Z hrubých +42,29 USDC zbývá po poplatcích 26,72 a skluzu 13,36 čistých +2,21 USDC. Nejhlubší propad hodnoty účtu při minutovém ocenění byl 0,376 %. Za prvních jedenáct měsíců 2026 vyšlo +1,93 USDC na 20 obchodech. Při 5 000 výběrech 28denních bloků vychází orientační 95% interval celkového výsledku od −45,05 do +53,97 a zlepšení oproti okamžitému nákupu od −15,54 do +87,94 USDC. Kontrola ověřila 1 459 rozhodnutí a 710 nákupů včetně následných prodejů.

Na původních 163 nákupech se v 89 případech nejprve potvrdil růst. V těchto případech by okamžitý nákup přinesl −5,15 USDC, zatímco skutečné čekání na potvrzení −23,16. Dalších 73 návrhů nejprve kleslo a jeden žádnou hranici včas nepřekonal. Kladný výsledek průběžného účtu závisí na dalších nákupech, které se uvolnily jiným pořadím rozhodnutí.

[Plán](plan72.json) · [Původní návrhy](reports/confirm72/fixed.csv) · [Samostatné účty](reports/confirm72/simulation.csv) · [Náklady](reports/confirm72/costs.csv) · [Intervaly](reports/confirm72/intervals.csv) · [Kontrola](reports/confirm72/audit.json)

## Pokus 73 · Pomohl směr nebo vynechání části nákupů?

Ze 120 uskutečněných nákupů mělo 84 stejný čas návrhu a stejnou měnu jako při okamžitém nákupu. Okamžitá varianta na nich vydělala 3,95 USDC. Po potvrzení růstu tyto společné návrhy prodělaly 15,27 USDC. Dalších 36 nově dostupných návrhů přineslo 17,48 USDC. Tím se účet dostal na +2,21 USDC.

V tisíci simulacích jsme nechali boty počkat na první stejný pohyb o 0,30 % a při každém volném rozhodnutí přijmout návrh s pravděpodobností 50 % bez ohledu na směr. Každý účet měl vlastní zůstatek, pozice a omezení rizika. Při kontrole se ukázalo, že původní časové okno připouštělo na konci čtvrthodiny potvrzení o minutu později, než umožňuje celé plnění. Okno jsme opravili a znovu přehráli všechny varianty 72 a 73. U původních šesti účtů se zisky ani počty obchodů nezměnily.

| Pravidlo | Obchody | Čistý výsledek v USDC |
|---|---:|---:|
| Vždy po prvním pohybu | 163 | −21,40 |
| Jen při prvním poklesu | 117 | −17,12 |
| Náhodné přijetí, průměr 1 000 účtů | 120,1 | −12,99 |
| Jen při prvním růstu | 120 | +2,21 |

**191 z 1 000 náhodných účtů dorovnalo nebo překonalo potvrzení růstu.** Prostředních 95 % náhodných výsledků spadalo mezi −44,25 a +19,43 USDC. Rozdíl proti průměru náhodných účtů byl +15,20 s orientačním 95% intervalem od −14,19 do +49,24 USDC při opakovaném výběru bloků po 28 dnech. Všechna srovnání používají stejné historické dny. Nelze z nich odvozovat pravděpodobnost budoucího zisku.

Žádná z variant nesplnila podmínky pro další nasazení. Pokusy 71 až 73 zůstaly pouze na USDC. Největší nejistotou je, zda lze při rozhodování předem poznat, kdy se vyplatí ponechat účet volný pro následující příležitosti. Pro další učení dává smysl měřit rozdíl výsledku do konce dne po přijetí a po odmítnutí návrhu se stejnou následnou strategií. Takový rozdíl lze použít jen jako výsledek starých tréninkových příkladů.

[Plán](plan73.json) · [Rozklad společných vstupů](reports/chance73/overlap.csv) · [Původní návrhy](reports/chance73/fixed_summary.csv) · [Náhodné účty](reports/chance73/simulation.csv) · [Intervaly](reports/chance73/result.json) · [Kontrola](reports/chance73/audit.json)

## Opakování

Potřebujeme místní data z pokusů 40, 51, 53, 55, 68 a 69. Skript source71.py doplní chybějící denní soubory z veřejného archivu. Skript chance73.py zopakuje také pokus 72 a předá přehraná data kontrolním účtům.

```powershell
.\.venv\Scripts\python.exe timing70.py
python replay70.py
python audit70.py
python source71.py
python limit71.py
python audit71.py
python chance73.py
python audit72.py
python review73.py
python -m unittest test_timing70
```
