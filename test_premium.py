import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Order
    from daily_policy import EVENING
    from market import STEP
    from premium_combined import combine,paired
    from premium_data import decode
    from premium_signal import spread,first,normalize


@unittest.skipIf(np is None,"Offline premium research requires NumPy")
class PremiumTests(unittest.TestCase):
    def test_signed_series_and_missing_candles(self):
        line=f"0,-.01,.02,-.04,-.03,0,{STEP-1}\n".encode()
        raw=b"open_time,open,high,low,close,volume,close_time\n"+line
        series=decode(raw,0,2*STEP)
        self.assertAlmostEqual(series[3,0],-.03)
        self.assertTrue(np.isnan(series[:,1]).all())
        with self.assertRaises(ValueError):
            decode(raw+line,0,2*STEP)
        with self.assertRaises(ValueError):
            decode(line.replace(b"-.04",b"-.02"),0,STEP)

    def test_incomplete_rolling_windows_are_unavailable(self):
        a=np.full((5,12),.0001)
        a[1]=-.0004
        a[0,4]=np.nan
        diff=spread(a)
        self.assertTrue(np.isnan(diff[:,4:8]).all())
        self.assertAlmostEqual(diff[0,8],-5)
        self.assertEqual(diff[1,8],0.)

    def test_first_signal_cannot_see_later_score(self):
        a=np.zeros((4,92))
        a[3,1]=6.
        a[2,2]=100.
        self.assertEqual(first(a,"premium",5),(0,3))
        a[1,1]=np.nan
        self.assertEqual(first(a,"premium",5),(1,2))
        a[:,91]=[-6,-7,-8,-9]
        self.assertEqual(first(a,"discount",5),(90,3))

    def test_recovery_requires_an_upward_crossing(self):
        a=np.zeros((4,92))
        a[0,1:4]=[-7.,-6.,-5.]
        self.assertEqual(first(a,"recovery",5),(3,0))
        a[1,3]=np.nan
        self.assertIsNone(first(a,"recovery",5))

    def test_prior_scale_has_no_intraday_lookahead(self):
        history=np.tile(np.arange(30*96,dtype=float),(4,1))
        scores=np.ones((4,92))
        before=normalize(history,scores)
        scores[:,2:]=1e6
        np.testing.assert_array_equal(normalize(history,scores)[:,:2],before[:,:2])
        history[0,:4*96]=np.nan
        self.assertIsNone(normalize(history,scores))
        self.assertIsNone(normalize(np.ones_like(history),scores))

    def test_priority_and_evening_cutoff(self):
        fallback=Order("XRPUSDT",EVENING+STEP,1,100,.025)
        signal=Order("SOLUSDT",EVENING+STEP,10,100,.025)
        late=Order("ETHUSDT",EVENING+2*STEP,100,100,.025)
        self.assertEqual(combine({},[fallback],[signal])[0][0][1],[signal])
        self.assertEqual(combine({},[fallback],[late])[0][0][1],[fallback])
        base={fallback.time:[fallback]}
        self.assertEqual(combine(base,[fallback],[signal]),[[(fallback.time,[fallback],None)]])

    def test_paired_uses_same_dates_and_both_entries(self):
        before=[("d","base",.05,1)]
        after=[("d","premium",-.05,1),*before,("a","base",.2,1),("b","base",.1,1),("c","base",.3,1)]
        ratio,ex3=paired(before,after)
        self.assertAlmostEqual(ratio,1.2*1.1*1.3*.95-1)
        self.assertAlmostEqual(ex3,-.05)
