# Plán pokusu 94 · Stejný signál bez sázky na směr trhu a na velikost koše

Zapsáno 22. prosince 2026 po nezávislé kontrole pokusu 93, před výpočtem jakékoli varianty.

## Proč

Kontrola potvrdila výpočty, ale našla dvě slabiny opravené verze 93:

1. Zbytkový sklon k shortům. Citlivost denního výnosu na průměrný pohyb koše byla v letech 2025 a 2026 −0,115. Trh klesal, takže asi polovina zisku pochází ze směru trhu.
2. Závislost na velikosti koše. Se 40 měnami skončil rok 2026 ztrátou, s 50 až 80 ziskem.

## Co se změní

- **Koše:** průměr čtyř portfolií pro 40, 60, 80 a 100 nejobchodovanějších měn. Každé má vlastní pořadí i vlastní stromy. Nic jiného se ve skóre nemění.
- **Směr trhu:** cílové váhy se před vyhlazením posunou nejmenší možnou změnou (metoda nejmenších čtverců) tak, aby součet vah i součet vah násobených betou byl nula. Beta měny se počítá za 60 dní proti průměrnému výnosu koše 60 měn, napůl se stáhne k jedné a ořízne na 0 až 2,5. Potom se hrubá expozice vrátí nejvýše na 1 a limit 5 % na měnu platí dál.

Žádná z hodnot se neladí. Vyhodnotí se čtyři varianty: 93, jen koše, jen beta, obojí.

## Rozhodnutí jen podle let 2021 až 2024

Varianta s oběma změnami nahradí 93 jako hlavní, pokud na vývojovém období splní všechno:

1. čistý výsledek je kladný v každém roce při běžných i horších nákladech,
2. Sharpeho poměr je alespoň 90 % hodnoty 93,
3. citlivost na průměrný pohyb koše je v absolutní hodnotě pod 0,05.

Jinak zůstává 93.

## Co s roky 2025 a 2026

Období je po šesti pohledech opotřebované a z kontroly už víme, jak na něm dopadly jednotlivé velikosti koše. Výsledek 94 se na něm spočítá jednou, uvede se bez ohledu na to, jak dopadne, a nebude se vydávat za nezávislý důkaz. Rozhodnou nová data: obě verze poběží vedle sebe jako dva virtuální účty.
