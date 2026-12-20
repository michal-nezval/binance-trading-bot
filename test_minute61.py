import unittest
import numpy as np
from relative60 import discounts,scores,decisions,COST,ASSETS
from minute61 import signals,sell_time,CLOSE,LIMIT,execute,MinuteAccount
from intraday40 import execute as baseline


class Relative(unittest.TestCase):
    def setUp(self):
        self.c = np.tile([100.,1e6,1e6,100.],(2,1440,len(ASSETS),1))
        self.t = self.c.copy()

    def test_target_excluded_and_conversion_cancels(self):
        c,t = self.c[0,:1],self.t[0,:1]
        c[...,3] *= 1.01
        c[0,0,3] *= .99
        gap = discounts(c,t)
        self.assertAlmostEqual(gap[0,0],-10000*np.log(.99))
        np.testing.assert_allclose(gap[0,1:],0.,atol=1e-9)
        np.testing.assert_allclose(discounts(t,c),-gap,atol=1e-9)
        self.assertEqual(scores(np.array([COST,np.nan])).sum(),0.)

    def test_missing_and_stale_price(self):
        c,t = self.c[0,:1],self.t[0,:1]
        t[:,5:,1:3] = 0.
        self.assertTrue(np.isfinite(discounts(c,t)[0,0]))
        self.assertTrue(np.isnan(discounts(c,t)[0,-1]))
        c[:,4,1:3] = 0.
        self.assertTrue(np.isnan(discounts(c,t)).all())

    def test_midnight_and_lookahead(self):
        prev = (self.c[0,0].copy(),self.t[0,0].copy())
        self.c[0,-1,0,3] = 91.
        before = signals(prev,self.c,self.t)
        self.assertGreater(before[1,0,0],COST)
        self.assertEqual(before.shape,(2,LIMIT,len(ASSETS)))
        self.c[1,15:,0,3] = 90.
        after = signals(prev,self.c,self.t)
        np.testing.assert_array_equal(before[1,:16],after[1,:16])
        self.assertNotEqual(before[1,16,0],after[1,16,0])
        np.testing.assert_array_equal(decisions(prev,self.c,self.t),after[:,::15])

    def test_minute_parity(self):
        day = self.c[0]
        day[:,0,3] += np.random.default_rng(61).normal(0,1.5,len(day))
        for scenario in ("normal","late","thin"):
            for i in range(94):
                self.assertEqual(execute(day,0,i*15,125.,scenario),baseline(day,0,i,125.,scenario,True))

    def test_short_final_interval(self):
        close = self.c[0,:,0,3]
        close[[1380,1395,1409]] = [102.,101.,100.]
        self.assertEqual(sell_time(close,1366,100.),(CLOSE,"close"))
        close[1409] = 96.
        self.assertEqual(sell_time(close,1366,100.),(CLOSE,"risk"))

    def test_new_entry_after_last_fill_only(self):
        self.c[0,14,0,3] = 95.
        a = MinuteAccount("USDC","normal")
        a.day(0,[(0,0,1.),(16,0,1.),(17,0,1.)],self.c[0])
        self.assertEqual(len(a.trades),2)
        self.assertEqual(a.trades[1][2][-5:],"00:17")


if __name__=="__main__":
    unittest.main()
