# Nákup předem připravenou nabídkou při rychlém propadu

**Čekající nabídky ztratily za 539 dní 33,48 USDC.** Nákup po skončení příslušných pěti minut vydělal 67,53 USDC, ale po odstranění tří nejlepších dní ztratil 23,35 USDC. U stejných signálů s delší prodlevou klesl výsledek pod nulu. Obě varianty zůstávají vývojovými simulacemi.

## Nová příležitost

Od 29. června 2025 do 19. prosince 2026 jsme každých pět minut od 0.05 do 22.15 UTC kontrolovali osm párů vůči USDC. Dle [plánu 126](plan126.json) má každý pár rezervu 125 USDC z počátečních 10 000. Na každé měně lze nakoupit nejvýše jednou za den, celkem tak může být současně v pozicích nebo rezervováno nejvýše 1 000 USDC. Po vyplnění nabídky už další nákup téže měny v daném dni nepovolujeme.

Pokud v posledních pěti minutách proběhl obchod, simulujeme nabídku 3 % pod poslední známou cenou zaokrouhlenou dolů na čtyři platné číslice. Běžně čekáme jednu minutu. Je-li poslední uzavřená cena v okamžiku aktivace již na limitu nebo pod ním, nabídku přeskočíme. Nabídka zaniká při další pětiminutové kontrole. Tento postup lze uplatnit samostatně bez předpovědi modelu a bez současného propadu ostatních měn.

- **Čekající nabídka** se vyplní pouze při skutečném prodeji pod limitem. Platíme celou limitní cenu. Uznáváme nejvýše 1 % zobchodovaného množství z prodejů pod limitem během první minuty s takovou transakcí. Nevyužitý zbytek na konci této minuty rušíme.
- **Následný nákup** reaguje na tutéž událost po uzavření pětiminutového úseku. Po příslušné prodlevě nakupuje po jednu minutu z jednotlivých transakcí iniciovaných kupujícími.
- **Výstup** má stejný plánovaný čas pro oba přístupy, 60 minut od počátečního rozhodnutí o nabídce. První minutová zavírací cena 3 % pod hrubou cenou nákupu vyvolá ochranný prodej. Po prodlevě se postupně prodává proti jednotlivým prodejním transakcím.
- **Náklady a riziko** zahrnují 0,1 % poplatek a 0,05 % rezervu na skluz na každé straně. Při horší likviditě používáme 0,5 % objemu a 0,15 % skluz. Každou minutu sčítáme hodnoty současně otevřených pozic. Při dosažení propadu účtu 2 % nebo zůstatku neprodané měny se další dny zablokují. Ani jedna taková situace nenastala v běžném scénáři.

Při vyhledávání jsme prověřili 1 151 156 možných okamžiků pro nabídku, včetně pozdějších možností po prvním nákupu. Podmínku poklesu splnilo 383 minut ve 122 kombinacích dne a měny. Minimum minuty sloužilo pouze k nalezení příslušných řádků archivu. Pro plnění jsme použili skutečné časové značky, cenu, stranu a objem jednotlivých obchodů. Simulace nezná přesnou pozici ve frontě, pravidla burzy pro minimální množství ani dopad vlastního pokynu na trh.

## Výsledky po nákladech

Všechny částky jsou v USDC. Každé období začíná s vlastním kapitálem. V posledních dvou sloupcích se pro každou variantu samostatně vynechají její tři nejvýnosnější dny.

| Období | Aktivní dny | Čekající | Následný | Čekající bez 3 dní | Následný bez 3 dní |
|---|---:|---:|---:|---:|---:|
| Do 31. 3. 2026 | 26 | +14,43 | +32,77 | −23,60 | −39,95 |
| Od 1. 4. 2026 | 16 | −47,92 | +34,76 | −64,78 | −12,84 |
| Všech 539 dní | 42 | −33,48 | +67,53 | −71,51 | −23,35 |

Z 119 vyplněných čekajících nabídek vydělalo 72. Průměrná výhra 2,07 USDC nevyrovnala průměrnou ztrátu 3,89 USDC. Před náklady byl výsledek +7,10 USDC, poplatky činily 27,05 a skluz 13,53 USDC. Částečně se naplnilo 15 nákupů, 27 skončilo ochranným prodejem. Největší propad hodnoty účtu dosáhl 0,74 %.

Následný nákup měl 67 ziskových obchodů, 16 částečných plnění a 13 ochranných prodejů. Účet za celé období vydělal 0,68 % při maximálním propadu 0,83 %. Přibližný 95% interval čistého výsledku při 5 000 výběrech 28denních bloků je od −96,71 do +231,87 USDC. Největší tři příspěvky pocházely ze 6. února 2026, 22. srpna 2026 a 3. listopadu 2025.

## Citlivost na provedení

| Scénář přes 539 dní | Čekající | Následný |
|---|---:|---:|
| Běžný | −33,48 | +67,53 |
| Prodleva 3 minuty včetně aktivace nabídky | +12,79 | −8,54 |
| Horší likvidita a vyšší skluz | −64,03 | +38,71 |
| Až celý dostupný objem pod limitem při nákupu, bez kontroly ceny před aktivací | −13,71 | +69,24 |

U posledního řádku se větší přípustné plnění vztahuje na čekající nabídku. Následný nákup používá běžnou velikost plnění, reaguje ale na změněnou sadu signálů.

**Dodatečná kontrola prodlevy** ponechala původních 119 signálů a posunula pouze provedení následného nákupu a prodeje o dvě minuty. Vyplnilo se 118 nákupů a výsledek klesl na −17,66 USDC. Rozdíl −85,20 USDC má při párovém výběru celých časových bloků přibližný 95% interval od −167,44 do −18,16 USDC. Změna sady signálů při pozdější aktivaci nabídky přidala zpět 9,12 USDC. Z čísel nelze vyvozovat, že ještě kratší prodleva zajistí zisk.

## Ověření

Pořadí skriptů je `through126.py`, `score126.py`, `audit126.py`. Prošli jsme 896 variant jednotlivých pokusů o obchod. Prodejní plnění a minutové hodnoty jsme ověřili druhým výpočtem z kumulovaných objemů, u nákupů pod limitem také meze dostupného objemu s ohledem na přesnost kotované částky. Kontrola zopakovala součty všech 48 simulací. Použitá historie už sloužila k vývoji dalších strategií. Žádné pravidlo z této studie nebylo nasazeno.

[Události](reports/through126/events.json) · [Výsledky](reports/through126/result.json) · [Jednotlivé varianty](reports/through126/alternatives.csv) · [Kontrola](reports/through126/audit.json)
