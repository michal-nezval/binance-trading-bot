import unittest
import numpy as np
from test_fills93 import market
import ceiling136 as g
from volume136 import match_volume


class CeilingTests(unittest.TestCase):
    key=("2025-01-01",20,"BTC")

    def setUp(self):
        self.book=market((21,101,500,0),(21,99,150,0),(21,100,100,0),(26,110,500,1))
        self.data=np.array([(p,v,p*v,21*g.MIN) for p,v in ((101,500),(99,150),(100,100))])
        n=len(g.e.l.NAMES)+1
        params=dict(mean=[0.]*n,sd=[1.]*n,coef=[1.]+[0.]*n,binary=False)
        self.x={(*self.key,5):np.ones(n-1)}
        self.models={"5":dict(delta=params,win=dict(params,binary=True),prob=.5)}

    def fill(self,arm):
        return g.checked(self.book,500,g.RULES["normal"],arm,self.key,self.x,self.models,self.data)

    def test_limit_with_slippage(self):
        capped=self.fill("cap")
        worst=self.fill("worst")
        self.assertAlmostEqual(capped.qty,1.5)
        self.assertAlmostEqual(capped.price,99.)
        self.assertAlmostEqual(worst.price*1.0005,100.)
        self.assertLess(worst.net,capped.net)

    def test_gate_observes_last_closed_minute(self):
        self.assertGreater(self.fill("gate").price,100)
        self.book.close[20]=101
        self.assertIsNone(self.fill("gate"))
        self.assertIsNotNone(self.fill("cap"))

    def test_no_touch(self):
        self.book.close[19]=99.
        self.assertIsNone(self.fill("cap"))
        self.assertIsNone(self.fill("worst"))

    def test_exact_boundary(self):
        data=np.array([[100.,1.,100.,1.]])
        self.assertEqual(len(g.eligible(data,100.05,.0005)),1)
        self.assertEqual(len(g.eligible(data,100.04999,.0005)),0)

    def test_volume_match(self):
        jobs=[(self.book,self.key)]*2
        self.assertAlmostEqual(match_volume(jobs,340,g.RULES["normal"]),170)
