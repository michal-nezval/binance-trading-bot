import unittest
import numpy as np
import shock153 as h
import audit153 as a


class Shock(unittest.TestCase):
    def test_exact_threshold_and_activity(self):
        close=np.full((7,8),100.)
        close[3,:4]=[97,98,98,98]
        active=np.ones_like(close,dtype=bool)
        self.assertEqual(h.triggers(close,active)[200],(20,0))
        active[0,1]=False
        self.assertNotIn(200,h.triggers(close,active))

    def test_before_shock_never_trades(self):
        scores=np.zeros((264,8))
        scores[0,2]=9.
        scores[1,3]=2.
        scores[20,5]=3.
        ev={200:(25,0)}
        a=h.signals("gated",scores,ev)
        self.assertEqual(np.nonzero(a)[0].tolist(),[1,20])
        self.assertFalse(h.signals("gated",scores,{}).any())
        self.assertEqual(np.nonzero(h.signals("once",scores,ev))[0].tolist(),[1])

    def test_future_shock_cannot_change_past(self):
        x=np.full((267,8),100.)
        active=np.ones_like(x,dtype=bool)
        x[7,1:5]=97
        y=x.copy()
        y[8:,:]=50
        for arm in h.ARMS:
            scores=np.full((264,8),.2)
            np.testing.assert_array_equal(h.signals(arm,scores,h.triggers(x,active))[:5],
                                          h.signals(arm,scores,h.triggers(y,active))[:5])

    def test_controls_match_sequential_rules(self):
        rng=np.random.default_rng(153)
        scores=rng.normal(size=(264,8))
        for events in ({},{175:(25,0),200:(30,5),225:(45,7),300:(1335,3)}):
            for arm in h.ARMS:
                out=h.signals(arm,scores,events)
                picks=[(h.CLOCK[i],out[i].argmax()) for i in np.flatnonzero(out.max(1)>0)]
                self.assertEqual(picks,list(a.proposals(arm,scores,events)))
