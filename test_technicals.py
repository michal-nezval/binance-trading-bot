import unittest
from technicals import ema, rsi, snapshot

try:
    import numpy as np
except ImportError:
    np=None


class IndicatorTests(unittest.TestCase):
    def test_scaled_slots_maintain_cash_reserve_and_turnover_cap(self):
        from technicals import rsi_weight, guarded_budget
        self.assertEqual(rsi_weight(30,False,1),.10)
        self.assertEqual(rsi_weight(29,False,1),.35)
        self.assertEqual(rsi_weight(50,True,1),.10)
        self.assertEqual(rsi_weight(51,True,1),.20)
        for count in range(1,9):
            self.assertLessEqual(count*rsi_weight(25,False,count),.60+1e-10)
        self.assertEqual(guarded_budget(10000,.35,9492,1.0015),2000)
        self.assertEqual(guarded_budget(10000,.35,15000,1),2500)
        self.assertEqual(guarded_budget(10000,.35,25000,1),3500)
        with self.assertRaises(ValueError):
            rsi_weight(float("nan"),False,1)
    def test_seed_and_wilder(self):
        self.assertEqual(ema([1,2,3,7],3),[2.,4.5])
        self.assertAlmostEqual(rsi([2,4,3,2],2),40.)
        self.assertEqual(rsi(range(30)),100.)
        self.assertEqual(rsi(range(30,0,-1)),0.)
        self.assertEqual(rsi([1]*30),50.)

    def test_alignment_and_bands(self):
        row=snapshot(range(1,241))
        self.assertAlmostEqual(row.ema20,230.5)
        self.assertAlmostEqual(row.ema50,215.5)
        self.assertAlmostEqual(row.macd,7.)
        self.assertAlmostEqual(row.signal,7.)
        self.assertAlmostEqual(row.lower,230.5-2*(399/12)**.5)
        self.assertTrue(row.accept("rsi",True))
        self.assertFalse(row.accept("rsi",False))
        self.assertEqual(snapshot([1e9,*range(1,241)]),row)
        with self.assertRaises(ValueError):
            snapshot([1]*239+[float("nan")])

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_future_and_waiting_candle_are_excluded(self):
        from technical_test import signal, ORIGIN, STEP
        from exits import Order
        data=np.ones((6,1,250))
        o=Order("BTCUSDT",ORIGIN+241*STEP,100.,1000.,.2)
        row=signal(data,o,("BTC",))
        data[3,0,240:]=100
        self.assertEqual(signal(data,o,("BTC",)),row)
        data[3,0,239]=.5
        self.assertTrue(signal(data,o,("BTC",)).accept("bands",False))
        data[3,0,238]=np.nan
        self.assertIsNone(signal(data,o,("BTC",)))

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_monthly_ranking_no_future_or_incomplete_days(self):
        from universe import windows, ORIGIN, STEP, DAY
        a=np.ones((6,2,62*96))
        a[4,1,:31*96]=2
        a[4,1,3*96]=np.nan
        def ranking():
            return next(windows(a,("BTC","ETH"),ORIGIN,"2022-01","2022-02"))
        start,_,k,_,scores,n=ranking()
        self.assertEqual(start,ORIGIN+31*DAY)
        self.assertEqual(n,29)
        self.assertEqual(scores,[("ETH",192.),("BTC",96.)])
        a[4,0,k:]=10000
        self.assertEqual(scores,ranking()[4])
