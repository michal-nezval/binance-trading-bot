# Rychlejší ochranný prodej

**Při stejném nákupu SOL za 500 USDC by ztráta klesla ze 47,58 na 16,72 USDC. U hlavní strategie rychlejší ochrana snížila celkový zisk z 326,36 na 317,46 USDC.** Za 993 dní změnila jediný z 54 provedených obchodů. [Plán](plan141.json) vyžadoval alespoň deset změn a kontrolu ztrát i výnosů. Běžící simulace se nemění.

## Co jsme počítali

Vstupy a běžné prodeje odpovídají [studii 135](USDC135.md). Po dokončení minutového nákupu sledujeme každý obchod iniciovaný prodávajícím a každé minutové uzavření. První cena na úrovni 97 % průměrné nákupní ceny nebo níž vyvolá ochranný prodej. Při již přijatém rozhodnutí o prodeji další signály ignorujeme. V hlavní variantě využijeme první způsobilé transakce nejdříve pět sekund od tohoto rozhodnutí. Objem zůstává omezený a úplný prodej může trvat déle.

Pět sekund je předpoklad simulace. Rychlost živého připojení ani skutečného plnění jsme neměřili. Metoda nepokrývá propad během neukončeného nákupu, kromě kontroly ceny na konci nákupní minuty. Propad účtu měříme na minutových uzavřeních a při dokončení obchodu.

## Stejná pozice v SOL dne 22. 8. 2026

Původní ztráta ze [studie 140](USDC140.md) vedla přímo k tomuto pokusu. Ve všech případech jsme koupili stejných 5,02218 SOL za 500 USDC včetně nákladů. Časy jsou v UTC. Uvedená prodejní cena je průměr před náklady.

| Kontrola hranice | Prodleva | První plnění | Prodej v USDC | Čistý výsledek | Změna pozice |
|---|---:|---|---:|---:|---:|
| Uzavření minuty | 60 s | 05:11:00,033 | 90,22 | −47,58 | −9,52 % |
| Jednotlivé prodeje i uzavření | 60 s | 05:10:39,224 | 91,89 | −39,19 | −7,84 % |
| Uzavření minuty | 5 s | 05:10:05,042 | 95,57 | −20,74 | −4,15 % |
| Jednotlivé prodeje i uzavření | 5 s | 05:09:44,268 | 96,37 | −16,72 | −3,34 % |

Trh překročil hranici přibližně 20,82 sekundy před minutovým uzavřením. Většinu rozdílu přineslo samotné zkrácení prodlevy. Ztráta i v rychlé variantě přesáhla 3 % pozice.

## Změna na všech nákupech

Každý účet začínal s 10 000 USDC. Rozpočet byl 500 USDC nebo 5 % hotovosti, podle toho, co bylo nižší. Obvyklý poplatek 0,1 % a skluz 0,05 % na každé straně. Využití nejvýše 1 % skutečného objemu ve směru objednávky. Částky v tabulce uvádějí čistý výsledek v USDC. Počty lepších a horších plnění srovnávají pokaždé tentýž nákup. Celkové výsledky zohledňují i dopad na hotovost pro příští den.

| Nákup a pravidelný prodej | Nákupy | Původní | Rychlejší ochrana | Lepší / horší | Nejhorší den před a po |
|---|---:|---:|---:|---:|---:|
| Plošný pokles 3 %, model | 54 | +326,36 | +317,46 | 0 / 1 | −6,61 → −12,31 |
| Plošný pokles 3 %, hodina | 54 | +242,93 | +252,16 | 5 / 1 | −36,52 → −21,97 |
| Plošný pokles 2 %, model | 142 | −29,62 | −16,44 | 3 / 4 | −29,12 → −18,88 |
| Plošný pokles 2 %, hodina | 142 | +127,04 | +80,40 | 13 / 16 | −29,12 → −18,88 |
| Samostatný pokles, hodina | 17 | −79,38 | −41,57 | 4 / 1 | −47,52 → −16,70 |

Plošné poklesy pokrývají 1. 4. 2024 až 19. 12. 2026. Samostatné poklesy mají 539 dní od 29. 6. 2025 a po předchozích ztrátách nakupují za mírně odlišné částky oproti příkladu s přesnými 500 USDC. Období a obchody se překrývají. Výsledky nelze sčítat.

U hlavní varianty se změnil prodej XRP dne 7. 6. 2024. Při nákupu za 304,73 USDC rychlý prodej ztratil 12,31 USDC. Původní prodej po částečném zotavení ztratil 3,42 USDC. Součet pěti nejhorších dní celého účtu klesl z −20,60 na −29,49 USDC a největší propad stoupl z 0,160 na 0,169 %. Za posledních 539 dní se při běžných nákladech nezměnil žádný prodej. V kombinované zátěži vyšla změna za 993 dní +0,94 USDC. Případů je málo pro spolehlivý závěr.

## Ověření

V projektovém prostředí spustit `score141.py` a `audit141.py`. Prošlo 312 simulací účtů a kontrola 19 255 obchodů včetně opakování. Kontrolní účty souhlasí s odpovídajícími výsledky studií 135 a 140. Druhý výpočet plnění v `fills141.py` sčítá celé jednotky po 0,00000001 před převodem na zobchodovanou část. Tím opravuje případ LINK z 15. 4. 2024, kdy pomocná kontrola kvůli zaokrouhlení požadovala ještě druhou transakci na prodej 0,0038 LINK. Oprava platí pro tento pokus. Dříve zafixované soubory zůstaly beze změny.

[Účty a intervaly](reports/protect141/result.json) · [Jednotlivé prodeje](reports/protect141/trades.csv) · [Kontrola a stejný nákup SOL](reports/protect141/audit.json)
