# USDC · Kniha při pokynech a výběr vstupů

20. prosince 2026 · Binance Spot · pouze simulace

**Rozhodnutí.** Ponechat dosavadní účty a nákladové předpoklady. V pokusu 31 by přesnější ceny na srovnatelném vzorku ztrátu pouze zmenšily. Novější filtr v pokusu 38 sice v základním scénáři vydělal 36,36 USDC, ale celý výsledek vznikl v roce 2025. Následujících jedenáct měsíců bot neobchodoval.

## Pokusy 36 a 37 · Stejné pokyny za ceny z knihy

Přednostně jsme stáhli všech 185 různých hodin knihy pokrývajících nákupy a prodeje v dostupném období. Poté pokračuje obvyklé stahování USDC po týdnech. Původní virtuální rozpočty a rozhodnutí jsou zachované. Knihu sestavujeme podle času doručení zpráv poskytovateli. Běžná prodleva je 60 sekund od rozhodnutí. Navíc měříme dopad jedné a tří sekund u nákupu i prodeje. Při nákupu se čerpají viditelné prodejní nabídky, při prodeji nákupní. Za každou stranu počítáme poplatek 0,1 %. Rozpětí a hloubku zahrnujeme jednou. Pokyny jsou dělitelné. Model nezná přesnou síťovou prodlevu uživatele ani současné konkurenční pokyny.

| Pokrytí původních 169 pozic | Počet | Výsledek podle původní simulace |
|---|---:|---:|
| Před začátkem archivu 28. června 2025 | 68 | +18,19 USDC |
| V období archivu | 101 | −33,79 USDC |
| Z toho s úplným počátečním snímkem na obou stranách | 4 | +13,29 USDC |
| Z období archivu ocenitelné ve všech třech prodlevách včetně doplňkové metody | 73 | −25,90 USDC |

