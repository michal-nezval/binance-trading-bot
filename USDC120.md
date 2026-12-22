# Co přidalo 453 dní starších dat?

**Delší trénink zlepšil předpověď růstu ceny ve starším společném období. Přínos pro čistý zisk se nepotvrdil.** Podrobnější model vydělal v novější části nejvíc, ale jeho výsledek závisel na několika dnech.

## Jak jsme oddělili historii od počtu vstupů

Dva modely dostaly stejných 32 ukazatelů z minutových svíček. Trénink delší verze začíná 2. dubna 2024, kratší 29. června 2025. Rozdíl činí 453 dní a 851 640 příkladů. Třetí varianta je původní model se 107 vstupy ze [studie 116](USDC116.md), včetně podrobného toku obchodů a dostupných informací z knihy objednávek. Má stejnou historii jako kratší verze.

V pěti společných etapách jsme zachovali stejné testovací dny, nastavení LightGBM, 60 kalibračních dní i celodenní mezery. Pro delší verzi jsme navíc vyhodnotili 125 dní před začátkem společného testu. Celkem jsme natrénovali 11 nových klasifikátorů. Zpětný výpočet z uložených modelů ověřil všech 1 013 320 předpovědí delší a 778 320 předpovědí kratší verze včetně jejich kalibrací. U původního modelu souhlasily simulace se studií 119.

Hlavní pravidlo vyžaduje, aby u alespoň čtyř z osmi měn dosáhl odhad pravděpodobnosti růstu ceny přes hranici nákladů nejméně 60 % při všech sedmi přepočtech ze [studie 119](USDC119.md). Tyto přepočty využívají stejný model a překrývající se data. Nejvýše hodnocená měna se nakupuje jen při volném účtu. Simulace drží jednu pozici nejvýše do plánovaného výstupu za čtyři hodiny, při poklesu o 3 % se spustí ochranný prodej. Naplnění pokynů může trvat déle.

## Přesnost

Nižší Brierova chyba znamená přesnější pravděpodobnosti. Hodnocení zahrnuje všechny možnosti včetně časů, kdy by se nákup nevyplnil. Vstupy nejsou předem filtrovány podle budoucí dostupnosti obchodů.

| Historie a vstupy | Listopad 2025 až březen 2026 | Duben až 19. prosinec 2026 |
|---|---:|---:|
| Delší, 32 | 0,22384 | 0,22296 |
| Kratší, 32 | 0,22579 | 0,22303 |
| Kratší, 107 | 0,22571 | 0,22291 |

Rozdíl mezi oběma verzemi s 32 ukazateli byl ve starší části +0,00196 ve prospěch delší historie. Při výběru 28denních bloků vyšel 95% interval +0,00093 až +0,00300. V novější části byl rozdíl +0,00007 s intervalem −0,00063 až +0,00063. Při hodnocení pouze minut se skutečnými obchody na obou koncích zůstalo pořadí stejné.

## Virtuální účty

Od listopadu do března hlavní pravidlo nepovolilo u žádné varianty nákup. Při běžné kalibraci bez kontroly shody by delší varianta vydělala 10,47 USDC jediným obchodem 6. února. Za dodatečných 125 dní od 29. června do 31. října 2025 provedla delší verze se shodou šest obchodů ve dvou dnech s výsledkem +1,71 USDC. Kratší varianty pro toto období neměly dost historie.

Čisté výsledky od 1. dubna do 19. prosince 2026 na samostatných virtuálních účtech s počáteční hodnotou 10 000 USDC. Limit nákupu je 125 USDC. Všechny výsledky zahrnují poplatky a skluz.

| Historie a vstupy | Aktivní dny | Obchody | Běžně | Po 3 minutách | Slabší likvidita | Běžně bez 3 nejlepších dní |
|---|---:|---:|---:|---:|---:|---:|
| Delší, 32 | 6 | 18 | +2,01 | +6,52 | −2,61 | −11,78 |
| Kratší, 32 | 4 | 10 | +3,91 | +3,41 | −1,99 | −8,80 |
| Kratší, 107 | 6 | 14 | +20,53 | +14,87 | +15,95 | +2,33 |

Při běžné kalibraci bez kontroly shody vyšly výsledky ve stejném pořadí modelů −3,00, +8,25 a +17,67 USDC. Při přísnějším pravidle se žádná varianta nepřiblížila minimu 30 aktivních dní.

## Čas nákupu a měna

Pět aktivních dní bylo společných delšímu modelu s 32 vstupy a kratšímu se 107 vstupy. Podrobnější model vydělal 15,49 USDC proti 4,28 USDC. Po vynechání 3. prosince, dne s největším rozdílem mezi nimi, vyšel podrobnější model o 0,68 USDC hůře.

Na stejných 14 pokynech podrobnějšího modelu jsme při pevném limitu 125 USDC zaměnili pouze výběr měny. Zůstalo +10,46 USDC s výběrem delšího modelu a +15,88 USDC s výběrem kratšího modelu s 32 vstupy. Opačná záměna na 18 pokynech delšího modelu skončila s výběrem podrobnějšího modelu na −4,96 USDC. Jde o zpětné srovnání jednotlivých pokynů. Po změně měny se mohl změnit i okamžik prodeje, takže součty nejsou výnosy nových účtů.

Dostupná data zatím nepodporují nahrazení běžících strategií. Další ověření by mělo rozlišit přínos objemu a toku obchodů od přínosu samotné knihy objednávek. Výsledky na stejných dnech jsou vývojové a nezajišťují zisk na dalších datech.

## Reprodukce

Na místních datech po studii 119 postupně spustit ve virtuálním prostředí `length120.py`, `score120.py` a `audit120.py`. Plán je v `plan120.json`. Modely, předpovědi, výsledky, audit a denní i obchodní záznamy jsou v `reports/length120`. Testy spustí `python -m unittest test_length120`.
