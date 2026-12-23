"""Zaokrouhlení cílového portfolia na celé kusy pro malé účty (pokus 128). Chyby jednotlivých mincí se navzájem vyrovnávají, aby nevznikla sázka na celý trh."""
import numpy as np

HORIZON, CARE, MARKET = 5 / 365, 5, .6      # kolik let chyba v průměru trvá, jak moc vadí riziko a roční kolísání trhu


def balance(want, held, price, lot, sigma, beta, cost, equity):
    """Kusy, které mají být v portfoliu. `want` a `held` jsou množství, `sigma` roční kolísání, `cost` poplatek a půl rozpětí.

    Začne nejbližšími násobky a pak zkouší u každé mince zaokrouhlit jinak nebo nechat dosavadní počet, dokud klesá riziko chyb i s náklady."""
    v, goal, have = lot * price / equity, want / lot, held / lot                    # hodnota kusu jako podíl účtu
    x = np.where(want == 0, 0.0, np.round(goal))
    risk, error = CARE * HORIZON, (x - goal) * v
    tilt = (beta * error).sum()
    for _ in range(4):
        moved = False
        for j in np.argsort(-v, kind="stable"):
            if want[j] == 0:
                continue
            best, pick = -1e-12, None
            for y in {np.floor(goal[j]), np.ceil(goal[j])} | ({have[j]} if abs(have[j] - goal[j]) <= 1 else set()):
                e = (y - goal[j]) * v[j]
                change = risk * (sigma[j] ** 2 * (e ** 2 - error[j] ** 2) + MARKET ** 2 * ((tilt + beta[j] * (e - error[j])) ** 2 - tilt ** 2)) \
                    + (abs(y - have[j]) - abs(x[j] - have[j])) * v[j] * cost[j]
                if change < best:
                    best, pick = change, y
            if pick is not None:
                e = (pick - goal[j]) * v[j]
                tilt, error[j], x[j], moved = tilt + beta[j] * (e - error[j]), e, pick, True
        if not moved:
            break
    return x * lot
