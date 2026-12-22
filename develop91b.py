"""Hodinové porovnání složek na vývojovém období do 31. 12. 2024."""
import sys
from dataclasses import replace
import hourly91 as h
import trend91 as t

FAST = replace(t.Rules(), lookbacks=(5, 10, 20, 30))
WIDE = replace(t.Rules(), lookbacks=(5, 10, 20, 30, 60, 90))
P = h.Plan
SETS = {
    "slozky": {
        "rychle-1faze": P(FAST), "rychle-4faze": P(FAST, phases=(0, 6, 12, 18)),
        "siroke-1faze": P(WIDE), "siroke-4faze": P(WIDE, phases=(0, 6, 12, 18)),
        "jen-propady": P(replace(FAST, target=0.0), dip_size=.05),
        "jen-propady-trh": P(replace(FAST, target=0.0), dip_size=.05, dip_market=True),
        "siroke+propady": P(WIDE, phases=(0, 6, 12, 18), dip_size=.05),
    },
    "okoli-trend": {f"k{c}-c{int(g*100)}-{gate}": P(replace(FAST, count=c, target=g, gate=gate), phases=(0, 6, 12, 18))
                    for c, g, gate in ((10, .6, "none"), (15, .6, "none"), (30, .6, "none"), (30, .9, "none"), (20, .8, "none"), (20, .6, "btc"), (30, .9, "btc"))},
    "okoli-propady": {f"k{k}-d{hold}-o{back}": P(replace(FAST, target=0.0), dip_size=.03, dip_market=True, dip_k=k, dip_hold=hold, dip_back=back)
                      for k, hold, back in ((2, 24, 24), (1.5, 24, 24), (2.5, 24, 24), (2, 12, 24), (2, 48, 24), (2, 24, 12), (2, 24, 48))},
    "spojeni": {f"trend{int(g*100)}+propad{int(s*1000)}": P(replace(FAST, target=g), phases=(0, 6, 12, 18), dip_size=s, dip_market=True, dip_total=10 * s)
                for g, s in ((.6, .02), (.6, .03), (.6, .05), (.8, .03))},
    "vyber": {
        "rychle": P(replace(FAST, count=30), phases=(0, 6, 12, 18)),
        "siroke": P(replace(WIDE, count=30), phases=(0, 6, 12, 18)),
        "vsech9": P(replace(t.Rules(), count=30), phases=(0, 6, 12, 18)),
        "rychle-btc": P(replace(FAST, count=30, gate="btc"), phases=(0, 6, 12, 18)),
        "rychle-1faze": P(replace(FAST, count=30)),
        "stred": P(replace(FAST, count=30, lookbacks=(10, 20, 30, 60)), phases=(0, 6, 12, 18)),
    },
    "detail": {
        "pasmo05": P(replace(FAST, count=30), phases=(0, 6, 12, 18), band=.005),
        "pasmo15": P(replace(FAST, count=30), phases=(0, 6, 12, 18), band=.015),
        "vek120": P(replace(FAST, count=30, age=120), phases=(0, 6, 12, 18)),
        "vek365": P(replace(FAST, count=30, age=365), phases=(0, 6, 12, 18)),
        "vol30": P(replace(FAST, count=30, vol_days=30), phases=(0, 6, 12, 18)),
        "posun3": P(replace(FAST, count=30), phases=(3, 9, 15, 21)),
    },
}
if __name__ == "__main__":
    p = h.Panel("USDT", "dev")
    print(len(p.names), "měn")
    for name in sys.argv[1:] or SETS:
        h.show(h.table(p, SETS[name]))
