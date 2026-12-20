import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Order
    from market import STEP
    from volatility_size import adjusted, ratio, size


@unittest.skipIf(np is None,"Sizing analysis uses NumPy")
class VolatilityTests(unittest.TestCase):
    def test_equal_scale_by_price_and_missing_history(self):
        x=np.exp(np.cumsum(np.r_[0.,np.full(21*96,.0001),np.full(7*96,.0002)]))
        self.assertAlmostEqual(ratio(x),2.)
        self.assertAlmostEqual(ratio(190*x),2.)
        x[570]=np.nan
        self.assertIsNone(ratio(x))
        self.assertIsNone(ratio(np.ones_like(x)))
        with self.assertRaises(ValueError):
            ratio(x[1:])

    def test_missing_data_does_not_increase_active_and_caps_hold(self):
        self.assertEqual(size("active",.20,2,None),.20)
        self.assertEqual(size("active",.30,2,2.),.30)
        self.assertEqual(size("calm",.20,2,.8),.30)
        self.assertEqual(size("defensive",.30,2,3.),.15)
        self.assertEqual(size("active",.30,1,2.),.35)
        with self.assertRaises(ValueError):
            size("larger",.35,2,1.)

    def test_only_trend_uses_returns_before_signal(self):
        k=30*96
        data=np.ones((4,1,k+3))
        data[3,0,k-8*96:k]=np.exp(np.arange(8*96)*.001)
        t=(k+1)*STEP
        o=Order("BTCUSDT",t,1.,1000.,.20)
        def result(up):
            return list(adjusted({t:[o]},{t} if up else set(),"active",data,("BTC",),0))[0]
        before=result(True)
        self.assertAlmostEqual(before[2],.30)
        data[3,0,k:]=np.nan
        self.assertEqual(result(True),before)
        self.assertEqual(result(False),(o,None,.20))
