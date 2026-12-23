# Pokus 167 · Rozdíl financování mezi více evropskými burzami

23. prosince 2026 · plán zapsaný předem v [PLAN167.md](PLAN167.md) · **podmínky splnil, ale jen díky jediné pozici**

Stejné pravidlo jako v [pokusu 160](POKUS160.md), jen si každá mince vybírá ze všech burz: dlouhá pozice tam, kde je sazba nejnižší, krátká tam, kde je nejvyšší.

| 5. října až 22. prosince 2026 | Jen Kraken a OKX | Všech pět burz |
|---|---:|---:|
| Inkasované financování | +2,58 % | +3,97 % |
| Kolísání rozdílu cen | +0,07 % | +0,29 % |
| Náklady | −1,78 % | −1,79 % |
| **Čistě v ročním přepočtu** | **+4,0 %** | **+11,5 %** |
| Kladných celých týdnů | 8 z 11 | 9 z 11 |
| Největší propad | 0,81 % | 0,68 % |

## Proč tomu nevěřit

- **Polovinu zisku udělala jedna pozice:** BTC koupené na OKX a prodané nakrátko na Gemini. Kontrakt na Gemini v říjnu a začátkem listopadu platil 50 až 90 % ročně, od konce listopadu má sazbu zápornou.
- **Bez BTC vychází +4,2 % ročně,** tedy stejně jako bez nových burz.
- **Bez Gemini vychází +6,0 % ročně a 7 kladných týdnů z 11,** podmínky by nesplnil.
- Na Gemini se s BTC obchoduje jen za 100 až 400 tisíc USD denně. Pro sto dolarů to stačí, víc by cenu posunulo.
- Samotné přidání Bitstampu dalo +8,7 % a 8 týdnů, samotné přidání One Trading +2,0 % (jeho základní poplatek 0,20 % výhodu sní).
- **Chyba v plánu:** napsal jsem, že z Gemini neprojde žádná mince. Díval jsem se na dnešní obrat, pravidlo ale počítá s mediánem za 30 dní a BTC prošlo. Pravidlo jsem neměnil.
- Jestli Bitstamp, Gemini a One Trading přijímají drobné klienty z Česka, se nepodařilo ověřit. Poplatky Bitstampu jsou z druhé ruky.

## Virtuální účet

Od 24. prosince 2026 běží v cloudu účet 167 se 100 virtuálními dolary (`rozdil167.py`), výsledek bude ve větvi `ucet94` v souboru `167/stav.md`. Běží vedle účtu 160, takže je vidět, jestli další burzy opravdu pomáhají. Nezávislý přepočet tímto programem od 5. října dal +2,57 %, výzkumný výpočet +2,48 % včetně závěrečného výstupu.

Co z toho plyne: občas některá malá burza platí mimořádně vysokou sazbu a pravidlo ji samo najde. Jak často, z jedenácti týdnů nevyčtu. Ukáže to jen virtuální účet běžící naživo.
