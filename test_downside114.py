import unittest
import numpy as np
import score114 as r


class DownsideTests(unittest.TestCase):
    def test_loss_bound_and_calibration(self):
        x=np.array([1.,2.,3.])
        y=np.array([1.5,2.,2.5])
        fit=r.h.severity(x,y)
        np.testing.assert_allclose(r.h.magnitude(x,fit),y)
        self.assertEqual(r.h.magnitude(-100.,fit),r.LIMIT)
        for t in (x[::-1],np.ones(3)):
            self.assertEqual(r.h.severity(t,y)["slope"],0.)
        with self.assertRaises(ValueError):
            r.h.severity(x,y-1)

    def test_unchanged_risk_recovers_old_ev(self):
        means=(-3.,-.1,2.5)
        p=np.array([.6,.2,.9])
        direction=np.array([.5,.9,.2])
        ev=r.w.expected(p,direction,means)
        x=np.stack((p,direction,p,direction,ev),axis=-1)
        prior=np.stack((p*(1-direction),np.full(3,3.)),axis=-1)
        z,actual=r.update(x,prior,means)
        np.testing.assert_allclose(actual,prior)
        np.testing.assert_allclose(z,x)

    def test_probabilities_coherent(self):
        x=np.tile([.5,.5,.5,.5,-.25],(3,1))
        risk=np.array([[0.,2.],[.5,2.],[1.,2.]])
        z,_=r.update(x,risk,(-3.,0.,2.))
        np.testing.assert_allclose(z[:,0]*z[:,1],[1/3,1/6,0.])
        np.testing.assert_allclose(z[:,4],[2/3,-2/3,-2.])
        risk[0,0]=1.01
        with self.assertRaises(ValueError):
            r.update(x,risk,(-3.,0.,2.))

    def test_matched_months(self):
        months=["A","A","B","B"]
        net=[0,10,200,300]
        row=r.random_subsets(months,[1,0,1,1],net)
        self.assertEqual(row["retained"],500)
        self.assertEqual(row["range95"],[500.,510.])
        self.assertAlmostEqual(row["random_mean"],505,delta=.2)
        self.assertIsNone(r.random_subsets(months,[1,1,0,0],net)["fraction_at_least"])

    def test_selection_trace(self):
        z=np.zeros((1,2,r.d.W,5))
        z[0,1,1,4]=1
        z[0,1,2,4]=2
        y=np.zeros(z.shape[:-1])
        y[0,1,2]=-r.LIMIT
        orders=[(r.DAYS[0],5,r.m.ASSETS[2])]
        out=r.calibration_path(z,z[...,:2],y,orders)
        self.assertEqual([row["rows"] for row in out.values()],[16,2,1,1])
        self.assertEqual(out["orders"]["losses"],1)
        with self.assertRaises(ValueError):
            r.calibration_path(z,z[...,:2],y,[(r.DAYS[0],5,r.m.ASSETS[1])])

    def test_comparison_excludes_selected_coin(self):
        y=np.ones((2,2,r.d.W))
        y[0,1,2]=-7.
        y[1,0,0]=9.
        orders=[(r.DAYS[0],5,r.m.ASSETS[2]),(r.DAYS[1],0,r.m.ASSETS[0])]
        stats=r.simultaneous(y,orders)
        self.assertEqual(stats["beat_others"],1)
        self.assertEqual(stats["other_seven"],1.)
        self.assertEqual(stats["btc"],5.)
        self.assertEqual(stats["sum_difference"]["net"],0.)
