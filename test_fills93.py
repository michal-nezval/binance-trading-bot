import unittest
import numpy as np

import fills93 as f
from liquidity93 import capacity


def market(*trades,risk=None):
    rows=[[p,q,p*q,t*f.MINUTE,side] for t,p,q,side in trades]
    close=np.full(1440,100.)
    if risk is not None:
        close[risk]=97
    return f.Market(np.array(rows,dtype=float).reshape(-1,5),close)


class Execution(unittest.TestCase):
    def test_capacity_from_minutes_equals_chronological_spend(self):
        x=market((0,100,10,0),(1,100,20,1),(1,100,30,0),(1,90,10,0),
                 (3,200,30,0),(6,100,500,0),(1408,100,5,0))
        q=np.zeros((1,1440))
        q[0,[0,1,3,6,1408]]=[1000,3900,6000,50000,500]
        for scenario in f.PLAN["scenarios"]:
            np.testing.assert_allclose(capacity(q,scenario)[0],x.entries(scenario).paid)

    def test_equal_times_and_exact_end(self):
        x=f.Ladder(np.array([1,1,2,3]),np.array([.1,.2,.3,.4]),np.array([5,15,20,40]))
        result=x.take(0,1,np.array([0.,.003,.004,.01,.025]),.01)
        np.testing.assert_array_equal(result.last_us,[-1,1,2,3,3])
        np.testing.assert_allclose(result.got,[0,.2,.2+.2/3,.8,.8])
        np.testing.assert_allclose(result.used,[0,.003,.004,.01,.01])

    def test_delayed_partial_order_and_wait(self):
        x=market((0,100,1000,0),(1,100,50,0),(2,100,100,0),(3,100,25,0),
                 (5,100,100,1),(6,100,10,1),(7,101,100,1),(11,99,100,1))
        y=x.alternatives()
        _,_,buy,sell=f.rates("normal")
        self.assertAlmostEqual(y.entry.paid[0],50*buy)
        self.assertAlmostEqual(y.entry.qty[0],.5)
        self.assertAlmostEqual(y.net[0,0],(10+40.4)*sell-50*buy)
        self.assertAlmostEqual(y.sell_advantage()[0,0],.9*sell)
        self.assertEqual(y.sale.last_us[0,0],7*f.MINUTE)
        self.assertTrue(np.isnan(y.sell_advantage()[1]).all())
        self.assertAlmostEqual(x.entries("late").qty[0],.25)
        self.assertAlmostEqual(x.entries("thin").qty[0],.25)
        self.assertAlmostEqual(x.entries("normal",10).paid[0],10)

    def test_limit_cap_and_no_lookahead_before_exit(self):
        x=market((1,100,200,0),(6,100,200,1),(11,160,200,1))
        y=x.alternatives()
        _,_,buy,sell=f.rates("normal")
        self.assertAlmostEqual(y.entry.paid[0],125)
        self.assertAlmostEqual(y.net[0,0],125*(sell/buy-1))
        self.assertLess(y.sell_advantage()[0,0],0)
        self.assertTrue(np.isnan(y.net[1:,0]).all())
        self.assertTrue(np.isnan(market().alternatives().net).all())

    def test_minute_stop_preempts_wait(self):
        x=market((1,100,100,0),(6,100,100,1),(8,97,100,1),(11,130,100,1),risk=6)
        y=x.alternatives()
        self.assertEqual(y.entry.deadline[0],7)
        self.assertEqual(y.decision[0,0],5)
        self.assertTrue((y.decision[0,1:]==7).all())
        self.assertAlmostEqual(y.sell_advantage()[0,0],3*f.rates("normal")[3])
        self.assertTrue(np.isnan(y.sell_advantage()[0,1:]).all())
        self.assertEqual(y.sale.last_us[0,1],8*f.MINUTE)

    def test_residual_has_no_terminal_credit(self):
        x=market((1406,100,100,0),(1410,100,200,1),(1439,100,20,1))
        y=x.alternatives()
        self.assertEqual(y.decision[-1,-1],1410)
        self.assertAlmostEqual(y.left[-1,-1],.8)
        self.assertAlmostEqual(y.net[-1,-1],20*f.rates("normal")[3]-y.entry.paid[-1])
        self.assertTrue(np.isnan(y.sell_advantage()[-1]).all())

    def test_bad_tape(self):
        for rows in [((1440,100,1,1),),((5,100,1,1),(4,100,1,0)),((0,100,1,2),)]:
            with self.assertRaises(ValueError):
                market(*rows)
