import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from early import DAY, STEP, MINUTE, START, ORIGIN, EARLY, minutes, entries, combine
    from exits import Order, Exit, Market, fill


@unittest.skipIf(np is None,"Historical replay uses NumPy")
class HistoricalTests(unittest.TestCase):
    def setUp(self):
        self.order=Order("BTCUSDT",START+DAY-5*STEP,100,2000,.2)

    def candle(self,i):
        t=self.order.time+i*MINUTE
        return [t,100,100,100,100,2000,t+MINUTE-1,200000,1,1000,100000]

    def test_partial_or_missing_minute_cannot_fill(self):
        bad=self.candle(1)
        bad[6]-=1
        bars,gaps=minutes(self.order,[self.candle(0),bad,self.candle(3)])
        self.assertEqual(gaps[:2],[self.order.time+i*MINUTE for i in (1,2)])
        self.assertEqual(bars[1][6],0)
        self.assertEqual(fill(bars,2000,2000,Exit("time"),Market("normal"))[1][5],"skip")

    def test_loss_of_liquidity_after_entry_keeps_the_loss(self):
        bars,gaps=minutes(self.order,[self.candle(i) for i in range(30)])
        marks,log=fill(bars,2000,2000,Exit("time"),Market("normal"))
        self.assertEqual(len(gaps),31)
        self.assertEqual(log[-1],log[0])
        self.assertAlmostEqual(marks[-1],-2000)

    def test_leader_batch_has_no_access_to_later_prices(self):
        k=(START-ORIGIN)//STEP
        a=np.full((6,len(EARLY),k+96),100.)
        a[4]=100000.
        a[5]=50000.
        a[:4,0,k-96:]=115
        a[:4,1,k-96:]=120
        def morning():
            return entries(a,EARLY,a[3,0],ORIGIN,START,START+DAY)[2][START]
        original=morning()
        self.assertEqual([o.pair for o in original],["ETHUSDT","BTCUSDT"])
        a[:4,:,k+2:]*=.5
        a[4:,:,k+2:]*=10
        self.assertEqual(original,morning())

    def test_unfilled_momentum_cannot_be_replaced_in_hindsight(self):
        rev=[(self.order.time,[(self.order,[])])]
        self.assertFalse(combine(rev,[],{START//DAY}))

    def test_paired_rates_use_the_actual_window(self):
        from exit_sensitivity import resample,sensitivity
        idx=resample(24,count=25)
        day="2020-12-31"
        result=sensitivity({day:0.},{day:.21},idx,start="2019-01",end="2021-01",days=731)
        self.assertAlmostEqual(result[0],1.21**(365.2425/731)-1)
        self.assertAlmostEqual(result[3],0.)
        with self.assertRaises(ValueError):
            sensitivity({day:0.},{day:.21},idx)


if __name__=="__main__":
    unittest.main()
