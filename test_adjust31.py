import unittest
import numpy as np

from adjust31 import DAY, STEP, START, CFG, coefficients, apply, exclude, replay, passed


class Adjustment(unittest.TestCase):
    def test_components_and_future_independence(self):
        t = START+np.arange(-365*96,101,dtype=np.int64)*STEP
        x = np.random.default_rng(42).normal(size=(len(t),8))
        y = apply(x,.1,.7)
        y[100,0] = np.nan
        before = coefficients(t,x,y,START)
        np.testing.assert_allclose(before[2:],[.1,.7])
        self.assertEqual(before[0],365*96-96-1)
        self.assertLess(before[1]+CFG["label_delay_minutes"]*60000,START)
        future = t+CFG["label_delay_minutes"]*60000>=START
        x[future] *= 100
        y[future] = 100
        self.assertEqual(before,coefficients(t,x,y,START))
        with self.assertRaises(ValueError):
            coefficients(t[:100],x[:100],y[:100],START)

    def test_shrink_only(self):
        t = START+np.arange(-365*96,0,dtype=np.int64)*STEP
        p = np.random.default_rng(7).normal(size=(len(t),8))
        y = apply(p,1.3,-1.)
        self.assertEqual(coefficients(t,p,y,START)[2:],(1.,0.))

    def test_protected_sales_and_no_new_buys(self):
        t = START+np.arange(-1,4)*STEP
        p = np.zeros((len(t),8))
        p[[0,2,3],0] = 50
        m = np.full_like(p,100.)
        f = np.tile([100.,1e6,1e6],(len(t),8,2,1))
        blocked = exclude(t,f,[START//DAY])
        for delay in (1,3):
            self.assertEqual(len(replay(t,p,m,f,delay=delay)[0]),2)
            buys,tx,_,held,*_ = replay(t,p,m,blocked,delay=delay)
            self.assertEqual((len(buys),len(tx),held),(1,1,None))
            self.assertEqual(tx[0][1],START)

    def test_gates(self):
        base = dict(net=-10)
        trial = dict(net=2,net_2026=1,dd_pct=1.,ex3=.1,days=30,open="",open_ex3=False)
        self.assertTrue(passed(base,trial))
        for k,v in dict(net=-1,net_2026=0,dd_pct=2.,ex3=0,days=29,open="ETH",open_ex3=True).items():
            self.assertFalse(passed(base,{**trial,k:v}))