Poslední řádek zahrnuje i předchozí čtyři obchody. **Striktní pokus 36** na čtyřech obchodech vyšel při minutové prodlevě na +13,71 USDC. Tak malý vzorek nedovoluje hodnotit celou strategii. U starších souborů často chybí počáteční snímek. [Popis poskytovatele CryptoHFTData](https://www.cryptohftdata.com/blog/missing-orderbook-snapshots) vysvětluje, proč starší hodinové soubory obsahují jen změny. [Dokumentace Binance](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly) popisuje absolutní množství na jednotlivých cenách a číslování zpráv.

**Doplňkový pokus 37** používá také soubory bez snímku, pokud od první zaznamenané změny nejsou zjištěny mezery, přeházené či vadné aktualizace. Předpokládáme, že po každé dokončené aktualizaci se kniha nekříží. Například v okamžiku viditelné nákupní nabídky za 100 nemůže zůstat nezměněná prodejní nabídka za 100 nebo méně. Pokud se taková úroveň později objeví, musí ji zachytit změna. Opačná strana funguje obdobně. Používáme jen ceny uvnitř takto vymezeného rozsahu s dostatečným objemem. Přes hranici hodiny se nic nepřenáší. Výsledek se vede odděleně od plných snímků a nemění pravidla pro přijetí dat do hlavního archivu.

Při zkoušce na 1. a 2. listopadu 2026 jsme skryli počáteční snímky a porovnali 82 532 cenových úrovní s referenční knihou. Shodovaly se ceny i množství ve společném rozsahu. U 1 177 měření byla ověřena shoda obou průměrných cen za 125 USDC. U dalších 289 nebyly k dispozici obě použitelné knihy a v 18 případech chyběl dostatečný doložený objem. Kontrola pokrývá dva dny, nezaručuje stejnou kvalitu všech předchozích období.

Ze 101 obchodů v období archivu zůstalo mimo srovnání 28. Ve 13 případech nebylo možné doložit obě strany, v devíti neprošla kontrola dat, jednou nedostačoval objem nákupu a pět dalších šlo ocenit jen při některých prodlevách. U každé zbývající pozice jsme navíc ověřili ceny a objemy sekundových svíček proti minutovým datům Binance. Celá historie průběhu pozice z knihy se nepřehrávala.

| Prodleva celkem | Počet | Hrubě podle středových cen | Vliv poplatků | Rozpětí a hloubka | Čistý výsledek |
|---|---:|---:|---:|---:|---:|
| 60 sekund | 73 | +1,40 | −17,91 | −3,18 | −19,69 |
| 61 sekund | 73 | +0,36 | −17,91 | −2,98 | −20,53 |
| 63 sekund | 73 | −1,47 | −17,91 | −3,03 | −22,41 |

Vše v USDC. Při 60 sekundách byl medián potřebného růstu k pokrytí nákladů 0,220 % a 95. percentil 0,297 %. V roce 2025 vyšlo 40 oceněných pozic na −40,95 USDC, v roce 2026 zbývajících 33 na +21,26 USDC. Proti původnímu výpočtu jde na 73 stejných obchodech o zlepšení o 6,20 USDC. Část rozdílu souvisí i s tím, že první obchod dané minuty mohl proběhnout později než odečet knihy. Přepočet nelze vztáhnout na zbývajících 96 pozic.

[Plán 36](plan36.json) · [Snímky](reports/paired36/summary.csv) · [Plán 37](plan37.json) · [Kontrola](reports/paired37/check.json) · [Jednotlivé pokyny](reports/paired37/orders.csv) · [Dopad prodlevy](reports/paired37/summary.csv)

## Pokus 38 · Předpověď při prodeji

Filtr každý měsíc přepočítá očekávání podle výsledku při prodeji dle pravidel pokusu 31. Využívá předchozích 365 dní původních předpovědí USDT mimo trénovací období a vynechává posledních 14 dní vstupů, aby byl čas pozice uzavřít. Jednotlivé hypotetické obchody při učení se mohou překrývat. Každý vstupní den má stejnou celkovou váhu. Při méně než 30 různých dnech nebo neznámém výsledku filtr nepovolí nové pozice. Oprava může výhled pouze snížit. Ochranný prodej i hodnocení každých 15 minut zůstávají beze změny. Tento pokus se opírá o původní minutové odhady plnění a nepoužívá k učení výsledky pokusů 36 a 37.

| USDC od ledna 2025 do listopadu 2026 | Obchody | Vstupní dny | Čistý výsledek | Nové přehrání bez tří nejlepších vstupních dní |
|---|---:|---:|---:|---:|
| Základ | 74 | 44 | +36,36 | +44,82 |
| Tříminutová prodleva | 78 | 46 | +22,79 | −63,89 |
| Vyšší náklady | 37 | 24 | +6,21 | −63,68 |

Při kapitálu 10 000 USDC je +36,36 USDC výnos +0,364 % za celých 23 měsíců. Maximální propad při čtvrthodinovém ocenění byl 0,454 %. Kontrolní USDT skončilo v základním scénáři na −12,68 USDT. Celkem 34 ze 74 základních obchodů USDC přešlo přes půlnoc UTC. Poslední prodej proběhl 21. listopadu 2025.

**Závislost na několika dnech.** Tři nejlepší vstupní dny přinesly 50,32 USDC. Po jejich prostém odečtení zbývá −13,96 USDC. Při úplném přehrání bez těchto vstupních dnů se uvolnilo místo pro jiné obchody. Pět nových kombinací měny a časů přineslo 54,74 USDC. Výsledný rozdíl zahrnuje i změny ostatních obchodů. Rozdílný závěr při zpoždění nebo dražším plnění ukazuje citlivost strategie.

**Nečinnost v roce 2026.** V lednu, březnu a dubnu nebyl odhadovaný vztah kladný. V únoru dosáhl nejlepší upravený výhled jen 0,131 %, pod požadovanými 0,300 %. Od května do listopadu měla každá měsíční kalibrace jen 9 až 28 vstupních dní. Za rok 2026 nedošlo k žádnému nákupu. Žádný ze šesti scénářů na obou trzích nesplnil podmínky.

[Plán](plan38.json) · [Měsíční důvody](reports/exit38/months.csv) · [Simulace](reports/exit38/simulation.csv) · [Závislost na výjimečných dnech](reports/exit38/concentration.csv)

### Opakování výpočtů z kořene projektu

Příkazy používají uložené místní archivy, modely a výsledky předcházejících pokusů. Nevyžadují účet na burze.

```powershell
python paired36.py
python replay37.py
python exit38.py
python review38.py
python -m unittest test_paired36 test_exit38
```
