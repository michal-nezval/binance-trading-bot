# Plán pokusu 152 · Dva trhy uvnitř OKX Europe

Zapsáno 23. prosince 2026 v 14:29 UTC, před stažením dat. Mnoho mincí se na OKX Europe obchoduje za eura i za USDC. Bot by čekal s nákupem v tenčí eurové knize a koupenou minci hned prodal v knize USDC.

**Data:** veřejná historie obchodů, 14 dní od 1. do 14. prosince 2026, 70 mincí s nejvyšším eurovým obratem bez BTC a ETH. Minutové svíčky párů USDC slouží jen k hledání kandidátů, rozhodují jednotlivé obchody.

**Pravidlo:** férová cena = poslední obchod v páru USDC (nejvýš 60 vteřin starý) × kurz USDC/EUR. Nákupní pokyn leží 35 bodů pod ní, prodejní 35 bodů nad ní. Vyplní se jen tehdy, když se v eurech obchoduje za cenu horší než náš pokyn. Započte se 10 % takového objemu, nejvýš 200 EUR na obchod. Protiobchod je první obchod v páru USDC aspoň vteřinu potom ve směru, ve kterém bychom obchodovali my.

**Poplatky:** oficiální stránka OKX pro EU uvádí 0,08 % za čekající a 0,10 % za okamžitý pokyn. Jiné weby uvádějí víc, proto se počítá i celkem 0,30 %.

**Projde,** když je aspoň 70 obchodů, průměrný čistý zisk kladný i na dolní mezi 95% intervalu podle dní, celkem aspoň 1 EUR denně a kladný bez nejlepší mince. Všechno při poplatcích 0,18 %, při 0,30 % aspoň nula. Potom následuje týden nanečisto naživo. Jinak nápad končí.
