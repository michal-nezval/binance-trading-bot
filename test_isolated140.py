import unittest
import numpy as np
import isolated140 as i
import score140 as z


class IsolatedChecks(unittest.TestCase):
    def setUp(self):
        self.x=np.full((1440,8,8),100.)
        self.x[:,:,5]=5000.
        self.x[19,7,3]=98.

    def test_closed_and_eligible(self):
        self.assertIsNone(i.pick(self.x[:19]))
        self.assertEqual(i.pick(self.x[:20]),(20,7))
        i.verify(self.x,(20,7))
        self.x[19,4,3]=97
        self.assertEqual(i.pick(self.x),(20,4))
        self.x[5:20,4,5]=1000.
        self.assertEqual(i.pick(self.x),(20,7))
        self.x[:5,0,5]=0
        self.assertIsNone(i.pick(self.x))

    def test_shared_excluded_and_peer_median(self):
        self.x[19,:3,3]=99.
        self.assertIsNone(i.pick(self.x))
        self.x[19,:7,3]=99.5
        self.assertIsNone(i.pick(self.x))
        self.x[19,7,3]=97.5
        self.assertEqual(i.pick(self.x),(20,7))
        self.x[19,0,3]=97.5
        self.assertEqual(i.pick(self.x),(20,0))

    def test_clock(self):
        self.x[19,7,3]=100.
        self.x[1339,3,3]=96.
        self.assertIsNone(i.pick(self.x))
        self.x[1334,2,3]=96.
        self.assertEqual(i.pick(self.x),(1335,2))
        i.verify(self.x,(1335,2))

    def test_combined_never_waits_for_later_signal(self):
        self.assertEqual(i.calendar((20,7),(25,1)),dict(isolated=(20,7),btc=(20,0),shock=(25,1),either=(20,7)))
        self.assertEqual(i.calendar((25,7),(20,1))["either"],(20,1))
        self.assertEqual(i.calendar(None,None),{})

    def test_gate_requires_paired_gain(self):
        def stats(net):
            return {k:dict(net=net,halt="",residual=0) for k in ("standard","ex3")}
        items=dict(isolated=stats(1),either=stats(2),shock=stats(2))
        failures=z.assess({"combined":{"normal":items}},dict(vs_cash=dict(low=0)),29)
        self.assertIn("independent_days",failures)
        self.assertIn("vs_cash",failures)
        self.assertIn("combined/normal/standard/increment",failures)
