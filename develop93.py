"""Samostatné příznaky pokusu 93 na vývojovém období."""
import numpy as np
import pandas as pd
import cross93 as x
import hourly91 as h

if __name__ == "__main__":
    p = x.Panel("dev")
    f = x.features(p)
    print(len(p.names), "kontraktů")
    for count in (40, 80):
        ok = p.universe(count)
        rows = []
        for k, v in f.items():
            r = x.rank(v, ok)
            w = x.portfolio(r, ok, p.sigma(), smooth=.3)
            rows.append(dict(kos=count, priznak=k, **x.stats(x.evaluate(p, w))))
        h.show(pd.DataFrame(rows))
        print("měn v koši", {int(y): int(ok[p.index.year == y].sum(1).mean()) for y in range(2020, 2025)})
