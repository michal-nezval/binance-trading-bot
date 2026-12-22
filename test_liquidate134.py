import unittest
import numpy as np
import replay134 as r
from replay134 import l,m


class LiquidationTests(unittest.TestCase):
    def test_permutation_keeps_ages(self):
        from shuffle134 import compare
        x=np.tile([1.,2.,3.],(4,1))
        y=compare(x,np.array([0,2,2,1]),134)
        self.assertEqual(y["average"],9.)
        self.assertEqual(y["gain"],0.)
        self.assertEqual(y["at_least"],1.)

    def test_out_of_block(self):
        rng=np.random.default_rng(42)
        x=rng.normal(size=(70,len(l.AGES),3))
        expiry=rng.normal(size=70)
        use=np.arange(70)>9
        now=rng.normal(size=(70,len(l.AGES)))
        available=np.ones_like(now,dtype=bool)
        available[:5,1:]=False
        def compute():
            return l.backward(x,np.ones(70),np.ones(70),now,expiry,available,use)
        a=compute()
        np.testing.assert_allclose(a[:5,0],now[:5,0]-expiry[:5])
        self.assertTrue(np.isnan(a[:5,1:]).all())
        expiry[0]+=1e6
        now[0,0]+=50
        b=compute()
        np.testing.assert_array_equal(a[1:],b[1:])

    def test_clock(self):
        x=np.ones((1440,8,8))
        x[19,:4,3]=.97
        x[19,:4,2]=.97
        self.assertEqual(l.p.proposals(x),[(20,0)])
        z=l.p.features(x[:25],20,0)
        x[25:]*=.01
        np.testing.assert_array_equal(l.p.features(x[:25],20,0),z)
        with self.assertRaises(ValueError):
            l.p.features(x[:24],20,0)

    def test_unseen_future(self):
        key="2025-03-01",20,"BTC"
        state=np.array([[np.log1p(5),1.,0.,.01]])
        callback=r.policy("five",key,{},None,[])
        self.assertTrue(callback(5,state)[0]>0)
        with self.assertRaises(ValueError):
            callback(6,state)
        features=np.ones(len(l.NAMES))
        cols=len(features)+1
        params=dict(mean=[0.]*cols,sd=[1.]*cols,coef=[.01]+[0.]*cols,binary=False)
        model={"5":dict(delta=params,win=dict(params,binary=True),prob=.5)}
        for name,expected in (("learned",True),("continue",False)):
            act=r.policy(name,key,{(*key,5):features},model,[])
            self.assertEqual(act(5,state)[0]>0,expected)

    def test_boundary(self):
        with self.assertRaises(ValueError):
            l.panel([dict(day=r.TEST[0],minute="20",asset="BTC")])
        self.assertEqual(l.p.h.TRAIN[-1],"2024-03-30")
