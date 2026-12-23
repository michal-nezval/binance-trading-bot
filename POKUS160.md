# Pokus 160 · Rozdíl financování mezi OKX a Krakenem

23. prosince 2026 · plán zapsaný předem v [PLAN160.md](PLAN160.md) · **podmínky nejdřív splnil těsně, po opravě výpočtu neprošel**

> **Oprava téhož dne.** Nezávislý oponent výpočet přepočítal a našel, že je příliš příznivý:
>
> - **Po opravě vychází +5,3 % ročně, plán žádal 6 %.** Výpočet držel pozice každý den přesně na pětině kapitálu, ale doladění nic nestálo.
> - **Chyběla v něm záloha.** Zisk jedné strany leží na jiné burze než ztráta druhé. Bez převodů peněz by strana na Krakenu 20. listopadu přišla o všechno.
> - Můj výpočet na 155 týdnech od roku 2024: týden, kdy jedna strana s dvojnásobnou pákou ztratí přes 40 % kapitálu (skoro celou zálohu), má roční šanci 66 % u krátké a 36 % u dlouhé strany. S poloviční pozicí by byl klid, ale i poloviční výnos.
> - **Rozdíl sazeb slábne:** u vhodných mincí klesl medián z 12,8 % ročně na začátku listopadu na 2,6 % v polovině prosince. Stojí na jediném čísle ve vzorci OKX.
> - Střízlivý odhad je 3 až 6 % ročně. Stablecoin v Auto Earn dává 4,25 až 4,5 % bez práce a bez tohoto rizika.
>
> Virtuální účet 160 byl proto zrušen dřív, než začal.

Stejná mince koupená na Krakenu a prodaná nakrátko na OKX X-Perps. Cena se vyruší, zůstává rozdíl financování.

| 5. října až 22. prosince 2026, 79 dní | Podíl kapitálu |
|---|---:|
| Inkasované financování | +2,89 % |
| Kolísání rozdílu cen mezi burzami | +0,10 % |
| Náklady na vstupy a výstupy | −1,60 % |
| **Čistý výsledek** | **+1,39 %**, v ročním přepočtu **+6,4 %** |
| Největší propad | 0,44 % |
| Kladných celých týdnů | 9 z 11 |

Plán žádal aspoň 6 % ročně, 9 kladných týdnů z 11 a propad do 2 %.

## Co je na tom dobré a co ne

- **Výnos nezávisí na směru trhu.** Denní kolísání účtu bylo 0,1 %, bot 97EU100C kolísá asi pětkrát víc.
- **Polovinu hrubého výnosu snědly náklady.** Pravidlo každý týden přeskupuje pětici mincí, za 12 týdnů udělalo asi 20 výměn. Hrubě šlo o 13 % ročně.
- **U největších mincí rozdíl skoro není:** BTC 1 %, ETH 2,4 %, XRP 3 %, SOL 4,4 % ročně. Vynášejí středně velké mince (AVAX, ENA, TAO, ADA, FET), kde Kraken platí držitelům dlouhých pozic.
- **Je to jen jedenáct týdnů** a pravidlo vzniklo po pohledu na souhrnný rozdíl sazeb za totéž období. Rozdíl může zmizet, jakmile ho začne vybírat víc lidí.
- **Proti bezpracné alternativě je to málo navíc.** Stablecoin v Auto Earn dává 4,25 až 4,5 % ročně. Tady by šlo o 6,4 % při dvojnásobné páce a s hlídáním zálohy na dvou burzách.

Rozdíl cen mezi burzami kolísá denně asi o 58 bodů u jedné mince, v pětici se z velké části vyruší.

## Pokus 162: totéž na jedné burze (spot proti X-Perp na OKX)

**Neprošel.** Plán je v [PLAN162.md](PLAN162.md). BTC, ETH a SOL koupené na spotu OKX a prodané nakrátko jako X-Perp vynesly od 5. října do 22. prosince 2026 čistě 0,79 % kapitálu, v ročním přepočtu 3,6 %. Kladných bylo 8 z 11 týdnů. Plán žádal aspoň 5 % a 9 týdnů.

- Stablecoin v Auto Earn dává bez práce 4,25 až 4,5 %, inkaso u velkých mincí tedy nemá smysl.
- Sazba velkých mincí na OKX není stálá: u BTC se po týdnech pohybovala od −13 do +17 % ročně.
- Rozdíl z pokusu 160 tedy nevzniká na OKX samotné. Vzniká hlavně tím, že Kraken u středně velkých mincí platí držitelům dlouhých pozic.

## Sonda: dá se rozdíl cen mezi burzami vybrat hned?

**Ne.** Šest snímků nabídek 90 společných mincí 23. prosince: kontrakt na OKX je soustavně levnější než na Krakenu, v mediánu o 13 bodů. Je to stálý posun, ne příležitost. Po odečtení rozpětí zbývá nejvýš 21 bodů u jediné mince, čtyři poplatky stojí 20. Krátká strana na OKX dostává financování, proto tam tvůrci trhu nabízejí níž.

## Pokus 165: přeskupení jednou za čtyři týdny

**Nepřineslo zlepšení.** Plán je v [PLAN165.md](PLAN165.md). Náklady klesly z 1,60 na 0,85 % kapitálu, inkasované financování ale taky, z 2,89 na 2,16 %. Čistě vyšlo +6,2 % ročně proti +6,4 % u týdenního pravidla. Rozdíl sazeb u vybraných mincí během pár týdnů slábne, takže čekání stojí skoro stejně jako výměny. Druhý účet nevznikl.

Asi třetinu nákladů v obou výpočtech tvoří jednorázový vstup a výstup. U účtu, který běží dlouho, by čistý výnos vycházel kolem 8 % ročně.

## Pokus 163: inkaso na jedné burze u středně velkých mincí

**Neprošel.** Plán je v [PLAN163.md](PLAN163.md). Pět likvidních mincí koupených na spotu OKX a prodaných nakrátko jako X-Perp vyneslo od 5. října do 22. prosince 2026 čistě 0,74 % kapitálu, v ročním přepočtu 3,4 %. Kladných bylo 8 z 11 týdnů. Plán žádal 6 % a 9 týdnů.

- Sazba likvidních mincí na OKX byla za celé období v mediánu 7,2 % ročně a v prosinci klesala. Jedenáct procent platí hlavně u málo obchodovaných mincí, kde je zase drahý spot.
- Stablecoin v Auto Earn dává bez práce víc.
- **Závěr ze čtyř pokusů (160, 162, 163, 165):** vydělává jen dvojice dvou burz, a to hlavně díky tomu, že Kraken u středně velkých mincí platí držitelům dlouhých pozic. Samotná OKX nestačí.
