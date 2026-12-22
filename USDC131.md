# Lze odhadnout, jakou část propadu měna získá zpět?

**Samotná hloubka propadu dopadla lépe než model s dalšími 11 ukazateli.** V obou případech má velký vliv jediný den. Podmínky [plánu 131](plan131.json) neprošly. Účty 86 a 105 zůstávají beze změny.

## Postup

Od 1. 4. 2024 do 27. 6. 2025 jsme každých pět minut od 0.20 do 22.15 UTC vybírali nejvíce zasaženou měnu, když alespoň čtyři z osmi párů USDC klesly za 15 minut nejméně o 0,5 %. Každá započítaná měna musela mít kladný obrat v obou krajních pětiminutových úsecích. Z 8 189 příležitostí ve 430 dnech se 593 nákupů neprovedlo. Učení využilo zbývajících 7 596 příkladů. Část příkladů se časově překrývá. Trénink použil minutový odhad cen vážených objemem a objem obchodů v příslušném směru podle studie 103.

Cílem regrese byl hrubý výnos dělený velikostí předchozího poklesu. Každý tréninkový den měl před zohledněním objemu stejnou váhu. Model přikládal větší váhu více naplněným nákupům. Rozsah poklesu jsme při výpočtu odhadovaného výnosu neomezovali. Vstupy modelu zachycují průběh poklesu, vzdálenost od minima, vývoj trhu a BTC, převahu kupujících a změnu obratu. Jednoduchá varianta se naučila konstantní poměr 13,93 %. Při běžných nákladech tak k nákupu potřebuje pokles vybrané měny větší než přibližně 2,16 %.

Oba účty nakupují při kladném odhadu čistého výnosu. Pravděpodobnost zisku po uskutečnění nákupu odhaduje zvlášť logistická regrese. V tréninku se každý den s nákupem počítá stejně. Výsledky nebyly použity k ladění parametrů.

## Test od 29. 6. 2025 do 19. 12. 2026

Po vynechání jednoho dne jsme pravidla zmrazili a použili hranici 1 % pro nejméně čtyři měny. Ve 275 z 539 dní vzniklo 1 153 příležitostí. Pro srovnání uvádíme i pravidlo prvního společného 3% poklesu ze [studie 104](USDC104.md). Historii jsme už využili v jiných experimentech.

Každý virtuální účet začal s 10 000 USDC. Jediná pozice do 125 USDC a 1,25 % hotovosti, prodej hodinu od signálu nebo při ochranném poklesu o 3 %. Každý nákup i prodej v testu používá jednotlivé transakce. Běžně počítáme s jednominutovou prodlevou, účastí do 1 % příslušného objemu, poplatkem 0,1 % a skluzem 0,05 % na každé straně. Při pozdějším provedení činí prodleva tři minuty. Při nižší likviditě činí účast 0,5 % a skluz 0,15 %.

| Pravidlo | Obchody / aktivní dny | Běžně | Bez tří nejlepších dní | Prodleva 3 min | Nižší likvidita |
|---|---:|---:|---:|---:|---:|
| Model s 11 ukazateli | 222 / 142 | +82,73 | −34,52 | +37,54 | +50,27 |
| Samotná hloubka | 147 / 103 | +101,01 | −13,46 | +57,89 | +73,87 |
| Každý dostupný vstup | 555 / 275 | −19,03 | −131,56 | −66,71 | −99,38 |
| První plošný propad o 3 % | 20 / 20 | +28,93 | +3,30 | +0,62 | +22,16 |

Čisté součty v USDC po nákladech. Počty obchodů a vynechání tří dní se vztahují k běžnému provedení. Účet s 11 ukazateli vyhrál 96 obchodů, maximální propad účtu byl 0,536 %. Orientační 95% interval čistého výsledku při 5 000 převzorkováních 28denních bloků sahá od −73,21 do +349,73 USDC. Pro rozdíl proti jednoduššímu účtu vychází od −66,89 do +29,62 USDC.

## Proč nepokračovat s přidanými ukazateli

- Dne 10. 10. 2025 přinesl modelu jediný nákup ADA v 21.20 UTC čistých 130,39 USDC. Celý den vynesl 98,05 USDC. Po odečtení výsledku tohoto dne zbývá −15,32 USDC, jednoduchému pravidlu +8,08 USDC. Samotná část roku 2026 přinesla −28,07 a −0,48 USDC.
- Společných 77 obchodů přineslo modelu 100,74 USDC. Jeho dalších 145 obchodů ztratilo 18,01 USDC. U jednoduššího účtu vydělalo 70 odlišných obchodů 0,43 USDC. Rozdíly zahrnují i situace, kdy dřívější vstup další nákup zablokoval.
- Na všech 1 152 provedených příležitostech při jednotném limitu 125 USDC bez omezení souběhu správnost odhadu zisku měřená Brierovým skóre vyšla 0,2481 proti 0,2474 u jednoduchého pravidla. Střední čtvercová chyba čistého výnosu vážená vloženou částkou byla 0,001744 proti 0,001560. Nižší je u obou měr lepší.
- Na prvních 20 hlubokých propadech model vynechal dva ziskové obchody a ponechal jediný případ ochranného prodeje. Počet dní je nízký.

## Kontroly

V projektovém prostředí postupně spustit `recovery131.py`, `score131.py` a `audit131.py`. Lokální [výsledky](reports/recovery131/result.json) a [kontrola](reports/recovery131/audit.json) obsahují měření a kontrolní součty. Ověřili jsme všech 1 153 jednotlivých výsledků proti dříve vypočteným plněním, 24 simulací účtu a shodu kontroly se studií 104.
