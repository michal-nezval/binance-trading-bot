# Plán pokusu 167 · Rozdíl financování mezi více evropskými burzami

Zapsáno 23. prosince 2026 v 17:03 UTC. Data z nových burz se teprve stahují, žádný výnos ani průměrná sazba z nich nejsou známé.

## Myšlenka

[Pokus 160](POKUS160.md) vybírá rozdíl financování mezi OKX a Krakenem a těsně prošel. Kontrakty pro drobné klienty v EU nabízejí i Gemini, Bitstamp a One Trading. Každá burza má jiný vzorec a jiné zákazníky. Víc burz může znamenat větší rozdíly.

## Pravidlo, jediná varianta

Stejné jako v pokusu 160, jen se u každé mince vybírá ze všech burz.

- **Burzy:** Kraken, OKX a ty z trojice Gemini, Bitstamp a One Trading, které mají veřejnou historii sazeb aspoň od 22. září 2026.
- **Použitelná noha:** kontrakt mince na burze s dnešním polovičním rozpětím nejvýš 10 bodů a mediánem denního obratu za 30 dní aspoň 100 tisíc USD.
- **Každé pondělí v 0:00 UTC:** u každé mince se spočítá průměrná denní sazba za 14 dní na každé burze. Dlouhá pozice patří na burzu s nejnižší sazbou, krátká na burzu s nejvyšší. R je jejich rozdíl.
- Drží se nejvýš 5 mincí s nejvyšším R, každá pětinou kapitálu na každé straně. Vstup nad 5 % ročně, setrvání mezi deseti nejlepšími s R nad 2 %. Držená mince své dvě burzy nemění.
- **Náklady:** na každé noze při vstupu i výstupu poplatek burzy za okamžitý pokyn a poloviční rozpětí. Kraken a OKX 5 bodů. U ostatních podle jejich ceníku, a kdyby se nenašel, 10 bodů.
- **Ocenění:** denní závěry kontraktu na každé burze.

## Měření a rozhodnutí

5. října až 22. prosince 2026, jednou. Stejné pravidlo se spočítá dvakrát: jen pro Kraken a OKX, a pro všechny burzy.

**Projde,** když je výsledek se všemi burzami čistě aspoň 6 % ročně, kladných je aspoň 9 z 11 celých týdnů, propad nepřesáhne 2 % **a je aspoň o 2 procentní body ročně lepší** než tentýž výpočet jen s Krakenem a OKX.

Úspěch znamená další virtuální účet. Neúspěch znamená, že další burzy nepomáhají a tento směr končí.

**Co výpočet nevidí:** se třemi a více burzami musí být záloha na každé z nich a přesuny mezi burzami trvají. Jedenáct týdnů je málo.
