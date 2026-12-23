# Plán pokusu 166 · Pokyny čekající hluboko pod cenou a nad ní

Zapsáno 23. prosince 2026 v 16:17 UTC, před jakýmkoli výpočtem na druhé polovině dat.

## Odkud nápad je

[Pokus 150](POKUS150.md) měřil, kdo na Krakenu vydělává čekáním v knize. Pokyny těsně u ceny po poplatku prodělávají. Vedlejší měření ale ukázalo, že protistrana nucených likvidací měla po 15 minutách v průměru +82 bodů. Likvidace a velké tržní pokyny občas knihu „propíchnou“ daleko od ceny a cena se pak zčásti vrátí. Kdo tam čekal, koupil levně.

## Co ukázala první polovina dat (20. října až 20. listopadu 2026)

Zkoušel jsem pokyn 30 až 180 bodů od referenční ceny burzy, zpoždění 0,5 až 5 vteřin a pojistku. **Bylo to hledání, ne důkaz.**

| Vzdálenost od ceny | Vyplnění denně | Čistě na obchod | Účet za 32 dní |
|---|---:|---:|---:|
| 80 bodů | 28 | −16,5 bodu | −13,8 % |
| 120 bodů | 8,9 | −2,3 bodu | −0,7 % |
| 180 bodů | 3,0 | +60,7 bodu | +5,9 %, propad 1,1 % |

## Pravidlo, jediná varianta

- 40 kontraktů z pokusu 150. U každého čeká nákupní pokyn 180 bodů pod referenční cenou a prodejní 180 bodů nad ní.
- Referenční cenu bot zná se zpožděním 2 vteřiny. Když se v minci minutu neobchodovalo, bere se dnešní.
- Pokyn se vyplní za svou cenu, jen když nějaký obchod proběhne za cenu ještě horší. Tím odpadá odhad pořadí ve frontě.
- Pozice je desetina účtu, drží se 15 minut a zavře se za referenční cenu. Na minci jedna pozice, **celkem nejvýš 5 najednou**. To je pojistka pro pád celého trhu.
- Náklady: 2 body čekající pokyn, 5 bodů výstup a dvojnásobek polovičního rozpětí mince. Když při výstupu chybí cena, počítá se ztráta 2 %.

## Potvrzení

21. listopadu až 21. prosince 2026, jednou.

**Projde,** když je čistý zisk aspoň +20 bodů na obchod s t aspoň 2 (shluky po minci a dni), aspoň 1,5 vyplnění denně, zisk kladný i bez tří nejlepších mincí, účet v plusu s propadem do 3 % a nejvýš jeden ztrátový týden ze čtyř.

Úspěch znamená virtuální účet, který se bude každý den dopočítávat z veřejných obchodů Krakenu. **Neznamená** hotového bota: skutečné pokyny by musel řídit program připojený k burze trvale a jeho rychlost rozhoduje.

**Riziko, které výpočet nevidí:** při prudkém pádu se vyplní nákupy v pěti mincích naráz a trh může padat dál. Pojistka ztrátu omezuje asi na polovinu účtu krát velikost pádu.
