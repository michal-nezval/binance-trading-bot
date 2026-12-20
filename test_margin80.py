import unittest
import numpy as np
from margin80 import reserve
from prints81 import compress,execute,MIN,rates
from analog82 import nearest,accept
from replay82 import groups,DATES


class Research(unittest.TestCase):
    def test_strict_reserve_without_fallback(self):
        rank = np.array([[[5.,4.],[4.,5.],[0.,0.]]])
        net = np.array([[[30.,90.],[15.,31.],[80.,80.]]])
        np.testing.assert_array_equal(reserve(rank,net,30.),[[[0,0],[0,5],[0,0]]])

    def test_order_side_and_chronology(self):
        x = np.array([[10,100,1000,0,1],[10,100,1000,MIN,0],[10,100,1000,MIN+1,0],
                      [15,500,7500,2*MIN,0],[9,200,1800,3*MIN,1],[9,200,1800,4*MIN,1]],float)
        buys,sells = compress(x,[0])
        np.testing.assert_array_equal(buys[0],[MIN,MIN+1])
        np.testing.assert_array_equal(sells[0],[3*MIN,4*MIN])
        close = np.full(1440,10.)
        close[1] = 9.
        trade,detail = execute((close,(buys,sells)),0,125,"normal")
        self.assertEqual(trade[:3],(1,3,"risk"))
        self.assertAlmostEqual(trade[3],20*rates("normal")[2])
        self.assertAlmostEqual(trade[4],2)
        self.assertEqual(detail[1:],(MIN,MIN+1,3,3*MIN,3*MIN))
        self.assertIsNone(execute((close,(buys,sells)),0,125,"late"))

    def test_one_vote_per_date_even_for_repeated_signals(self):
        h = np.array([[[0.],[0.01]],[[1.],[2.]],[[4.],[3.]]])
        d,i,dist = next(nearest(h,np.array([[0.]]),2))
        np.testing.assert_array_equal(d,[0,1])
        np.testing.assert_array_equal(i,[0,0])
        self.assertGreater(dist[1],dist[0])

    def test_scale_and_constant_feature(self):
        h = np.array([[[1.,5.,1.]],[[3.,8.,1.]],[[4.,3.,1.]]])
        x = np.array([[1.,7.,1.]])
        for u,v in zip(next(nearest(h,x,2)),next(nearest(h*[1,100,1],x*[1,100,1],2))):
            np.testing.assert_allclose(u,v)
        with self.assertRaises(ValueError):
            next(nearest(h,x,4))

    def test_needs_both_payoff_and_more_big_wins(self):
        self.assertFalse(accept(np.array([550,-400]),np.array([2,0])))
        self.assertFalse(accept(np.array([310,-250,-90]),np.array([2,1,1])))
        self.assertTrue(accept(np.array([310,-250,90]),np.array([2,1,1])))

    def test_random_controls_match_proposal_counts_per_quarter(self):
        scores = np.zeros((len(DATES),2,1))
        scores[[0,1,-1],0,0] = 1.
        mask = scores>0
        mask[0] = False
        self.assertEqual([(len(i),n) for i,n in groups(scores,mask)],[(2,1),(1,1)])
