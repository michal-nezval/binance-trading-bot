import unittest
import numpy as np
from split137 import Slice,acceptable,MIN


class SplitTests(unittest.TestCase):
    def allocation(self,arm):
        data=np.array([[101.,2.,202.,MIN],[99.,3.,297.,MIN],[105.,3.,315.,MIN]])
        return Slice(data,100.,0.,arm).pieces(8.,.01)

    def test_straddling_print_is_shared(self):
        base,extra=self.allocation("split")
        np.testing.assert_allclose(base,[2.02,1.98,0.])
        np.testing.assert_allclose(extra,[0.,.99,0.])
        other,bonus=self.allocation("rising")
        np.testing.assert_allclose(other,base)
        np.testing.assert_allclose(bonus,[0.,0.,3.15])

    def test_no_retroactive_use(self):
        data=np.array([[90.,2.,180.,MIN],[110.,6.,660.,MIN]])
        for length in (1,2):
            side=Slice(data[:length],100.,0.,"split")
            first,extra=side.pieces(8.,.01)
            self.assertAlmostEqual(first[0],1.8)
            self.assertAlmostEqual(extra.sum(),0.)

    def test_partial_match(self):
        data=np.array([[80.,20.,1600.,MIN]])
        for arm,wanted in (("split",8.),("rising",4.)):
            fill=Slice(data,100.,.0005,arm).take(1,2,8.,.01)
            self.assertAlmostEqual(fill.used,wanted)
            self.assertAlmostEqual(fill.got,wanted/80.)

    def test_exact_limit_and_empty(self):
        self.assertTrue(acceptable(np.array([100.]),100.05,.0005)[0])
        self.assertFalse(acceptable(np.array([100.]),100.049,.0005)[0])
        side=Slice(np.empty((0,4)),1.,0.,"split")
        self.assertEqual(side.take(1,2,500.,.01).got,0.)

    def test_random_participation(self):
        rng=np.random.default_rng(1237)
        for n in (1,17,100,10000):
            price=rng.integers(90,110,n)
            qty=rng.integers(1,50,n)
            raw=np.column_stack((price,qty,price*qty,np.full(n,MIN)))
            for arm in ("rising","split"):
                base,extra=Slice(raw,100.,.0005,arm).pieces(1000.,.01)
                self.assertTrue(np.all(base+extra<=price*qty*.01+1e-8))
                self.assertTrue(np.all(extra[np.cumsum(base)<500-1e-8]==0.))
                self.assertLessEqual(max(np.sum(base),np.sum(extra)),500.+1e-8)
