# Další nákup po uzavření pozice

**Po zrušení omezení na jeden obchod denně přibylo u rychlé strategie devět nákupů na začátku nové vlny. Dohromady ztratily 16,05 USDC.** Nákupy během stejné vlny přinesly v běžném scénáři oproti původnímu účtu 8,63 USDC navíc. Při tříminutové prodlevě však tento způsob opakování skončil ztrátou 180,60 USDC a zastavením účtu. [Podmínky studie](plan144.json) splněny nebyly. Pravidla virtuálních účtů zůstávají stejná.

## Kdy mohl účet znovu nakoupit

Test pokrývá stejné období od 1. 4. 2024 do 19. 12. 2026 a shodné prodejní modely jako [studie 143](USDC143.md). Rychlý signál vzniká při poklesu nejméně čtyř z osmi měn o 3 % za 15 minut, pomalý při stejném poklesu za 60 minut. Vždy vybereme nejvíce zasaženou způsobilou měnu. Při souběhu má rychlý signál přednost. Další nákup může přijít na první pětiminutové kontrole po skutečném dokončení prodeje nebo po skončení neúspěšného pokusu o nákup. Signály z doby držení se neukládají na později.

- **Nová vlna** znamená, že na předchozí pětiminutové kontrole nebyla daná podmínka splněna. Počítá se i první výskyt v rámci dne UTC.
- **Průběžné nákupy** připouštějí opětovný vstup, i pokud trh splňuje stejnou podmínku nepřetržitě.
- **První od každého typu** využije nanejvýš první rychlý a první pomalý signál za den. Pokud druhý přijde před dokončením prodeje, účet ho přeskočí.

Jedna pozice současně, kapitál 10 000 USDC, každý nákup nejvýše za 500 USDC a 5 % aktuální hotovosti. Zachováváme předchozí modely bez dalšího trénování. Ochrana při poklesu pozice o 3 %, zastavení dalších vstupů po uzavření při alespoň 2% propadu účtu nebo neprodaném zůstatku. Náklady a plnění podle [studie 135](USDC135.md). Běžná prodleva na obou stranách je jedna minuta. Zátěž spojuje tříminutovou prodlevu s polovičním podílem na skutečném objemu a trojnásobným skluzem.

## Výsledky s naučeným prodejem za 993 dní

Čisté částky v USDC. Počty nákupů, počty dní s obchodem a maximální propad platí pro běžné provedení. Ve scénářích se zastavením ponecháváme účet beze změny do konce období.

| Návrhy na nákup | Nákupy | Obchodní dny | Čistý výsledek | Max. propad | Prodleva 3 min | Kombinovaná zátěž |
|---|---:|---:|---:|---:|---:|---:|
| Rychlý, první denně | 54 | 54 | +326,36 | 0,160 % | +150,51 | +109,18 |
| Rychlý, nová vlna | 63 | 54 | +310,31 | 0,536 % | +143,58 | +93,85 |
| Rychlý, průběžně | 75 | 54 | +334,98 | 1,699 % | −180,60 | −201,54 |
| Oba, první denně | 161 | 161 | −46,27 | 1,075 % | −85,90 | −150,49 |
| Oba, první od každého typu | 183 | 163 | +161,08 | 0,539 % | −10,87 | −97,33 |
| Oba, nová vlna | 317 | 163 | +87,24 | 0,951 % | −95,86 | −189,70 |
| Oba, průběžně | 273 | 70 | −125,77 | 2,023 % | −184,24 | −169,56 |

Samotný rychlý pokles nastal na 106 pětiminutových kontrolách, z toho 64 bylo začátkem vlny v rámci dne. Počet dní s alespoň jedním nákupem se zrušením limitu nezměnil. U nové vlny jsme požadovali nejméně 20 dní s dalšími nákupy a získali jen devět. Orientační 95% interval rozdílu proti původnímu pravidlu při párovém převzorkování 28denních bloků vyšel od −126,93 do +52,93 USDC.

Povolení prvního nákupu od každého typu zlepšilo společný účet o 207,35 USDC. Samotné druhé obchody přinesly 204,95 USDC. Zbývající rozdíl zahrnuje nákupy po neprovedeném pokusu a změny rozpočtu. Ve srovnání se samotným rychlým pravidlem zůstal společný účet o 165,28 USDC pozadu.

## Proč je průběžný nákup rizikový

Dne 10. října 2025 rychlá průběžná varianta při běžné prodlevě uskutečnila pět nákupů. Po prvním obchodu vydělala 12,72 USDC. Následovaly čtyři obchody ADA s výsledky −31,68, −77,11, +214,35 a −9,45 USDC. Při tříminutové prodlevě vyšly jen dva nákupy, první se ztrátou 14,52 a druhý se ztrátou 216,35 USDC. Účet se poté zastavil. Dvouprocentní hranice zastavuje další nákupy po uzavření pozice, takže skutečný propad v průběhu obchodu ji může překročit.

V běžném scénáři přispěl tento den k rozdílu proti jedinému nákupu částkou +96,11 USDC. Po odečtení rozdílu za tento den od celkového přínosu zbývá −87,49 USDC. Jde o rozklad vykázaných výsledků. Samostatné přehrání po vynechání tří nejlepších dní každé varianty přineslo +126,20 USDC při průběžných nákupech a +191,12 USDC při jediném pokusu.

Také u kontrolního prodeje po deseti minutách pochází celý přínos průběžného nákupu z jediného dne. Při běžném plnění vydělala tato varianta +464,52 proti +298,74 USDC. Při tříminutové prodlevě ztratila 156,23 USDC.

## Kontrola

Doplněno 17 veřejných denních souborů z Binance. Zpracováno 91 880 412 historických transakcí. Druhý výpočet sestavil nákupní pravidla přímo z časů splnění podmínek, ověřil pořadí pozic, zůstatek, propad, limity a počet opakování. Ověřeno 336 účtů, 33 435 realizovaných virtuálních obchodů včetně opakování a 96 shod s výsledky studie 143. Pro reprodukci spustit postupně `stream144.py`, `archives144.py`, `score144.py` a `audit144.py`.

[Výsledky](reports/repeat144/result.json) · [Pořadí obchodů](reports/repeat144/sequence.csv) · [Kontrola](reports/repeat144/audit.json)
