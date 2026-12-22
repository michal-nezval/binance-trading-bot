import unittest
import numpy as np
import pandas as pd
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


if __name__ == "__main__":
    unittest.main()
