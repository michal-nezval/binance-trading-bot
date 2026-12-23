import tempfile, unittest
from unittest import mock
from importlib.util import find_spec
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import forward94 as f


class ForwardTest(unittest.TestCase):
    def test_incomplete_day_waits(self):
        day = pd.Timestamp("2026-12-21")
        have = {"2026-12-21": {"A", "B"}}
        self.assertFalse(f.complete(have, day, {"A", "B", "C"}))
        self.assertTrue(f.complete(have, day, {"A", "B"}))
        self.assertFalse(f.complete({}, day, {"A"}))

    def test_delisted_contract_does_not_block_forever(self):
        many = {str(i) for i in range(50)}
        have = {"2026-12-21": many, "2026-12-22": many}
        self.assertTrue(f.complete(have, pd.Timestamp("2026-12-21"), many | {"GONE"}))

    def test_half_uploaded_day_waits_at_most_a_week(self):
        many, day = {str(i) for i in range(50)}, pd.Timestamp("2026-12-21")
        half = set(sorted(many)[:30])
        have = {"2026-12-21": half, "2026-12-22": half}
        self.assertFalse(f.complete(have, day, many))
        self.assertTrue(f.complete(have | {"2026-12-28": half}, day, many))

    def test_missing_spot_day_waits_for_the_next_one(self):
        many, day = {str(i) for i in range(50)}, pd.Timestamp("2026-12-21")
        self.assertFalse(f.complete({}, day, many, needed=False))
        self.assertTrue(f.complete({"2026-12-22": many}, day, many, needed=False))
        self.assertFalse(f.complete({"2026-12-22": many}, day, many))

    def test_cover_prefers_monthly_archive(self):
        keys = f.cover(["x/A-1h-2026-11.zip"], ["x/A-1h-2026-11-30.zip", "x/A-1h-2026-12-01.zip", "x/A-1h-2026-12-02.zip"],
                       pd.Timestamp("2026-11-20"), pd.Timestamp("2026-12-02"))
        self.assertEqual(keys, ["x/A-1h-2026-11.zip", "x/A-1h-2026-12-01.zip"])

    def test_funding_formula(self):
        at = np.arange(16 * 60) * 60_000.0
        rows = lambda p: np.stack([at, np.full_like(at, p), np.full_like(at, p)], 1)
        calm = f.funding(rows(.0002), 8, 0, 17 * f.HOUR)
        self.assertEqual([t for t, _ in calm], [8 * f.HOUR, 16 * f.HOUR])
        self.assertAlmostEqual(calm[0][1], .0001)                       # malá prémie dává základní sazbu
        self.assertAlmostEqual(f.funding(rows(.0030), 8, 0, 9 * f.HOUR)[0][1], .0025)
        self.assertAlmostEqual(f.funding(rows(-.0030), 4, 0, 5 * f.HOUR)[0][1], -.0025 / 2)

    def test_zero_interest_contract(self):
        at = np.arange(9 * 60) * 60_000.0
        rows = np.stack([at, np.full_like(at, -.0002), np.full_like(at, -.0002)], 1)
        self.assertEqual(f.basic([(i, 0.0 if i % 3 else .00002) for i in range(60)], 8), 0.0)
        self.assertEqual(f.basic([(i, .00005 if i % 3 else .00002) for i in range(60)], 4), .0001)
        self.assertEqual(f.basic([], 4), .0001)
        self.assertAlmostEqual(f.funding(rows, 8, 0, 9 * f.HOUR, 0.0)[0][1], 0.0)

    def test_missing_index_uses_last_known_rate(self):
        got = f.funding(np.zeros((0, 3)), 8, 0, 9 * f.HOUR, .0001, .0003)
        self.assertEqual(got, [(0, .0003), (8 * f.HOUR, .0003)])
        self.assertEqual(f.funding(np.zeros((0, 3)), 8, 0, 9 * f.HOUR), [])

    def test_side_account_failure_does_not_stop_main(self):
        api, done = mock.Mock(end=pd.Timestamp("2026-12-24")), []
        def follow(api, box, version, first):
            if version == self.bad:
                raise ValueError("zkouška")
            done.append(version)
        with tempfile.TemporaryDirectory() as box, mock.patch.object(f, "Archive", return_value=api), mock.patch.object(f, "Store"), mock.patch.object(f, "follow", follow), mock.patch("eu105.Kraken"), mock.patch("eu157.Both"), mock.patch("builtins.print"):
            with mock.patch("sys.argv", ["x", "--box", box]):
                self.bad = "93"
                f.main()
                self.assertEqual(done, ["94", "97", "99", "94x2", "97EU", "97EU100", "94C", "97EU100C", "97EU2C"])
                self.bad = "94"
                with self.assertRaises(ValueError):
                    f.main()


if __name__ == "__main__":
    unittest.main()
