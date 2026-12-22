import unittest
import numpy as np
import wave138 as w


def panel():
    x=np.ones((1440,8,8))
    x[:,:,3]=100.
    x[:,:,4]=100.
    x[:,:,5]=10000.
    x[19:,2,3]=104.
    x[19:,2,5]=10400.
    return x


class WaveTests(unittest.TestCase):
    def test_first_signal(self):
        x=panel()
        self.assertIsNone(w.impulse(x[:19]))
        self.assertEqual(w.impulse(x[:20]),(20,2))
        x[24,3,3]=120.
        self.assertEqual(w.impulse(x),(20,2))
        x[:5,0,5]=0
        self.assertIsNone(w.impulse(x[:20]))

    def test_broad_rise_rejected(self):
        x=panel()
        x[19,:,3]=103.
        x[19,2,3]=104.
        self.assertIsNone(w.impulse(x[:20]))
        x[19,2,3]=106.
        x[:20,2,5]=0
        self.assertIsNone(w.impulse(x[:20]))

    def test_reclaim_uses_previous_pullback(self):
        x=panel()
        x[24,2,3]=101.
        self.assertEqual(w.follow(x[:24],20,2),(None,None))
        self.assertEqual(w.follow(x[:25],20,2),(25,None))
        self.assertEqual(w.follow(x[:30],20,2),(25,30))
        x[29,2,3]=99.
        self.assertEqual(w.follow(x,20,2),(25,None))

    def test_expiry_and_invalidation(self):
        x=panel()
        x[79,2,3]=101.
        self.assertEqual(w.follow(x,20,2),(80,None))
        x[24,2,3]=100.
        self.assertEqual(w.follow(x,20,2),(None,None))

    def test_priority(self):
        self.assertEqual(w.combine((60,1),(60,3)),(60,3))
        self.assertEqual(w.combine((40,1),(60,3)),(40,1))
        self.assertEqual(w.combine(None,(60,3)),(60,3))
        self.assertIsNone(w.combine(None,None))
