import unittest
import numpy as np
import score117 as s
import audit117
import breadth117


class RankTests(unittest.TestCase):
    def test_equal_clock_and_breadth(self):
        x=np.zeros((1,2,8))
        x[0,0,:4]=.60
        x[0,1,1]=.9
        mask=x>=.60
        best=audit117.compress(mask,x)
        self.assertEqual(int(best.sum()),2)
        self.assertTrue(best[0,0,0] and best[0,1,1])
        net=mask.astype(float)
        net[0,1,1]=-1
        report=audit117.equal_clock(mask,best,x,net)
        self.assertEqual(report["all"]["net"]["uniform"],0.)
        self.assertEqual(report["half_or_more"]["net"]["best"],1.)
        cut=np.array([.60])
        np.testing.assert_array_equal(breadth117.admit(x,cut,"absolute60"),[[True,False]])
        self.assertFalse(breadth117.admit(x,cut,"relative").any())

    def test_select_leaders_on_history(self):
        x=np.zeros((10,20,8))
        x[...,1]=np.arange(200).reshape(10,20)/200
        lo,hi=s.r.thresholds(x)
        self.assertEqual(lo,.9)
        self.assertEqual(hi,.99)
        self.assertEqual((x.max(-1)>hi).sum(),1)
        with self.assertRaises(ValueError):
            s.r.thresholds(x+2)

    def test_criteria_and_ties(self):
        p=np.array([[.6,.6,.35],[.45,.46,.44],[.42,.4,.4]])
        result=s.r.choose(p,np.array([.6,.45,.4]))
        np.testing.assert_array_equal(result["absolute60"].max(-1),[.6,0.,0.])
        np.testing.assert_array_equal(result["relative"].max(-1),[0.,.46,.42])
        self.assertEqual(result["absolute60"][0].argmax(),0)

    def test_disjoint_groups(self):
        p=np.array([[[.4,.4],[.59,.48],[.6,.2],[.61,.2]]])
        g=s.groups(p,np.array([[.4,.6]]))
        np.testing.assert_array_equal(sum(v.astype(int) for v in g.values()),np.ones((1,4)))
        self.assertEqual([v.sum() for v in g.values()],[1,2,1])
        with self.assertRaises(ValueError):
            s.groups(p,np.array([[.6,.4]]))

    def test_equal_day_contrast(self):
        y=np.zeros((2,2,8))
        y[0,:,0]=1.
        y[1,0,0]=-4.
        summary=s.contrast(y,np.zeros_like(y),np.zeros_like(y),np.array([0,0,1]),
                           np.array([0,1,0]),np.array([0,0,0]))
        self.assertAlmostEqual(summary["net"],-2/3)
        self.assertEqual(summary["equal_days"],-1.5)
        self.assertEqual(summary["selection"],-1.5)
        self.assertEqual(summary["timing"],-1.)
        self.assertEqual(summary["peak"],2)
        self.assertEqual(summary["days"],2)
        self.assertEqual(summary["payoff"],1.)
        self.assertEqual(summary["loss"],-4.)
