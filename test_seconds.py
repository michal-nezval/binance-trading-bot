import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from seconds import COUNT, decode, reconcile
    from second_replay import Trial, fill, simulate
    from exits import Order, MARKETS, Exit, fill as minute_fill


def candle(price=100.,qty=100.):
    return price,price,price,price,price*qty,price,qty,price*qty/2


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class SecondTests(unittest.TestCase):
    def setUp(self):
        self.order=Order("BTCUSDT",0,100.,5000.,.20)
        self.ticks=[candle()]*COUNT
        self.minutes=[candle(qty=6000.)]*301
        self.market=MARKETS[0]

    def test_alignment_and_no_double_count(self):
        raw=[[i*1000,100,100,100,100,100,i*1000+999,10000,1,50,5000] for i in range(COUNT)]
        ticks=decode(self.order,raw)
        reconcile(ticks,self.minutes)
        ticks[110]=candle(qty=99.)
        with self.assertRaises(ValueError):
            reconcile(ticks,self.minutes)
        raw[33][0]+=1
        with self.assertRaises(ValueError):
            decode(self.order,raw)

    def test_same_cash_and_exit_as_minute_model_in_flat_market(self):
        x,log=fill(self.ticks,self.minutes,Trial(60,60),2000.,self.market,False)
        y,details=minute_fill(self.minutes,2000.,5000.,Exit("time"),self.market)
        self.assertAlmostEqual(log[5],details[1])
        self.assertAlmostEqual(log[-1],details[3]-details[1])
        self.assertEqual(log[2],214*60)
        np.testing.assert_allclose(x[COUNT:],y[3:],atol=1e-8)

    def test_zero_seconds_and_partial_purchase(self):
        self.ticks[:20]=[candle(qty=0)]*20
        x,log=fill(self.ticks,self.minutes,Trial(11,10),2000.,self.market,False)
        self.assertEqual(log[:2],[20,20])
        self.assertAlmostEqual(log[4],2.)
        self.assertTrue(np.all(x[:20]==0))
        self.assertEqual(fill(self.ticks,self.minutes,Trial(10,10),2000.,self.market,False)[1][7],"skip")

    def test_no_trade_before_delay_or_after_stop(self):
        self.ticks[9]=candle(60.)
        self.ticks[11]=(100,100,90,90,10000,100,100,5000)
        self.ticks[12]=candle(80.)
        marks,log=fill(self.ticks,self.minutes,Trial(10,60),2000.,self.market,False)
        self.assertEqual(log[:3],[10,11,13])
        self.assertEqual(log[7],"stop")
        self.assertLess(log[-1],-56.)
        self.assertTrue(np.all(marks[:10]==0))
        self.assertTrue(np.all(marks[13:]==marks[-1]))

    def test_unavailable_sales_are_written_off(self):
        self.minutes[210:240]=[candle(qty=0)]*30
        stats,days,ledger=simulate([(0,[(self.order,self.minutes,self.ticks)])],
                                  {},Trial(10,60),self.market)
        self.assertAlmostEqual(stats[1],-.20)
        self.assertEqual(stats[4],1)
        self.assertGreater(ledger[0][-2],0)
        self.assertAlmostEqual(stats[5],1.)

    def test_invalid_window(self):
        for delay,length in [(120,61),(-1,30),(10,0)]:
            with self.assertRaises(ValueError):
                Trial(delay,length)

    def test_directional_cap_uses_only_same_side(self):
        trial=Trial(10,1,True)
        details=fill(self.ticks,self.minutes,trial,2000.,self.market,False)[1]
        self.assertAlmostEqual(details[4],1.)
        self.ticks[10]=(*self.ticks[10][:-1],0.)
        self.assertEqual(fill(self.ticks,self.minutes,trial,2000.,self.market,False)[1][7],"skip")

    def test_new_prices_after_buy_do_not_change_bought_amount(self):
        trial=Trial(40,10)
        x,a=fill(self.ticks,self.minutes,trial,2000.,self.market,False)
        self.ticks[50:]=[candle(85.)]*(COUNT-50)
        y,b=fill(self.ticks,self.minutes,trial,2000.,self.market,False)
        np.testing.assert_array_equal(x[:50],y[:50])
        self.assertEqual(a[3:6],b[3:6])
        self.assertNotEqual(a[7],b[7])
