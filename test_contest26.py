import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import contest26 as c
from support25_review import frozen_stats


class Comparison(unittest.TestCase):
    def test_feature_isolation(self):
        rng = np.random.default_rng(16)
        train = rng.normal(size=(100, 22))
        train[:, 0] = train[:, -1]
        x = rng.normal(size=(5, 21))
        plain, local, btc = c.predict(train, x)
        x[:, -1] += 5
        after = c.predict(train, x)
        np.testing.assert_allclose(plain, train[:, 0].mean())
        np.testing.assert_allclose(local, after[1])
        self.assertTrue(np.all(after[2] > btc))
        # A later test observation cannot change any earlier prediction.
        x[-1] *= 10000
        np.testing.assert_allclose(c.predict(train, x)[2][:-1], after[2][:-1])

    def test_only_completed_and_eligible(self):
        start = c.stamp("2023-01-01")
        rows = np.zeros((4, len(c.COLUMNS)))
        rows[:, 0] = start + np.arange(4) * c.DAY
        rows[:, 2] = rows[:, 0] + 60000
        rows[:, 3:5] = [100, 1]
        rows[-1, 3] = 0
        states = {start + i*c.DAY: [0]*5 for i in (0, 1, 3)}
        with TemporaryDirectory() as folder, patch.object(c, "CACHE", Path(folder)):
            path = Path(folder) / "2023-01.npz"
            np.savez(path, rows=rows, columns=c.COLUMNS)
            data = c.sample("2023-01", states, {start + c.DAY})
            self.assertEqual(data.shape, (1, 22))
            self.assertEqual(data[0, 0], 100)
            rows[0, 2] = c.stamp("2023-02-01")
            np.savez(path, rows=rows, columns=c.COLUMNS)
            with self.assertRaises(ValueError):
                c.sample("2023-01", states, set())

    def test_no_replacement_or_other_period(self):
        days = [dict(day=d, arm="base") for d in ("A", "B")]
        orders = [dict(day=d, arm=arm, state=state, net=net) for d, arm, state, net in (
            ("A", "base", "held", "3"), ("B", "base", "faded", "-1"),
            ("B", "held", "held", "50"), ("C", "base", "held", "100"))]
        results = {r["arm"]: r for r in frozen_stats(days, orders, "example")}
        self.assertEqual(results["base"]["net"], 2)
        self.assertEqual(results["held"]["net"], 3)
        self.assertEqual(results["held"]["skipped_net"], -1)
        self.assertEqual(results["held"]["without_best"], 0)
