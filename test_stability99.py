import unittest
import numpy as np
import stability99 as s


class Stability(unittest.TestCase):
    def test_trend_exclusion(self):
        for names,count in ((s.d.COMMON,10),(s.d.LOCAL,5)):
            ids=s.keep_columns(names,True)
            self.assertEqual(len(names)-len(ids),count)
            self.assertTrue(all(not names[i].endswith("btc_vs_ma200") for i in ids))
            self.assertEqual(s.keep_columns(names,False),list(range(len(names))))

    def test_clock_spacing_and_rotation(self):
        mask=s.training_mask(12,True)
        self.assertTrue((mask.sum(0)==1).all())
        times=np.arange(len(mask))[:,None]*1440+s.d.CLOCK[None,:]
        self.assertTrue((np.diff(times[mask])>=60).all())
        np.testing.assert_array_equal(mask[:3],s.training_mask(3,True))
        self.assertTrue(s.training_mask(12,False).all())
