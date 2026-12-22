import tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import hodnoceni94 as h


def table(days=60, drift=.001, seed=0):
    rng = np.random.default_rng(seed)
    index = pd.date_range("2027-01-01", periods=days)
    basket = pd.Series(rng.normal(-.002, .03, days), index)
    r = drift - .1 * basket
    trades = pd.DataFrame(dict(at=index + pd.Timedelta(minutes=3), value=100.0, slip_bp=2.0))
    return 10_000 * (1 + r).cumprod(), trades, basket


class JudgeTest(unittest.TestCase):
    def value(self, y, name):
        return y[y.podminka.str.contains(name)].iloc[0]

    def test_market_part_is_removed(self):
        y, _ = h.judge(*table())
        self.assertAlmostEqual(self.value(y, "bez pohybu").hodnota, .365, 6)
        self.assertAlmostEqual(self.value(y, "citlivost").hodnota, -.1, 6)
        y, _ = h.judge(*table(drift=-.0001))            # zisk jen z poklesu trhu nestačí
        self.assertFalse(self.value(y, "bez pohybu").splneno)

    def test_limits(self):
        e, t, m = table()
        e.iloc[30:] *= .8
        t["slip_bp"] = 20.0
        y, _ = h.judge(e, t[t["at"] < "2027-01-20"], m)
        for name in ("propad", "týdny", "skluz"):
            self.assertFalse(self.value(y, name).splneno, name)

    def test_midnight_valuation_belongs_to_previous_day(self):
        with tempfile.TemporaryDirectory() as box:
            ms = lambda s: int(pd.Timestamp(s, tz="UTC").timestamp() * 1000)
            pd.DataFrame(dict(time=[ms("2027-01-01 00:03"), ms("2027-01-01 12:00"), ms("2027-01-02 00:01"), ms("2027-01-02 00:03")], equity=[1.0, 2.0, 3.0, 4.0])).to_csv(Path(box) / "equity.csv", index=False)
            pd.DataFrame(dict(time=[ms("2027-01-01 00:03")], value=[1.0], slip_bp=[1.0])).to_csv(Path(box) / "trades.csv", index=False)
            e, _, _ = h.account(box)
            self.assertEqual(e.tolist(), [3.0, 4.0])


if __name__ == "__main__":
    unittest.main()
