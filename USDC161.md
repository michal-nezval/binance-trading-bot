# Dřívější nákup při poklesu o 2 %

**Přidání dřívějšího vstupu zvýšilo počet nákupů z 36 na 51. Čistý výsledek za 993 dní klesl z 1 187,66 na 567,60 USDC.** Podmínky [plánu 161](plan161.json) nebyly splněny. Virtuální účet 160 pokračuje s původní hranicí 3 %.

Stejný model jako ve [studii 157](USDC157.md) posoudil první společný pokles alespoň čtyř z osmi párů USDC o 2 % za 15 minut. Při zamítnutí mohl ještě posoudit první 3% propad. Dřívější nákup měl přednost, bez druhého pokusu téhož dne. Při shodě času posuzujeme tutéž měnu jen jednou. Data spotu USDT končí vždy před okamžikem rozhodnutí. Doplnili jsme 72 denních archivů z 1. až 9. prosince 2026.

Simulace od 1. 4. 2024 do 19. 12. 2026 používá stejných 10 000 USDC, limit 2 000 USDC a 20 % hotovosti, naučený prodej, ochranu a náklady jako [studie 158](USDC158.md). Jde o opakovaně zkoumanou historii.

| Pravidlo | Nákupy | Čistý výsledek | Bez tří nejlepších dní | Při zátěži |
|---|---:|---:|---:|---:|
| Model jen při 3 % | 36 | +1 187,66 | +632,56 | +409,51 |
| Model jen při 2 % | 39 | +274,26 | +49,75 | −17,40 |
| Model při 2 % a po zamítnutí při 3 % | 51 | +567,60 | −126,86 | −36,92 |
| Každý první pokles o 2 % | 65 | +88,05 | −54,55 | −132,07 |

Částky jsou v USDC. Zátěž kombinuje prodlevu tří minut, účast 0,5 % objemu ve směru objednávky a skluz 0,15 % na každé straně. Poslední varianta v běžném scénáři přestala obchodovat 10. 3. 2025 po dosažení 2% hranice propadu účtu.

Při dřívějším nákupu se v 30 dnech rozhodnutí shodovalo s původní variantou. Mírně odlišná hotovost změnila výsledek těchto dní o −0,07 USDC. V 15 nových dnech přibylo 31,83 USDC. V šesti dnech se původní pozdější obchody za +489,30 změnily na dřívější za −162,53 USDC. Tyto skupiny lze určit až po skončení dne. Roční přepočet klesl ze 4,21 % na 2,05 % a maximální průběžný propad vzrostl z 0,54 % na 1,97 %. Orientační 95% interval rozdílu při párovém převzorkování ve 28denních blocích byl −1 393,59 až +1,75 USDC.

Postupně spustit `tail161.py`, `screen161.py`, `score161.py` a `audit161.py`. [Výsledky](reports/screen161/result.json) a [kontrola 96 simulací](reports/screen161/audit.json).
