import unittest
import numpy as np
import events107 as scan
import evaluate107 as ev
from evaluate107 import f


class MildDips(unittest.TestCase):
    def test_threshold_uses_first_closed_event(self):
        raw=np.full((1440,8,8),100.)
        raw[19,:4,3]=99.
        raw[24,:5,3]=96.
        self.assertEqual(scan.first(raw,1)[:3],(20,"BTC",4))
        self.assertEqual(scan.first(raw,3)[:3],(25,"BTC",5))
        raw[15:20,1,5]=0
        self.assertEqual(scan.first(raw,1)[:3],(25,"BTC",5))
        raw[:]=100.
        raw[1339,:4,3]=95
        self.assertIsNone(scan.first(raw,1))

    def test_equivalent_on_shared_domain(self):
        raw=np.full((1440,8),100.)
        raw[19,2:4]=96.
        np.testing.assert_array_equal(f.features(raw[:20],5),f.e.l.features(raw[:20],5))
        rng=np.random.default_rng(42)
        rows=[(f"2024-01-{i+1:02d}",20,"BTC",rng.normal(size=6),float(i-9)) for i in range(20)]
        new=[(d.replace("2024-01","2024-06"),t,k,x,y) for d,t,k,x,y in rows]
        old=f.e.l.fit(rows)
        model=f.fit(new)
        for key in ("money","win","mean","sd"):
            np.testing.assert_equal(old[key],model[key])
        with self.assertRaises(ValueError):
            f.fit(new+[(f.CUT,*new[0][1:])])

    def test_only_mild_features(self):
        x=np.full((20,8),100.)
        x[19,2:4]=99
        self.assertAlmostEqual(f.features(x,4)[0],-.01)
        with self.assertRaises(ValueError):
            f.e.l.features(x,4)
        with self.assertRaises(ValueError):
            f.features(x,3)
