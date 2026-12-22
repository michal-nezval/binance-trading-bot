import unittest
import numpy as np
import score125 as r
from score125 import e,o


class EntryTests(unittest.TestCase):
    def test_fill_condition_and_last_minute(self):
        raw={k:np.full((3,o.N),v) for k,v in (("price",100.),("qty",1.),("deadline",1410))}
        raw["deadline"][0,:3]=[240,246,10]
        raw["qty"][0,2]=0.
        marks=np.full(o.N,100.)
        outcomes=e.src.targets(raw,marks)
        self.assertEqual(list(outcomes[:3]),[1,0,-1])
        self.assertEqual(outcomes[-1],0)
        marks[-1]=97.
        self.assertEqual(e.src.targets(raw,marks)[-1],1)

    def test_excess_and_trend_are_distinct(self):
        vals=np.array([[.15,.15,.02,.01,.05],[.16,.15,.005,.01,.05]])
        keep=e.allow(vals)
        np.testing.assert_array_equal(keep["model"],[True,False])
        np.testing.assert_array_equal(keep["volatility"],[False,True])

    def test_no_substitution(self):
        p=np.array([[.65,.63,.61,.60,.1,.2,.3,.4],[.59,.66,.61,.60,.1,.15,.20,.25]])
        keep=np.ones_like(p,bool)
        np.testing.assert_array_equal(r.select(p,keep).max(1),[.65,0])
        keep[0,0]=False
        self.assertFalse(r.select(p,keep).any())

    def test_random_keep_per_month(self):
        months=["jan","jan","feb","feb"]
        x=r.random_selection(months,[1,0,1,1],[9,1,1,1])
        self.assertEqual(x["variable_months"],1)
        self.assertEqual(x["expected"],7.)
        self.assertEqual(x["gain"],4.)
        self.assertTrue(.47<x["tail"]<.53)
        x=r.random_selection(months,[0,0,1,1],[9,1,1,1])
        self.assertIsNone(x["tail"])

    def test_match_misses_and_profit(self):
        mask=np.ones((1,1,3),bool)
        records=[(0,0,0,1.,True,False),(0,0,1,0.,False,False),(0,0,2,-3.,True,True)]
        result=r.fixed(records,{"original":mask,"model":np.array([[[True,True,False]]])})
        self.assertEqual(result["original"]["net"],-2.)
        self.assertEqual(result["model"]["net"],1.)
        self.assertEqual(result["model"]["sent"],2)
        self.assertEqual(result["model"]["filled"],1)
        self.assertEqual(result["model"]["avoided_loss"],3.)
