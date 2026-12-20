import unittest
import numpy as np

from horizon_books26 import capture
from horizon_inputs26 import bars, combine, completed
from multiscale26 import pool, standardize, selection, VARIANTS, SCALES


class Horizons(unittest.TestCase):
    def test_subsecond_order_and_boundary(self):
        def updates():
            for t in (1000,1300,1400,1900,2000):
                yield t,t+10,(float(t),1,2,3,4,5,6,7)
            raise AssertionError("Read past decision")
        fast,slow = capture(updates(),{2000:(2000,2010)})[2000]
        self.assertEqual(np.isfinite(fast[:,0]).sum(),5)
        self.assertEqual(np.isfinite(slow[:,0]).sum(),2)
        self.assertEqual(slow[-1,0],0)
        self.assertEqual(slow[-2,0],-5000)
        self.assertAlmostEqual(fast[-2,0],-500)

    def test_no_bridge_after_missing_coverage(self):
        frame = tuple(range(1,9))
        fast,slow = capture([(1000,1001,frame),(2000,2001,None),(3000,3001,frame)],
                            {3000:(3000,3001)})[3000]
        self.assertTrue(np.isnan(slow[:-1]).all() and np.isnan(fast[:-1]).all())

    def test_time_bins_preserve_partial_coverage(self):
        x = np.arange(10,dtype=float).reshape(1,10,1)
        x[0,[0,1,2,5]] = np.nan
        out = combine(x,5)
        self.assertTrue(np.isnan(out[0,0,0]))
        self.assertAlmostEqual(out[0,1,0],7.5)
        scaled = np.array([[[1.,1.],[0.,0.],[3.,1.],[5.,1.]]])
        np.testing.assert_array_equal(pool(scaled,2),[[[1.,.5],[4.,1.]]])

    def test_unclosed_candles_cannot_change_past(self):
        x = np.ones((30,8))
        x[:,5:8] = [100,4,20]
        x[14,3] = 2.
        a = completed(bars(x,5),np.array([17]),5,2)
        self.assertAlmostEqual(a[0,-1,0],np.log(2))
        self.assertAlmostEqual(a[0,-1,-1],.2)
        x[15:]*=30
        np.testing.assert_array_equal(a,completed(bars(x,5),np.array([17]),5,2))
        with self.assertRaises(ValueError):
            completed(bars(x,5),np.array([9]),5,2)

    def test_train_only_normalization_and_fusion_shapes(self):
        rng = np.random.default_rng(42)
        data = {s:rng.normal(size=(4,31,2)) for s in SCALES}
        out,_ = standardize(data,[0,1])
        self.assertEqual(out["365d"].shape,(4,32,3))
        self.assertTrue((out["365d"][:,0]==0).all())
        self.assertEqual(out["joint"].shape,(4,30,3*len(SCALES)))
        for x in data.values():
            x[2:]+=100
        other,_ = standardize(data,[0,1])
        for key in VARIANTS:
            np.testing.assert_array_equal(out[key][:2],other[key][:2])

    def test_length_selected_separately_from_combined_models(self):
        errors = dict.fromkeys(VARIANTS,10)
        errors.update({"1h":2,"prices":3,"joint":1})
        self.assertEqual(selection(errors),("1h","joint"))
