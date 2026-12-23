import unittest
from importlib.util import find_spec

if not find_spec("numpy"):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import numpy as np
import kusy128 as k


def case(seed, n=50, equity=100.0):
    g = np.random.default_rng(seed)
    price = np.exp(g.uniform(-7, 6, n))
    lot = 10.0 ** np.round(np.log10(g.uniform(.05, 3, n) / price))
    weight = g.normal(0, .03, n)
    weight -= weight.mean()
    return dict(want=weight * equity / price, held=np.zeros(n), price=price, lot=lot, sigma=g.uniform(.5, 1.5, n), beta=g.uniform(.6, 1.5, n), cost=np.full(n, .001), equity=equity)


def errors(c, units):
    e = (units - c["want"]) * c["price"] / c["equity"]
    return np.sqrt((c["sigma"] ** 2 * e ** 2).sum()), abs((c["beta"] * e).sum())


class BalanceTest(unittest.TestCase):
    def test_whole_lots_close_to_target_and_balanced(self):
        better = 0
        for seed in range(30):
            c = case(seed)
            units = k.balance(**c)
            count = units / c["lot"]
            np.testing.assert_allclose(count, np.round(count), atol=1e-6)
            self.assertLessEqual(np.abs(count - c["want"] / c["lot"]).max(), 1.0 + 1e-9)     # nikdy dál než o jeden kus
            down = np.sign(c["want"]) * np.floor(np.abs(c["want"]) / c["lot"]) * c["lot"]
            own, tilt = errors(c, units)
            self.assertLess(own, errors(c, down)[0])
            better += tilt < errors(c, down)[1]
        self.assertGreaterEqual(better, 25)

    def test_keeps_position_when_the_change_is_not_worth_it(self):
        c = case(1)
        rows = [k.balance(**c)]
        for _ in range(4):
            rows.append(k.balance(**(c | dict(held=rows[-1]))))
        self.assertLess((rows[1] != rows[0]).sum(), 6)
        np.testing.assert_array_equal(rows[-1], rows[-2])                           # při stejném cíli se pozice ustálí, nekmitají
        moved = k.balance(**(c | dict(held=rows[-1], want=c["want"] * 1.003)))
        self.assertLess((moved != rows[-1]).sum(), 4)

    def test_coin_without_target_is_closed(self):
        c = case(2)
        c["want"][3], c["held"][3] = 0.0, 5 * c["lot"][3]
        self.assertEqual(k.balance(**c)[3], 0.0)


if __name__ == "__main__":
    unittest.main()
