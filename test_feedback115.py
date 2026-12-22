import unittest
import numpy as np
import check115 as c
import shadow115 as sh

f=c.f


class FeedbackTests(unittest.TestCase):
    def test_out_of_time(self):
        dates=[]
        for train,cal,test in sh.folds():
            self.assertEqual(cal.start,train.stop+1)
            self.assertEqual(cal.stop-cal.start,60)
            self.assertEqual(test.start,cal.stop+1)
            dates.extend(sh.a.DAYS[test])
        self.assertEqual(tuple(dates),tuple(sh.EARLY))
        self.assertEqual(sh.EARLY[-1],"2026-03-31")

    def test_embargo_future_invariance(self):
        n=np.array([20,1,0,1,1,1])
        err=np.array([2.,-3.,500.,4.,5.,6.])
        used,p=f.schedule(n,err)
        np.testing.assert_array_equal(used,[0,0,1,2,2,3])
        np.testing.assert_allclose(p,[0,0,2/21,0,0,3/23])
        for i in range(len(n)):
            cut=max(0,i-1)
            changed=err.copy()
            changed[cut:]=999.
            self.assertEqual(f.schedule(n,changed)[1][i],p[i])

    def test_leader_feedback(self):
        z=np.array([[[1.,1.],[-1.,0.],[.5,2.]],[[0.,0.],[0.,-1.],[-1.,-2.]]])
        y=np.array([[[2.,99.],[3.,5.],[0.,-4.]],np.zeros((3,2))])
        n,p,t=f.leaders(z,y)
        np.testing.assert_array_equal(n,[2,0])
        np.testing.assert_allclose(p,[1.5,0])
        np.testing.assert_allclose(t,[-1.,0.])

    def test_no_reranking(self):
        old=np.arange(60,dtype=float).reshape(2,2,3,5)
        z=f.adjust(old,np.array([15.,0.]))
        np.testing.assert_array_equal(z[...,:4],old[...,:4])
        np.testing.assert_array_equal(z[...,4].argmax(2),old[...,4].argmax(2))
        np.testing.assert_array_equal(z[1],old[1])
        with self.assertRaises(ValueError):
            f.adjust(old,np.array([-1.,0.]))

    def test_matched_time(self):
        x=np.array([[7.,10.,13.],[1.,2.,3.]])
        v=c.contrasts(x,np.array([1]),np.array([2]))
        np.testing.assert_allclose(v,[3.,8.,1.5,5.])

    def test_price_clock(self):
        m=c.m
        x=np.zeros((1,1440,len(m.COLUMNS)))
        x[:,:,m.COLUMNS.index("close")]=100.
        for minute,price in [(1,50.),(241,51.),(1411,103.)]:
            x[0,minute,m.COLUMNS.index("base")]=2.
            x[0,minute,m.COLUMNS.index("quote")]=2.*price
        bp,observed=c.returns(x)
        self.assertAlmostEqual(bp[0,0],200.)
        self.assertAlmostEqual(bp[0,-1],300.)
        self.assertTrue(observed[0,0])
        self.assertFalse(observed[0,-1])
