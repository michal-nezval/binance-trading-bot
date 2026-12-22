import unittest
import numpy as np
import cross118 as c
import audit118


class CrossTests(unittest.TestCase):
    def test_completed_bars_only(self):
        x=np.ones(2880)
        close=x.copy()
        close[1439]=.97
        out=audit118.movement(x,close)
        close[1440]=1.20
        changed=audit118.movement(x,close)
        self.assertGreater(out[0,0],2.)
        self.assertEqual(changed[0,0],out[0,0])
        self.assertEqual(out.shape,(1,235))

    def test_shared_days(self):
        v=audit118.paired(dict(a=1,b=2,c=3,d=4,e=50),dict(a=3,b=3,c=2,d=8,f=20))
        self.assertEqual(v["n"],4)
        self.assertEqual(v["wins"],3)
        self.assertEqual(v["difference"],6)
        self.assertEqual(v["difference_without_three_best"],-1)

    def test_matched_month(self):
        pool={"2026-01-02":3.,"2026-02-02":6.}
        day={"2026-01-09":1.}
        v=audit118.subsample(pool,day)
        self.assertEqual(v["random_mean"],3.)
        self.assertFalse(audit118.subsample(day,pool)["comparable"])

    def test_return_units(self):
        x=c.standard(np.array([-.006,-.03,.01]),np.array([.0,.01,.005]))
        np.testing.assert_allclose(x,[2,3,-2])
        with self.assertRaises(ValueError):
            c.standard(np.array([1.]),np.array([-1.]))

    def test_independent_selectors(self):
        p=np.zeros((1,2,8))
        p[0,0,:4]=.60
        p[0,0,1]=.77
        p[0,1,:3]=.9
        drop=np.zeros_like(p)
        drop[0,0,6]=1.7
        drop[0,1,4:]=2.
        clocks,picks=c.build(p,np.array([.6]),drop)
        np.testing.assert_array_equal(clocks["simple"],[[False,True]])
        np.testing.assert_array_equal(clocks["absolute60"],[[True,False]])
        self.assertFalse(clocks["relative"].any())
        np.testing.assert_array_equal(picks["drop"],[[6,4]])
        np.testing.assert_array_equal(picks["prob"],[[1,0]])

    def test_single_candidate(self):
        score=c.scores(np.array([False,True,True]),np.array([5,4,0]))
        self.assertEqual(score.shape,(c.o.N,c.d.W))
        self.assertEqual(score.sum(),2)
        self.assertEqual(score[1,4],1)
        self.assertEqual(score[2,0],1)

    def test_matched_days(self):
        net=np.ones((35,2,c.d.W))
        net[:,0,0]=3.
        picks={"prob":np.zeros((35,2),int),"drop":np.ones((35,2),int)}
        stats=c.compare(net,np.arange(35),np.zeros(35,int),picks)
        self.assertEqual(stats["different"],35)
        self.assertEqual(stats["model_mean"],3.)
        self.assertEqual(stats["drop_mean"],1.)
        self.assertEqual(stats["same_asset_day"],2.)
        self.assertEqual(stats["peers_mean"],1.)
        self.assertEqual(stats["sum_vs_drop"]["net"],70.)
