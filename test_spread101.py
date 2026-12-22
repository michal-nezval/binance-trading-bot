import unittest
import numpy as np
import spread101 as s


class Spread(unittest.TestCase):
    def test_roundtrip(self):
        self.assertAlmostEqual(s.minimum_bp(1.001,.999),20.)
        for scenario in s.o.SCENARIOS:
            buy,sell=s.o.f.rates(scenario)[2:]
            r=s.minimum_bp(buy,sell)/20000
            self.assertAlmostEqual((1+r)*sell,(1-r)*buy)

    def test_ties_and_missing(self):
        x=np.full((576,2),np.nan,dtype=np.float32)
        x[0]=[25.,26.]
        x[-1]=[20.,19.]
        result=s.summary(x,20.)
        self.assertEqual(result["observed"]["pair_times"],4)
        self.assertEqual(result["above"],dict(pair_times=2,times=1,days=1))
        self.assertEqual(result["uncertain"]["pair_times"],1)
