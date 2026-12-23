# Plán pokusu 129 · Trpělivý tržní pokyn

Zapsáno 23. prosince 2026 v 0:27 UTC před výpočtem.

## Proč

Pokus 111 ukázal, že nabídky na Krakenu občas na chvíli zaostanou za Binance. Samostatný obchod na tom prodělá, protože platí náklady dvakrát. Bot ale každý den obchodovat musí. Když si počká na chvíli, kdy je krakenská nabídka výhodnější než obvykle, úspora je celá jeho. Na rozdíl od limitního pokynu (pokus 113) nečeká ve frontě a nevyplní se jen tehdy, když jde cena proti němu.

## Pravidlo

1. Férová cena = střed ceny na spotu Binance × medián poměru středů Kraken / Binance za posledních 10 minut.
2. Obvyklá výhodnost = medián (krakenská nabídka proti férové ceně) za posledních 10 minut, zvlášť pro nákup a prodej.
3. Od začátku se každé 3 vteřiny kontroluje: je teď krakenská nabídka aspoň o **5 bazických bodů** výhodnější než obvykle? Pokud ano, obchod se provede za nabídku, která platí v prvním snímku aspoň 2 vteřiny potom.
4. Co se neprovede do 60 minut, provede se tržně.

Srovnání: tržní pokyn hned na začátku. Úspora se měří v bazických bodech proti středu v okamžiku začátku, poplatek je v obou případech stejný. Přehled bez výběru: práh 3 a 10 bodů, čekání 15 a 180 minut.

## Data a podmínky

Dnešní noční nahrávání Krakenu a Binance, všechny mince z výběru účtu 97EU, začátek každých 15 minut, nákup i prodej. Vývoj do 3:00 UTC, potvrzení 3:00 až 7:00 UTC jednou. Mince, u kterých je krok ceny na Binance větší než 10 bazických bodů, se nezapočítají.

Postoupí při průměrné úspoře aspoň 1,5 bodu, kladné u nákupů i prodejů zvlášť a aspoň ve dvou třetinách začátků. Jedna noc je málo, další krok by proto byl jen souběžné měření v živém botovi.
