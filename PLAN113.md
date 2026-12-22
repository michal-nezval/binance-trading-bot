# Plán pokusu 113 · Levnější provedení na Krakenu

Zapsáno 22. prosince 2026 před výpočtem prvního výsledku.

## Proč

Účet na Krakenu platí za každý obchod poplatek 0,05 % a polovinu rozpětí, u malých mincí 4 až 8 bazických bodů. Ročně to při 1,5násobku pozic stojí kolem 4 až 5 % účtu. Limitní pokyn, který čeká v knize, platí jen 0,02 % a rozpětí naopak vydělá. Pokus 95 C na Binance to nedoporučil, tam je ale rozpětí mnohem užší. Pokus 104 ukázal, že tvorba trhu na Krakenu prodělává. Tady jde o něco jiného: obchod stejně udělat musíme, jen hledáme levnější způsob.

## Pravidlo

1. Pokyn vznikne v 0:13 UTC. Nákup se postaví na nejlepší nabídku kupujících, prodej na nejlepší nabídku prodávajících, jen jako čekající pokyn.
2. Každých 5 minut se přesune na novou nejlepší cenu.
3. Co se nevyplní do 60 minut, provede se tržně.

Cena provedení se měří proti středu knihy v 0:13 včetně poplatku. Srovnání: tržní pokyn v 0:13.

**Hlavní předpoklad vyplnění je přísný:** pokyn se vyplní, až když se obchoduje za horší cenu, než je naše. Obchod přesně za naši cenu nestačí, před námi stojí fronta. Přehled bez výběru: vyplnění i přesně na ceně, čekání 15 a 180 minut.

## Data

- Živé knihy a obchody Krakenu z dnešní noci, všechny mince z výběru účtu 97EU, včetně 0:13 UTC. Pokyn se zkusí v každé celé hodině, aby bylo dost vzorků.
- Obchody Krakenu v době 0:00 až 3:30 UTC z aspoň 40 různých nocí let 2025 a 2026.

## Kdy postoupí

1. Průměrná úspora proti tržnímu pokynu aspoň 2 bazické body při přísném vyplnění, v historii i naživo.
2. Kladná ve většině nocí a u nákupů i prodejů zvlášť.
3. Úspora zůstane i u pokynů ve směru denního signálu účtu 97EU. Právě ty se vyplňují hůř, protože cena utíká.

Potom se způsob přidá do virtuálního bota jako samostatný účet.
