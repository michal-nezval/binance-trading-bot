# Plán pokusu 104 · Tvorba trhu na Krakenu

Zapsáno 22. prosince 2026 před jakýmkoli výpočtem zisku. Zadání: verze použitelná pro skutečné peníze v EU, propad do 20 %.

## Myšlenka

Menší mince mají na perpetualech Krakenu široké rozpětí a málo obchodů. Jejich férovou cenu známe ze spotu Binance po vteřinách. Bot nabízí nákup kousek pod ní a prodej kousek nad ní, vždy limitním pokynem s poplatkem 0,02 %. Vydělává na tom, kdo potřebuje obchodovat hned. Riziko je, že ho protistrany vyplní hlavně tehdy, když se cena hýbe proti němu.

## Data

- Všechny veřejné obchody Krakenu na milisekundu (`api/history/v2/market/.../executions`): cena, množství, směr toho, kdo přijal.
- Vteřinové svíčky spotu Binance z archivu, kontrola SHA-256 nebo MD5.
- Mince: kryptoměnové perpetualy z oficiálního seznamu Krakenu pro EHP, které mají spotový pár USDT na Binance.

## Pravidla simulace

- Férová cena v čase t: vteřinová cena Binance stará aspoň zpoždění L, krát medián poměru cen obchodů Krakenu a Binance za poslední dvě hodiny.
- Nabídka = férová cena × (1 − s), poptávka po prodeji = × (1 + s). Pokyn 200 USD na každé straně. Zásoba jedné mince nejvýše 400 USD, potom se nabízí jen strana, která ji zmenšuje. Všech zásob dohromady nejvýše 10 000 USD.
- **Vyplnění jen přísně:** cizí tržní prodej musí proběhnout za cenu horší než naše nabídka (pro nákup obráceně). Stejná cena nestačí, protože nevíme, kdo byl ve frontě dřív. Vyplní se nejvýše množství toho obchodu.
- Zpoždění L = 2 vteřiny, zkouška stálosti 5 vteřin.
- Zásoba starší 4 hodin se uzavře tržním pokynem za férovou cenu zhoršenou o 15 bazických bodů a poplatek 0,05 %.
- Poplatek 0,02 % za limitní pokyny. Financování se započte skutečnou sazbou.

## Výběr a zkouška

- **Vývoj:** 12 náhodných dní z ledna až září 2026 (semínko 104). Vybere se jediná hodnota s z 5, 10, 20 a 40 bazických bodů, stejná pro všechny mince, podle čistého zisku.
- **Zkouška:** 12 náhodných dní z října až 21. prosince 2026 se spočítá jednou.

## Kdy myšlenka postoupí do virtuálního provozu

Ve zkoušce platí všechno: čistý zisk po poplatcích je kladný při L = 2 i 5 vteřin, kladných je aspoň 8 z 12 dní, žádná mince nepřinese víc než čtvrtinu zisku, a přepočteno na rok je zisk aspoň 10 % z účtu 10 000 USD.

## Co simulace nezachytí

Ostatní tvůrci trhu na naše pokyny zareagují. Skutečné vyplnění může být horší i lepší. Provoz vyžaduje trvale běžící počítač s rychlým spojením. Kladný výsledek proto opravňuje jen k virtuálnímu provozu na živé knize, ne ke skutečným penězům.
