"""Vývoj pokusu 92 B. Čte jen data do 31. 12. 2024."""
import sys
from dataclasses import replace
import pandas as pd
import carry92 as c

B = c.Rules()
SETS = {
    "prahy": {f"d{d}-e{int(e*100)}-x{int(x*100)}": replace(B, days=d, enter=e, leave=x)
              for d in (3, 7, 14) for e, x in ((.10, .05), (.15, .05), (.20, .05), (.30, .05), (.20, .10), (.20, .0))},
    "tvar": {f"s{s}-p{int(p/1e6)}": replace(B, slots=s, perp_floor=p) for s in (5, 10, 20) for p in (5e6, 20e6, 100e6)},
}


def table(data, plans, markets=c.MARKETS, start="2020-02-01"):
    rows = []
    for label, rules in plans.items():
        for m in markets:
            rows.append(dict(var=label, market=m.label, **c.stats(*c.simulate(data, rules, m, start))))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    data = c.Data("dev")
    print(len(data.names), "dvojic")
    with pd.option_context("display.width", 260, "display.max_columns", 50, "display.max_rows", 200):
        for name in sys.argv[1:] or SETS:
            print(table(data, SETS[name], c.MARKETS if name != "prahy" else c.MARKETS[:2]).round(3).to_string(index=False))
