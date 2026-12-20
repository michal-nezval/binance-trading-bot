import itertools
import unittest
import numpy as np
from ceiling77 import schedule,upper,forward,TICKET
from wide78 import marginal,joint
from stop79 import exit_at,execute


class CeilingTests(unittest.TestCase):
    def test_conflict_requires_strictly_earlier_sale(self):
        chosen,net = schedule([0,15,30],[15,29,60],[1.,2.,3.])
        self.assertEqual(chosen,[1,2])
        self.assertEqual(net,5.)
        self.assertEqual(schedule([],[],[]),([],0.))

    def test_small_optima_against_exhaustive_search(self):
        rng = np.random.default_rng(77)
        for n in range(1,8):
            starts = [15*i for i in range(n)]
            lows = rng.uniform(90,110,n)
            highs = rng.uniform(90,110,(n,1440))
            first = [x+16 for x in starts]
            ends = [x+int(rng.integers(16,60)) for x in starts]
            outcomes = rng.normal(size=n)
            fixed,limit = 0.,0.
            for count in range(1,n+1):
                for subset in itertools.combinations(range(n),count):
                    stop = [starts[k] for k in subset[1:]]+[1440]
                    if all(ends[k]<s for k,s in zip(subset,stop)):
                        fixed = max(fixed,sum(outcomes[k] for k in subset))
                    if all(first[k]<s for k,s in zip(subset,stop)):
                        value = sum(TICKET*(highs[k,first[k]:s].max()*.997/lows[k]-1)
                                    for k,s in zip(subset,stop))
                        limit = max(limit,value)
            self.assertAlmostEqual(fixed,schedule(starts,ends,outcomes)[1])
            self.assertAlmostEqual(limit,upper(starts,lows,first,highs,.997))
            self.assertAlmostEqual(limit,forward(starts,lows,first,highs,.997))

    def test_unsold_and_empty_prices(self):
        high = np.full((1,1440),500.)
        high[0,16:] = 99.
        self.assertEqual(upper([0],[100.],[16],high,1.),0.)
        self.assertEqual(upper([0],[0.],[16],high,1.),0.)


class ValueTests(unittest.TestCase):
    def test_positive_trade_prevents_larger_win(self):
        net = np.array([[[1.,0.],[5.,2.],[2.,-3.]]])
        last = np.array([[[15,-1],[29,29],[46,46]]])
        p = np.ones_like(net)
        a,f = marginal(net,last,p)
        np.testing.assert_array_equal(f,[[3.,7.,2.,0.]])
        np.testing.assert_array_equal(a,[[[-4.,0.],[5.,2.],[2.,-3.]]])

    def test_empty_baseline_and_no_cross_day(self):
        net = np.array([[[4.],[-5.]],[[150.],[4.]]])
        last = np.array([[[1439],[1439]],[[1439],[1439]]])
        a,f = marginal(net,last,np.zeros_like(net))
        np.testing.assert_array_equal(net,a)
        np.testing.assert_array_equal(f,0.)
        p = np.ones_like(net)
        self.assertEqual(marginal(net,last,p)[0][0,0,0],9.)
        with self.assertRaises(ValueError):
            marginal(net,last*0,p)

    def test_joint_requires_both_positive(self):
        np.testing.assert_array_equal(joint(np.array([-1,1,1,0,3]),np.array([5,-1,0,2,4])),[0,0,0,0,4])


class RiskTests(unittest.TestCase):
    def test_waits_until_minute_closes_and_preserves_latency(self):
        day = np.full((1440,1,4),100.)
        day[:,:,1:3] = 25000.
        day[1,0,3] = 96.
        day[3,0,0] = 92.
        r = execute(day,0,0,125,"normal")
        self.assertEqual(r[:3],(1,3,"risk"))
        self.assertAlmostEqual(r[6],r[4]*92.)
        self.assertEqual(len(r[8]),3)

    def test_ignores_pre_entry_drops(self):
        close = np.full(1440,101.)
        close[:3] = 90.
        close[[14,29,44]] = [104.,103.,102.]
        self.assertEqual(exit_at(close,0,3,100.),(45,"decline"))
        close[44] = 97.
        self.assertEqual(exit_at(close,0,3,100.),(45,"risk"))
