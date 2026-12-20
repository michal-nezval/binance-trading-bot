import unittest
import numpy as np

from adjust31 import diagnostics, START
from fills33 import sweep, price
from unwind33 import unwind
from risk34 import stopped_labels, STEP
from periodic27_data import targets


class Labels(unittest.TestCase):
    def setUp(self):
        self.t=START+np.arange(130,dtype=np.int64)*STEP
        self.m=np.full((130,8),100.)
        self.f=np.tile([100.,1e6,1e6],(130,8,2,1))

    def result(self):
        return stopped_labels(self.t,self.m,self.f)

    def test_tied_scores_follow_policy(self):
        p=np.zeros_like(self.m)
        p[:,5]=100
        new=np.full_like(p,40.)
        y=np.zeros_like(p)
        y[:,0],y[:,5] = 15,95
        data={r[1]:r for r in diagnostics("USDC",self.t,y,p,new)}
        self.assertEqual(data["retained"][6],15.)
        self.assertEqual(data["retained_original_asset"][6],95.)

    def test_cross_after_first_horizon(self):
        self.m[5,0]=97.
        self.f[5,0,0,0]=96.
        self.f[4,0,0,0]=102.
        self.f[6:,0,0,0]=120.
        self.assertAlmostEqual(self.result()[0,0],-250.)
        self.assertEqual(self.result()[0,1],0.)
        self.assertTrue(np.isnan(self.result()[-96:]).all())

    def test_empty_minute_and_missing_target(self):
        self.m[1,0]=96.
        self.f[1,0,0,2]=0
        self.f[1,0,0,0]=94.
        self.assertEqual(self.result()[0,0],0.)
        self.m[2,0]=96.
        self.f[2,0,0,0]=95.
        self.assertAlmostEqual(self.result()[0,0],-500.)
        self.f[96,0,0,2]=0
        self.assertTrue(np.isnan(self.result()[0,0]))

    def test_no_stop_same_target_and_future_independence(self):
        self.f[:,:,:,0] += np.random.default_rng(42).uniform(-1.,1.,(130,8,2))
        before=self.result()
        np.testing.assert_allclose(before,targets(self.f))
        self.m[97:]*=.5
        self.f[97:,:,:,0]*=.5
        np.testing.assert_array_equal(before[0],self.result()[0])
        self.t[80:]+=STEP
        with self.assertRaises(ValueError):
            self.result()


class Execution(unittest.TestCase):
    def test_side_quantity_and_deadline(self):
        ticks = [(10.,10.,10.,10.,1000.,10.,100.,200.)]*5
        self.assertEqual(sweep(ticks,2,.1,100,True),(4.,40.,0,1))
        self.assertEqual(sweep(ticks,2,.1,9,False),(9.,90.,0,1))
        self.assertEqual(sweep(ticks,1,.1,9,False),(8.,80.,0,0))
        with self.assertRaises(ValueError):
            sweep(ticks,6,.1,100,True)

    def test_missed_buy_and_unliquidated_exit(self):
        only_buys=[(1,1,1,1,1e5,1,1e5,1e5)]*180
        empty=[(1,1,1,1,0,1,0,0)]*180
        r=dict(cost=125,asset="BTC",start_ms=START,end_ms=START+STEP,reason="risk",net=-2)
        skip=price(r,empty,only_buys,"normal")
        self.assertEqual((skip["state"],skip["net"]),("skip",0.))
        stuck=price(r,only_buys,only_buys,"normal")
        self.assertAlmostEqual(stuck["residual"],stuck["qty"])
        self.assertAlmostEqual(stuck["net"],-125)

    def test_unwind_does_not_invent_liquidity(self):
        bars = [[10,10,10,10,100,1000,1,800]]*4
        self.assertEqual(unwind(9,.1,bars),(80.,1.,None))
        self.assertEqual(unwind(5,.1,bars),(50.,0.,3))
