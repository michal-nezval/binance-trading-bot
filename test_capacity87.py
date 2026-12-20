import unittest
import numpy as np
from bound87 import gain,day_bounds,TICKETS,MIN
from sizing87 import budget
from opportunity88 import optimize


class Capacity(unittest.TestCase):
    def test_fill_fraction_and_skip_losses(self):
        response = gain(np.array([9.,15.,12.]),np.array([8.,1.,3.]),10.,np.array([5.,10.,20.,50.]),1.,1.)
        np.testing.assert_allclose(response,[2.5,5.,7.,11.])

    def test_no_exit_before_minute_stop_or_next_decision(self):
        def stream(times,prices):
            return np.array(times)*MIN,np.full(len(prices),1e6),np.array(prices)*1e6
        buys = stream([1,16],[10,10])
        sells = stream([2,3,15,18],[200,11,14,12])
        # Taking the 14 at minute 15 precludes joining the second proposal.
        values = day_bounds([0,15],[(buys,sells)]*2)
        np.testing.assert_allclose(values[0],.4*TICKETS)
        self.assertTrue(np.all(values[1]<values[0]))

    def test_zero_and_disjoint(self):
        empty = (np.array([]),)*3
        self.assertFalse(day_bounds([0],[(empty,empty)]).any())
        self.assertEqual(budget(9000,500),450)
        self.assertEqual(budget(12000,500),500)
        with self.assertRaises(ValueError):
            budget(10000,11000)

    def test_joint_asset_and_time(self):
        net = np.array([[[5.,3.],[4.,0.],[0.,-1.]],[[0.,0.],[0.,0.],[0.,0.]]])
        end = np.array([[[15,14],[30,-1],[-1,39]]]*2)
        values,trades = optimize(net,end)
        np.testing.assert_array_equal(values,[7,0])
        self.assertEqual([(i,a) for d,i,a,_,_ in trades],[(0,1),(1,0)])

    def test_brute_force(self):
        rng = np.random.default_rng(2026)
        n = 6
        net = rng.normal(size=(20,n,3))
        end = (15*np.arange(n))[None,:,None]+rng.integers(1,60,size=net.shape)
        def best(d,i):
            if i>=n:
                return 0
            return max(best(d,i+1),*(net[d,i,a]+best(d,end[d,i,a]//15+1) for a in range(net.shape[2])))
        value,_ = optimize(net,end)
        np.testing.assert_allclose(value,[best(d,0) for d in range(len(net))])
