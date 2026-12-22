import unittest
import numpy as np
import guard152 as g
import score152 as z


class Guard(unittest.TestCase):
    def test_unequal_activity_and_best_day(self):
        scores=np.zeros((4,4,8))
        scores[0,:,1]=1.
        scores[1,2,2]=3.
        scores[3,1,1]=4.
        info=g.guard(scores,np.zeros_like(scores))
        self.assertEqual((info["count"],info["active"]),(6,3))
        self.assertAlmostEqual(info["bias"],8/3)
        self.assertEqual(info["penalty"],3.5)

    def test_insufficient_evidence(self):
        for n in (0,1,2):
            x=np.zeros((3,4,8))
            x[:n]=1
            fee=g.guard(x,x)["penalty"]
            self.assertIsNone(fee)
            self.assertFalse(g.apply(x,fee).any())

    def test_no_boost_for_optimistic_outcomes(self):
        scores=np.ones((5,1,8))
        scores[:,:,6]=2.
        realized=scores+10
        fee=g.guard(scores,realized)["penalty"]
        self.assertEqual(fee,0.)
        np.testing.assert_array_equal(g.apply(scores,fee),scores)

    def test_tied_score_and_strict_boundary(self):
        x=np.ones((1,1,8))
        self.assertEqual(g.maxima(x)[2].tolist(),[0])
        self.assertFalse((g.apply(x,1)>0).any())
        with self.assertRaises(ValueError):
            g.apply(x,-1.)

    def test_matched_peers_and_miss(self):
        scores=np.zeros((30,2,8))
        scores[0,:,1]=1.
        paid=np.full_like(scores,100.)
        paid[0,0,1]=500
        paid[0,1,1]=0
        y=paid*.01
        y[0,0,1]=10.
        stats=z.peers(scores,g.apply(scores,2.),y,paid)
        self.assertAlmostEqual(stats["all"]["selected_bp"],200.)
        self.assertAlmostEqual(stats["all"]["peer_bp"],100.)
        self.assertEqual(stats["misses"],1)
        self.assertIsNone(stats["surviving"]["selected"])
