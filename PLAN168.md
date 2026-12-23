# Plán pokusu 168 · Návrat vychýleného rozdílu cen mezi OKX a Krakenem

Zapsáno 23. prosince 2026 v 17:44 UTC, před stažením minutových cen.

## Myšlenka

Kontrakt téže mince je na OKX trvale asi o 13 bodů levnější než na Krakenu. Denní závěry se ale liší víc, rozdíl mezi dny kolísá asi o 58 bodů. Když se rozdíl na chvíli vychýlí, dá se levnější strana koupit, dražší prodat nakrátko a počkat na návrat. Na směru trhu nezáleží.

Většinu takových chvil nejspíš vyberou rychlejší hráči, nebo jde jen o zastaralé poslední ceny. Proto se počítají jen minuty, kdy se obchodovalo na obou burzách.

## Data

Minutové svíčky obou burz od 1. října do 22. prosince 2026. Mince s obratem na Krakenu aspoň 1 milion USD denně (medián za 30 dní) a dnešním polovičním rozpětím na OKX do 10 bodů, včetně BTC, ETH a SOL.

## Pravidlo, jediná varianta

1. g = závěr na OKX ÷ závěr na Krakenu − 1, jen v minutě, kdy se obchodovalo na obou burzách. m = medián g za předchozích 24 hodin (aspoň 200 takových minut).
2. Náklady páru C = 20 bodů na poplatcích a dvojnásobek polovičních rozpětí obou burz.
3. Vstup, když je |g − m| aspoň C + 10 bodů. Provede se až závěrem **následující** minuty, kdy se obchodovalo na obou burzách, nejvýš 5 minut po signálu.
4. Výstup, když se g vrátí k m na 5 bodů nebo ho překročí, nejpozději po 4 hodinách. Zase následující společnou minutou.
5. Zisk = změna g ve prospěch pozice minus C. Na minci jedna pozice.

## Rozhodnutí

Říjen slouží jen k popisu. Rozhoduje 1. listopadu až 22. prosince 2026, jednou.

**Projde,** když jsou aspoň 3 obchody denně dohromady, čistý zisk aspoň +5 bodů na obchod s t aspoň 3 (shluky po minci a dni) a zisk zůstane kladný bez tří nejlepších mincí. Potom následuje zkouška naživo na knihách obou burz. Jinak směr končí.
