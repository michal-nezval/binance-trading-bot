import unittest
import numpy as np
from timing70 import advantage
from replay70 import action,Portfolio,LAST,ASSETS,DATES
from limit71 import bid,execute,rates,MIN
from tape71 import compact
from confirm72 import barrier,purchase


def stream(ts,qty,px):
    p = np.array(px,dtype=float)
    q = np.array(qty,dtype=float)
    return np.array(ts,dtype=float),q,q*p,p


class TimingTests(unittest.TestCase):
    def test_midnight_cut(self):
        y = np.array([[[1.,5.],[3.,1.]],[[900.,1.],[2.,-3.]]])
        delta = advantage(y)
        np.testing.assert_array_equal(delta[0],[[-2.,4.],[3.,1.]])
        np.testing.assert_array_equal(y[0],[[1.,5.],[3.,1.]])

    def test_boundary_and_ties(self):
        self.assertEqual(action("choose",0,1),"delay")
        self.assertEqual(action("recheck",0,1),"skip")
        self.assertEqual(action("later",3,LAST-1),"expire")
        self.assertEqual(action("choose",.1,LAST-1),"buy")
        with self.assertRaises(ValueError):
            action("choose",np.nan,2)

    def test_delay_uses_slot_even_when_missed(self):
        shape = (LAST,len(ASSETS))
        p = np.zeros(shape)
        p[0,0],p[1,1] = 2.,3.
        data = np.full((1440,len(ASSETS),4),100.)
        data[16,0,1] = 0.
        account = Portfolio("USDC","normal","later")
        account.step(int(DATES[0]),p,np.zeros_like(p),data)
        self.assertEqual((len(account.log),account.missed,len(account.trades)),(1,1,0))
        account = Portfolio("USDC","normal","recheck")
        delta = np.zeros_like(p)
        delta[1,1] = 1.
        account.step(int(DATES[0]),p,delta,data)
        self.assertEqual((len(account.log),account.missed,account.trades[0][5]),(2,0,ASSETS[1]))


class PriceTests(unittest.TestCase):
    def setUp(self):
        self.raw = np.full((1440,8),100.)
        self.raw[[14,29],3] = [102.,101.]

    def test_strict_touch_cap_and_expiry(self):
        t = [MIN-1,MIN,MIN+1,2*MIN,3*MIN]
        x = stream(t,[100]*5,[98,100,99,97,96])
        curve,start,end = bid(x,1,3,100.,150.,.01,1.)
        np.testing.assert_array_equal(curve,[1,1.5])
        self.assertEqual((start,end),(MIN+1,2*MIN))
        self.assertIsNone(bid(x,1,2,99.,150.,.01,1.))

    def test_delayed_first_fill_and_mark(self):
        sell = stream([13*MIN,14*MIN,15*MIN,46*MIN],[30,40,50,100],[99,99,99,100])
        info = 100.,self.raw,(stream([],[],[]),sell)
        result,details = execute(info,0,125,"normal","limit")
        self.assertEqual(result[:3],(13,46,"decline"))
        self.assertAlmostEqual(result[4],.7)
        self.assertAlmostEqual(details[1],99.7)
        _,_,buy,s = rates("normal")
        self.assertAlmostEqual(result[8][0],.3*(100*s-99.7*buy))
        self.assertAlmostEqual(result[7],.7*(100*s-99.7*buy))
        self.assertEqual(len(result[8]),34)

    def test_compaction_preserves_elapsed_sell_capacity(self):
        x = np.array([[99,1.,99.,1000.,0.],[99,200.,19800.,16*MIN,1.],
                      [99,200.,19800.,18*MIN,1.],[99,1.,99.,23*MIN,1.]])
        buys,sells = compact(x,[0],100.,self.raw)
        self.assertEqual(len(buys[0]),1)
        np.testing.assert_array_equal(sells[0][:2],[16*MIN,18*MIN])

    def test_confirmation_does_not_buy_past_move(self):
        self.raw[0,3] = 100.5
        self.raw[1,3] = 95.
        buys = stream([MIN,2*MIN],[100,100],[95,101])
        sells = stream([46*MIN],[200],[101])
        side,when,r = purchase((100.,self.raw,(buys,sells)),0,125,"normal")
        self.assertEqual((side,when,r[0]),("up",1,2))
        self.assertAlmostEqual(r[3]/r[4],101*rates("normal")[2])

    def test_first_crossing_and_empty_bars(self):
        self.raw[0,3],self.raw[1,3] = 99.,101.
        self.assertEqual(barrier(100.,self.raw,0,1),("down",1))
        self.raw[0,6] = 0.
        self.assertEqual(barrier(100.,self.raw,0,1),("up",2))
        self.raw[1,6] = 0.
        self.raw[13,3] = 102.
        self.assertEqual(barrier(100.,self.raw,0,3),("none",None))
        self.assertEqual(barrier(100.,self.raw,0,1),("none",None))
        self.raw[12,3] = 102.
        self.assertEqual(barrier(100.,self.raw,0,1),("up",13))
        self.raw[11,3] = 101.
        self.assertEqual(barrier(100.,self.raw,0,3),("none",None))
        self.raw[10,3] = 101.
        self.assertEqual(barrier(100.,self.raw,0,3),("up",11))
