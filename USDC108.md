# Jak rychle nakupovat po prudkém propadu

**Zrychlení nákupu z 60 na 15 sekund nepřineslo na historii vyšší celkový zisk.** Obchod zahájený po 15 sekundách dopadl lépe ve 35 z 55 případů. V součtu vydělal o 10,00 USDC méně. Orientační 95% interval rozdílu při převzorkování 28denních bloků sahá od −62,52 do +32,80 USDC. Vzorek nedokáže spolehlivě určit nejlepší čas vstupu. Virtuální účet 105 zachovává původní plán.

## Výsledky simulace

Všech 55 prvních propadů z [pokusu 104](USDC104.md), stejná měna i čas signálu. Od 1. dubna 2024 do 19. prosince 2026 uplynulo 993 obchodních dní včetně dnů bez signálu. Počáteční účet 10 000 USDC. Nákup nejvýše za 125 USDC a 1,25 % hotovosti. Částky uvádějí čistý výsledek za celé období po poplatcích a skluzu.

| Nákup po signálu | Prodleva prodeje | Obchodů | Ochranných prodejů | Celkem v USDC | Bez tří nejlepších dní |
|---|---:|---:|---:|---:|---:|
| 15 až 60 s | 60 s | 55 | 7 | +67,40 | +28,31 |
| 30 až 60 s | 60 s | 54 | 6 | +60,57 | +20,63 |
| 60 až 105 s | 60 s | 54 | 5 | +75,70 | +36,94 |
| 60 až 120 s | 60 s | 54 | 5 | +77,41 | +38,65 |
| 60 až 120 s | 180 s | 54 | 5 | +70,00 | +32,45 |
| 180 až 240 s | 60 s | 54 | 6 | +23,54 | −0,15 |
| 180 až 240 s | 180 s | 54 | 6 | +19,75 | −4,07 |

Pravá hranice intervalu je vyloučena. Po ní se nedoplněná část nákupu ruší. Do plnění započítáváme nejvýše 1 % každé skutečné transakce s aktivním kupujícím. Prodej má obdobný limit na opačné straně. Rozhodnutí o prodeji vzniká při uzavření minuty nejméně 3 % pod vstupní cenou nebo po hodině od původního signálu. U rychlého nákupu může ochrana reagovat už při uzavření první minuty.

Dne 5. srpna 2024 na ETH a 22. srpna 2026 na XRP během první minuty propad pokračoval. Rychlá varianta spustila ochranný prodej a skončila na −7,66 a −6,24 USDC. Při nákupu po minutě byly výsledky +10,42 a +6,59 USDC. Oba dny jsou zahrnuté do všech hlavních výsledků.

V samostatném novějším období od 29. června 2025 vyšlo pro rychlý nákup +19,96 USDC. Bez tří nejsilnějších dnů vyšlo −2,96 USDC. Původní varianta ve stejném období dosáhla +28,93 a po vynechání tří nejsilnějších dnů +3,30 USDC. Tři dny vybíráme pro každý účet zvlášť a znovu přehráváme zbývající obchodování.

## Načasování a likvidita

Prodloužení prodlevy nákupu i prodeje z 60 na 180 sekund snížilo celkový výsledek o 57,66 USDC. Při zprůměrování vlivu každé změny v obou možných pořadích připadá 52,06 USDC na pozdější nákup a 5,60 USDC na pozdější prodej. Jde o rozdíly v těchto simulacích. Součástí dopadu je změna objemu, vstupní ceny i následných ochranných prodejů.

Při zkrácení obou nákupních oken na stejných 45 sekund zůstává dřívější vstup o 8,29 USDC slabší. Při běžném minutovém zpoždění na obou stranách a kombinaci poloviční účasti a vyššího skluzu klesl výsledek na +53,71 USDC. Na omezení objemu připadá pokles 11,89 USDC a na vyšší skluz 11,81 USDC.

## Kniha objednávek a kontrola

Pro 16 z 20 novějších signálů byla v daném okamžiku dostupná ověřená kniha. Medián rozdílu nejlepší nabídky a poptávky byl 0,0648 %. Nejlevnější prodejní úroveň sama nabízela nejméně 125 USDC u 14 signálů, pět úrovní dohromady u všech 16. Na nákupní straně bylo v pěti úrovních vidět alespoň 125 USDC u 15 signálů. Nabídky se do doby provedení mohou změnit.

Chyběly použitelné snímky z 11. a 29. října 2025 a 6. února a 25. června 2026. Všechny signály zůstaly v simulaci. Kniha slouží jen k popisu situace v okamžiku rozhodnutí.

Původní výsledky pro všechna tři nastavení plnění se podařilo přesně zopakovat. Druhý výpočet ověřil 3 363 plnění včetně opakovaných přehrání a jejich minutová ocenění. Test přesně na ochranné hranici odhalil rozdíl v zaokrouhlení ve druhém výpočtu. Po sjednocení výpočtu velikosti pokynu prošlo 69 testů a opakované přehrání potvrdilo výsledky. Historické transakce skutečné provedení nezaručují.

[Plán](plan108.json) · [Výsledky](reports/timing108/result.json) · [Časy transakcí](reports/timing108/clocks.csv) · [Kniha](reports/timing108/depth.csv) · [Denní vývoj](reports/timing108/days.csv)
