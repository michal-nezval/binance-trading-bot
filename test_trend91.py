import unittest
from importlib.util import find_spec
import numpy as np

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import trend91 as t


def market(days=420, assets=12, seed=0, drift=None):
    rng = np.random.default_rng(seed)
    r = rng.normal(-.008 ** 2 / 2 if drift is None else drift, .008, (days * 24, assets))
    p = np.exp(np.cumsum(r, 0)) * 100
    o = np.vstack([p[:1], p[:-1]])
    cube = np.stack([o, np.maximum(o, p) * 1.001, np.minimum(o, p) * .999, p, np.full_like(p, 1e5), 1e5 * (o + p) / 2], -1)
    return cube.astype("f4"), ["BTC"] + [f"X{i}" for i in range(1, assets)]


RULES = t.Rules(lookbacks=(5, 20, 60), count=6)


class Trend(unittest.TestCase):
    def test_cash_reconciles_with_log(self):
        cube, names = market()
        d = t.daily(cube)
        w, _, _ = t.weights(d, RULES, names)
        r = t.run(w, d, cube, names, start="2017-10-20")
        buys, sells = r.log[r.log.side > 0], r.log[r.log.side < 0]
        spent = (buys.units * buys.price + buys.cost).sum()
        got = (sells.units * sells.price - sells.cost).sum()
        units = (r.log.side * r.log.units).groupby(r.log.asset).sum()
        # konečná hodnota = hotovost + držené kusy za poslední závěr; poslední den se ještě nemusel obchodovat
        last = {n: d["close"][len(w) - 2, i] for i, n in enumerate(names)}
        value = 10_000 - spent + got + sum(units[a] * last[a] for a in units.index)
        self.assertAlmostEqual(value, r.equity[-1], delta=1e-3 * value)
        self.assertGreater(10_000 - spent + got, -1e-6)
        self.assertTrue((units > -1e-9).all())

    def test_signals_ignore_future(self):
        cube, names = market()
        d = t.daily(cube)
        full, _, _ = t.weights(d, RULES, names)
        for k in (150, 301):
            part, _, _ = t.weights(t.daily(cube[:k * 24]), RULES, names)
            np.testing.assert_allclose(part, full[:k], atol=1e-12)

    def test_execution_uses_next_hour_only(self):
        cube, names = market()
        price, volume = t.fills(cube, 400, 0, 0)
        self.assertAlmostEqual(price[10, 3], cube[11 * 24, 3, t.Q] / cube[11 * 24, 3, t.BASE], places=3)

    def test_costs_hurt_and_random_market_has_no_edge(self):
        gains = []
        for seed in range(6):
            cube, names = market(seed=seed)
            d = t.daily(cube)
            w, _, _ = t.weights(d, RULES, names)
            free = t.run(w, d, cube, names, t.replace(t.NORMAL, fee=0., slip=0.), start="2017-10-20").equity[-1]
            paid = t.run(w, d, cube, names, start="2017-10-20").equity[-1]
            worse = t.run(w, d, cube, names, t.WORSE, start="2017-10-20").equity[-1]
            self.assertGreater(free, paid)
            self.assertGreater(paid, worse)
            gains.append(free / 10_000 - 1)
        self.assertLess(abs(np.mean(gains)), .08)

    def test_delisting_sells_with_penalty(self):
        cube, names = market(drift=.0003)
        cube[300 * 24:, 2] = np.nan
        d = t.daily(cube)
        self.assertEqual(np.flatnonzero(t.vanished(d)[:, 2]).tolist(), [300])
        w = np.zeros((420, 12))
        w[250:, 2] = .2
        r = t.run(w, d, cube, names, start="2017-10-20")
        last = r.log.iloc[-1]
        self.assertEqual((last.asset, last.side), ("X2", -1.0))
        self.assertAlmostEqual(last.price, d["close"][299, 2] * .98, places=3)
        self.assertEqual(r.exposure[-1], 0)

    def test_capacity_limits_fill(self):
        cube, names = market()
        cube[..., t.Q] *= 1e-4
        cube[..., t.BASE] *= 1e-4
        d = t.daily(cube)
        w = np.zeros((420, 12))
        w[250:, 2] = .2
        r = t.run(w, d, cube, names, start="2017-10-20")
        self.assertTrue((r.log.units * r.log.price <= .011 * np.nanmax(cube[..., 2, t.Q])).all())

    def test_stable_and_leveraged_excluded(self):
        import panel91 as p
        self.assertFalse(any(map(p.tradable, ("USDC", "FDUSD", "BTCUP", "ETHDOWN", "PAXG", "WBTC", "EUR"))))
        self.assertTrue(all(map(p.tradable, ("BTC", "SOL", "JUP", "PEPE"))))


if __name__ == "__main__":
    unittest.main()
