# Pomůže prvních deset sekund obchodů po propadu?

**Model s údaji o nákupním a prodejním tlaku nedokázal zlepšit načasování.** U všech 20 prudkých propadů zvolil nákup po 15 sekundách. Při běžném plnění vydělal 19,96 USDC oproti 28,93 USDC při čekání na celou minutu. Výsledek bez tří nejlepších dní byl −2,96 USDC. Účty 86 a 105 zůstávají beze změny.

## Srovnání po nákladech

Simulace Binance USDC od 29. 6. 2025 do 19. 12. 2026. Každý účet začínal s 10 000 USDC. Na jeden návrh připadalo nejvýše 125 USDC a 1,25 % hotovosti. Částky jsou v USDC za všech 539 kalendářních dní. Dvě skupiny událostí se časově překrývají, výsledky nelze sčítat.

| První společný pokles dne | Signály | Pevně 60 s | Pevně 15 s | Model ze svíček | Model se směrem obchodů |
|---|---:|---:|---:|---:|---:|
| Alespoň 3 % | 20 | +28,93 | +19,96 | +19,96 | +19,96 |
| Alespoň 1 % | 275 | −77,10 | −92,18 | −83,84 | −84,50 |

U prudkých poklesů dopadl rychlejší nákup lépe ve 13 z 20 případů. Čistý výsledek po všech obchodech byl přesto o 8,98 USDC horší. Orientační 95% interval rozdílu při převzorkování 28denních bloků vyšel −38,05 až +9,42 USDC. Počet 20 dní s obchodem je pod předem stanoveným minimem 30.

U mírnějšího poklesu změnilo přidání informací z transakcí rozhodnutí ve 40 případech z 275. Model zvolil rychlý nákup 144krát, z toho v 80 případech tento vstup dopadl lépe při jednotném rozpočtu. Celý účet se proti modelu ze svíček zhoršil o 0,66 USDC. Interval rozdílu vyšel −4,54 až +3,32 USDC.

## Co dostal model k dispozici

Na 284 dřívějších dnech ze [studie 107](USDC107.md) se model učil odhadnout rozdíl čistého výsledku při nákupu po 15 a po 60 sekundách. Zahrnuli jsme i neúplné a neprovedené nákupy. Kladný odhad rozdílu znamenal dřívější vstup. Samostatně jsme měřili odhad pravděpodobnosti, že rychlejší varianta dopadne lépe. Čas prodeje, poplatky, ochrana a účast na objemu vycházely ze [studie 108](USDC108.md).

Kontrolní model vycházel ze šesti ukazatelů z uzavřených svíček. Druhý porovnával také obrat, cenu a převahu aktivních kupujících či prodávajících během posledních 30 sekund před signálem a v následujících dvou pětisekundových úsecích. Transakce přesně v desáté sekundě už do vstupů nepatřila. Pokud po signálu nebyly k dispozici žádné obchody, druhý model čekal na celou minutu. Historické časy nezaručují, že by doručení dat i výpočet v reálném čase stihly stejnou lhůtu.

Dodatečná kontrola ukázala, že u pěti z dvaceti prudkých poklesů byla vybraná měna ve větším propadu než v kterémkoli tréninkovém příkladu. U dvanácti byl propad tak výrazný, že jeho vstupní hodnota po standardizaci dosáhla hranice tří směrodatných odchylek a dál se nerozlišovala. Přenos modelu z mírnějších poklesů se v tomto testu neosvědčil. Samotné výsledky neurčují příčinu.

Při nižší likviditě skončila varianta s tokem obchodů na prudkých poklesech na +14,56 USDC oproti +22,16 USDC při pevném čekání. Při zátěži s prodlevou 30 sekund pro rychlou a 180 sekund pro pomalou variantu, obě s prodlevou prodeje 180 sekund, vyšly výsledky +11,95 a +0,62 USDC. Ani jedna zátěžová verze naučené strategie neudržela zisk bez tří nejlepších dní.

## Kontrola výpočtu

Test na širším vzorku odhalil přetečení 32bitového času při výpočtu hranic okna v 00.35 UTC. V původních 55 případech ze studie 108 tento čas chyběl. Po opravě na 64 bitů se všechny výsledky studie 108 zopakovaly. U jednoho případu na SOL se při nezávislé kontrole posledního plnění objevil rozdíl 161 mikrosekund. Oprava výpočtu vyčerpaného zbytku v kontrolním programu zachovala tréninkovou tabulku i předpovědi bitově shodné podle SHA-256. Opakovaná kontrola ověřila 10 479 simulovaných plnění napříč převážně opakovanými variantami stejných událostí.

[Plán](plan109.json) · [Předpovědi](reports/flow109/rechecked/predictions.csv) · [Porovnání časů](reports/flow109/rechecked/outcomes.csv) · [Výsledky](reports/flow109/rechecked/result.json) · [Obchody](reports/flow109/rechecked/trades.csv)
