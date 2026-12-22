# Dohánění pohybu podobné kryptoměny

**Nákup po prvním náznaku dohánění ztratil 48,18 USDC ve 30 obchodech.** Ve 27 dnech bez pozdějšího plošného výprodeje připadá na tyto nákupy −17,69 USDC. [Podmínky studie](plan155.json) se nesplnily. Průběžné virtuální účty se nemění.

## Jak vzniká návrh

Vždy před začátkem dne jsme pro každou z osmi měn našli druhou měnu s nejvyšší kladnou korelací hodinových výnosů za předchozích 28 celých dní. Požadujeme korelaci alespoň 0,70 a alespoň 300 společných aktivních hodinových změn. Z lineární regrese odhadujeme obvyklý pohyb první měny při růstu druhé.

Každých pět minut od 1.05 do 22.15 UTC posuzujeme hodinu, která skončila před pěti minutami. Druhá měna musela růst a první musela zaostat za odhadovaným pohybem alespoň o dvě směrodatné odchylky chyby a zároveň o čtyřnásobek běžných nákladů na nákup a prodej. Během posledních pěti minut musí zaostávající měna sama růst a snížit rozdíl alespoň o jedny náklady. Zbývající rozdíl musí pokrývat alespoň dvoje náklady. Obě měny musí mít v posledních pěti minutách obrat alespoň 50 000 USDC.

Nakupujeme jen poprvé za den a pouze tehdy, když do času rozhodnutí včetně ještě nenastal [plošný pokles o 2 %](USDC153.md). Při souběhu vítězí největší zbývající rozdíl přepočtený na směrodatnou odchylku. Pokud plošný pokles přišel později, obchod zůstává započtený. Rozdělení podle celého dne uvádíme až dodatečně.

## Historická simulace od 1. 11. 2025 do 19. 12. 2026

Každý účet začíná s 10 000 USDC. Nakupuje maximálně za 500 USDC a 5 % hotovosti. Porovnáváme vždy jeden spotový nákup ve stejný okamžik. Prodej následuje při poklesu o 3 % na minutovém uzavření nebo hodinu po rozhodnutí o nákupu. Počítáme minutovou prodlevu na obou stranách, nejvýše 1 % skutečného objemu ve směru objednávky, poplatek 0,1 % a skluz 0,05 % na každé straně.

| Nakoupená měna | Běžný výsledek | Bez tří nejlepších dní | Při prodlevě 3 minuty | V kombinované zátěži |
|---|---:|---:|---:|---:|
| Zaostávající | −48,18 | −54,25 | −30,55 | −33,84 |
| Rostoucí protějšek | −83,02 | −91,51 | −68,68 | −77,08 |
| BTC | −31,54 | −55,94 | −24,40 | −46,26 |

Částky v USDC zahrnují náklady. Kombinovaná zátěž přidává k tříminutové prodlevě poloviční objem a trojnásobný skluz. Každý účet se po vyřazení svých tří nejsilnějších dní přehrává znovu. V hlavním běhu vydělalo 12 z 30 obchodů, 23 nákupů se vyplnilo částečně. Před náklady činila ztráta 29,15 USDC. Poplatky ji prohloubily o 12,69 a skluz o 6,35 USDC. Největší propad hodnoty účtu dosáhl 0,51 %. Při převzorkování 28denních bloků vyšel 95% interval čistého výsledku proti hotovosti od −90,64 do −12,87 USDC.

## Co znamená zmenšení rozdílu

V následující hodině se rozdíl oproti pohybu protějšku přepočtenému koeficientem regrese zmenšil ve 14 případech. V osmi z nich zaostávající měna zdražila. Ve zbývajících šesti stagnovala nebo zlevnila, přestože druhá měna ztratila relativně více. Jedná se o vývoj zavíracích cen. Skutečné simulované obchody zohledňují prodlevy, průběh prodeje, ochranu i náklady.

Na samostatných účtech vypadal nákup zaostávající měny při stejném limitu o 34,84 USDC lépe než nákup jejího protějšku. Po přepočtení na menší ze skutečně vyplněných částek obou nákupů v každé situaci vychází −38,44 proti −34,52 USDC. Výběr zaostávající měny tak nepřinesl přesvědčivou výhodu.

## Reprodukce

Spustit `peer155.py`, `score155.py` a `audit155.py`. Druhý výpočet ověřil 3 267 denních vztahů, první signály za všech 414 dní a 60 výsledků při stejném limitu proti dříve sestaveným údajům [studie 151](USDC151.md). Stejnou historii jsme již používali při vývoji.

[Dvojice](reports/peer155/peers.csv) · [Signály](reports/peer155/signals.csv) · [Pohyby po nákupu](reports/peer155/moves.csv) · [Účty](reports/peer155/result.json) · [Kontrola](reports/peer155/audit.json)
