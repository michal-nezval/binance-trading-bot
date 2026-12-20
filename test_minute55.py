import unittest
import numpy as np
from minute55 import ASSETS,inputs,window_inputs


class MinuteContext(unittest.TestCase):
    def setUp(self):
        self.bars = np.ones((2,1440,len(ASSETS),4))

    def test_midnight_and_quarter_exclude_the_current_minute(self):
        before = window_inputs(self.bars,np.array([0,1]))
        self.assertTrue(np.isnan(before[0,0]).all())
        np.testing.assert_array_equal(before[1,0],before[1,1])
        self.bars[1,15:,:,:] *= 3.
        after = window_inputs(self.bars,np.array([1]))
        np.testing.assert_array_equal(before[1,:2],after[0,:2])
        self.assertGreater(after[0,2,0,1],before[1,2,0,1])
        self.bars[0,-1,:,3] = 2.
        changed = window_inputs(self.bars,np.array([1]))
        self.assertAlmostEqual(changed[0,0,0,0],np.log(2.))
        np.testing.assert_array_equal(after[:,1:],changed[:,1:])

    def test_signed_flow_and_weighted_price(self):
        window = self.bars[:1,None,:15].copy()
        window[0,0,-1,:,:] = [2.,4.,0.,3.]
        one = [np.log(3),np.log(5),1.,4/32,.5,0.]
        five = [np.log(3),np.log(13),4/12,12/32,3*10/12-1,0.]
        np.testing.assert_allclose(inputs(window)[0,0,0],one+five,rtol=1e-6)

    def test_no_turnover_and_corrupt_volumes(self):
        window = self.bars[:1,None,:15].copy()
        window[:,:,:,:,1:3] = 0.
        np.testing.assert_array_equal(inputs(window)[0,0,0],[0.,0.,0.,0.,0.,1.]*2)
        window[0,0,0,0,2] = -1.
        with self.assertRaises(ValueError):
            inputs(window)


if __name__=="__main__":
    unittest.main()
