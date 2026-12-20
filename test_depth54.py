import unittest
import numpy as np
from depth54 import ASSETS,NAMES,OFFSETS,at,compress
from review54 import daily,fit,metric,pairs,predictions


class Causal(unittest.TestCase):
    def test_no_future_changes_or_gap(self):
        t = 900000
        data = {t+d:(0,t,"ok",np.array([.5+i,4.+i,.1*i,100.+i]))
                for i,d in enumerate(OFFSETS)}
        state,x = at(data,t)
        self.assertEqual(state,"ok")
        self.assertEqual(len(x),len(NAMES))
        self.assertAlmostEqual(x[3],1.)
        self.assertAlmostEqual(x[-1],200.)
        data[t]=(0,t+100,"ok",np.array([9.,0.,0.,1.]))
        self.assertEqual(at(data,t)[1],x)
        data[t-1]=(t-30000,t+100,"ok",np.ones(4))
        self.assertEqual(at(data,t),("gap",None))
        del data[t-300000]
        self.assertEqual(at(data,t),("gap",None))

    def test_invalid_depth_is_not_zero(self):
        self.assertEqual(compress(dict(state="stale")),("stale",None))
        b = dict(state="ok",receipt_age=0,age=0,mid=100.,spread=2.,floor=99.99,ceiling=101.,
                 bids=[(99.99,10)],asks=[(100.01,10)])
        self.assertEqual(compress(b),("unbounded",None))
        with self.assertRaises(ValueError):
            compress(dict(b,receipt_age=-1))

    def test_only_training_rows_in_fit(self):
        rng = np.random.default_rng(5400)
        x = rng.normal(size=(6,4,len(ASSETS),len(NAMES)))
        score = rng.normal(size=x.shape[:-1])
        tr = ((np.array([0,2]),np.array([1,1]),np.array([0,1])),
              (np.array([1,3]),np.array([0,0]),np.array([0,1])))
        p,a = predictions(x,score,tr)
        x[4:] *= -10000
        score[4:] = 10
        q,b = predictions(x,score,tr)
        self.assertEqual(a,b)
        np.testing.assert_array_equal(p["combined"][:4],q["combined"][:4])

    def test_pair_mask_and_date(self):
        t = np.arange(6,dtype=np.int64)*86400000
        labels = np.ones((6,4,len(ASSETS)))
        labels[[0,2],0,0]=2
        labels[[1,3],0,0]=0
        ok = np.ones_like(labels,dtype=bool)
        ok[2]=False
        w,l = pairs(t,labels,np.ones_like(labels),ok,t<3*86400000)
        self.assertEqual(w[0].tolist(),[0])
        self.assertEqual(l[0].tolist(),[1])

    def test_ties_and_repeated_observations(self):
        self.assertAlmostEqual(metric(np.zeros(4))[2],np.log(2))
        self.assertEqual(daily(np.array([1.,2.,3.]),np.array([0,2,2]),np.ones(3,bool))[:2],[2,1.])
        a = fit(np.ones((4,1)),np.zeros(4),.25)
        b = fit(np.ones((8,1)),np.zeros(8),.25)
        self.assertGreater(a[0],0.)
        np.testing.assert_allclose(a,b)
