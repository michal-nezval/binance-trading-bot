import unittest
import numpy as np
import peer155 as p
import audit155 as a


class Peer(unittest.TestCase):
    def setup_bars(self):
        day=np.full((289,8,3),100.)
        day[:,:,2]=50000
        day[12:,1,1]=102.
        day[13:,0,1]=100.5
        return day,{0:(1,.9,0.,1.,.004,640)}

    def test_midnight_and_confirmation_clock(self):
        day,pairs=self.setup_bars()
        self.assertIsNone(p.detect(day[:13],pairs))
        self.assertEqual(p.detect(day[:14],pairs)[:3],(65,0,1))
        self.assertEqual(p.detect(day[:14],pairs),p.detect(day,pairs))
        self.assertEqual(p.detect(day,pairs,70),p.detect(day,pairs))
        self.assertIsNone(p.detect(day,pairs,65))

    def test_ignore_inactive_boundaries(self):
        day,pairs=self.setup_bars()
        day[0,0,2]=0
        self.assertIsNone(p.detect(day,pairs))

    def test_not_just_falling_peer(self):
        day,pairs=self.setup_bars()
        day[13:,0,1]=100.
        day[13:,1,1]=101.
        self.assertIsNone(p.detect(day,pairs))

    def test_correlated_peer_and_missing_history(self):
        rng=np.random.default_rng(155)
        x=np.ones((28,288,8,3))
        x[...,1]=np.exp(rng.normal(scale=.02,size=(28,288,8)))
        x[...,1,1]=np.exp(.85*np.log(x[...,0,1])+rng.normal(scale=.002,size=(28,288)))
        pairs=p.fit(x)
        self.assertEqual(pairs[0][0],1)
        self.assertEqual(pairs[1][0],0)
        self.assertAlmostEqual(pairs[1][3],dict(a.recompute(x))[1][3])
        x[:20,:,0,2]=0.
        self.assertNotIn(0,p.fit(x))

    def test_fixed_labels_clock(self):
        self.assertEqual(p.q.u.CLOCK[(65-20)//5],65)
        self.assertEqual(p.q.u.CLOCK[-1],1335)
