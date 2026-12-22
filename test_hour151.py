import unittest
import numpy as np
from test_fills93 import market
import score151 as s
from score151 import e,u,src


class Hourly(unittest.TestCase):
    def test_exact_cost_reconstruction(self):
        net=np.array([0.,-50.,2.,-249.])
        paid=np.array([0.,255.,300.,249.])
        risk=np.array([.01,.003,.02,.025])
        y=u.gross_target(net,paid,risk)
        self.assertEqual(y[0],0.)
        np.testing.assert_allclose(u.combine(paid/500,y*risk),net,atol=1e-10)
        self.assertLess(u.combine(1.,0.),0.)

    def test_labels_partial_and_stop_with_delay(self):
        x=market((21,100,100,0),(22,90,100,1),(23,98,100,1),(81,101,100,1),risk=21)
        y=src.label(x)
        src.verify("sample","BTC",x,0,y)
        self.assertEqual(y[2][0],22)
        self.assertAlmostEqual(y[0][0],100*u.BUY)
        self.assertAlmostEqual(y[1][0],98*u.SELL-100*u.BUY)
        self.assertEqual(y[1][1],0.)

    def test_labels_residual_and_last_clock(self):
        x=market((1336,100,200,0),(1396,102,100,1))
        y=src.label(x)
        src.verify("sample","ETH",x,-1,y)
        self.assertTrue(y[3][-1])
        self.assertAlmostEqual(y[1][-1],102*u.SELL-200*u.BUY)

    def test_single_position_and_flat_choice(self):
        x=market((21,100,100,0),(26,100,100,0),(81,101,100,1),(86,100,100,0),(146,102,100,1))
        z=np.zeros((len(s.CLOCK),8,len(u.FIELDS)))
        z[[0,1,13],1,0]=1.
        z[0,2,0]=2.
        acc=e.q.Account("factored","normal")
        s.day_replay(acc,"sample",z,lambda k:x)
        self.assertEqual([(t,asset) for _,t,asset,*_ in acc.orders],[(20,"BNB"),(85,"ETH")])
        self.assertEqual(acc.summary()["filled"],2)

    def test_miss_does_not_lock_and_unfilled_sale_halts(self):
        x=market((26,100,100,0))
        z=np.zeros((len(s.CLOCK),8,len(u.FIELDS)))
        z[[0,1,16],0,1]=1.
        acc=e.q.Account("direct","normal")
        s.day_replay(acc,"sample",z,lambda k:x)
        self.assertEqual([r[1] for r in acc.orders],[20,25])
        self.assertEqual(acc.halt,"inventory sample")
        self.assertEqual(acc.summary()["missed"],1)

    def test_separation(self):
        self.assertEqual(len(u.TEST),414)
        for sp in u.FOLDS:
            self.assertEqual(sp.test.start-sp.calibration.stop,1)
            self.assertEqual(sp.calibration.start-sp.fit.stop,1)
