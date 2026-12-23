# Plán pokusu 141 · Neshoda modelů jako varování

Zapsáno 23. prosince 2026 v 8:49 UTC, před výpočtem prvního výnosu.

**Hypotéza:** mince, na kterých se různé modely neshodnou, bývají předražené optimisty a později zaostávají (Chu, Shen a Zhu, přijato v JFQA). Dnešní skóre neshodu zahazuje.

**Pravidlo, jediná varianta:**

1. Při každém čtvrtletním učení 30 modelů LightGBM s nastavením verze 97, každý na pevné náhodné polovině vlastností (semínka 1 až 30) a stejných řádcích.
2. Neshoda = směrodatná odchylka pořadí mince mezi 30 modely, průměr za 5 dní.
3. Nové skóre = 0,75 × dosavadní + 0,25 × (1 − pořadí neshody).
4. Kontrola se stejnou vahou: místo neshody pořadí 30denního kolísání.

**Vývoj:** Binance 2021 až 2024 proti verzi 97. Postoupí při rozdílu aspoň +1,5 % ročně při stejném kolísání, kladném i při horších nákladech, lepším než kontrola a s náhodou pod 10 %. Kraken od dubna 2022 se vypíše pro přehled.

**Potvrzení:** leden 2025 až listopad 2026 jednou se stejnou hranicí a oběma roky kladnými.
