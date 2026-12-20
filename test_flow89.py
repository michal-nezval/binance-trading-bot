import unittest
from unittest.mock import patch
import numpy as np
from flow89 import trajectory,EXTRA
from train89 import choose,labels,dollars,cutoff,DAY
from replay89 import Portfolio
from explain90 import split,flips


class FlowTests(unittest.TestCase):
    def test_strictly_prior(self):
        x = np.ones((100,8,8))
        y = x.copy()
        y[59,0,3] = 2.
        actual = trajectory(x,y,np.array([60]))
        y[60:] = 300.
        np.testing.assert_array_equal(actual,trajectory(x,y,np.array([60])))
        self.assertAlmostEqual(actual[0,0,EXTRA.index("usdt_return_1")],np.log(2.))
        self.assertAlmostEqual(actual[0,0,EXTRA.index("relative_basis")],-np.log(2.))
        with self.assertRaises(ValueError):
            trajectory(x,y,np.array([59]))

    def test_missed_fills(self):
        x = np.ones((60,8,8))
        x[:,:,4:] = 0.
        values = trajectory(x,x,np.array([60]))
        self.assertTrue(np.all(values==0))

    def test_known_sizes_and_spillover(self):
        y = np.array([[1.25,8.75],[0.,0.],[-1.,4.]])
        risk = np.array([.003,.01,.05])
        np.testing.assert_allclose(dollars(labels(y,risk),risk),y)
        p = np.zeros((3,8,2))
        p[:,0] = y
        p[0,1] = [3.,3.]
        p[1,1] = [-1.,0.]
        gains,budgets = choose(p)
        np.testing.assert_array_equal(budgets.sum(1),[1000,0,1000])
        np.testing.assert_array_equal(gains.sum(1),[8.75,0,4])
        gain,small = choose(p,True)
        np.testing.assert_array_equal(small.sum(1),[125,0,0])
        np.testing.assert_array_equal(gain.sum(1),[3,0,0])

    def test_quarter_embargo(self):
        t = np.arange(330,dtype=np.int64)*DAY
        self.assertEqual(cutoff(t,300*DAY),299)
        with self.assertRaises(ValueError):
            cutoff(t[::2],300*DAY)

    def test_risk_guard_and_overlap(self):
        x = np.zeros((2,94,8,2))
        x[:,0:3,2,1] = 1.
        p = choose(x)
        def fake(day,a,i,budget,s):
            return 15*i+1,15*i+15,"risk",budget,1.,0.,budget-250.,-250.,[-250.]
        with patch("replay89.execute",side_effect=fake):
            one = Portfolio("normal")
            one.day(0,None,p)
            one.day(1,None,p)
            self.assertTrue(one.halt)
            self.assertEqual(len(one.orders),1)
            two = Portfolio("normal",protected=False)
            two.day(0,None,p)
            self.assertEqual(len(two.orders),2)
            self.assertEqual(two.orders[-1][9],975.)

    def test_decompose_exit_effect(self):
        small = (1,45,"decline",125.,1.,0,0,1.)
        big = (1,46,"decline",1000.,8.,0,0,-2.)
        self.assertEqual(split(small,big),(7.,-10.))
        self.assertEqual(flips(np.array([-1.,1.,0.]),np.array([2.,-3.,0.])),[1,1])
