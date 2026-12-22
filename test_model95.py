import unittest
from unittest.mock import patch

import numpy as np

import model95 as a
import data95 as data
import fit95 as fit
import positions95 as p
import outcomes93 as o
from test_fills93 import market


class ProbabilityTests(unittest.TestCase):
    def test_book_fallback_by_pair_only(self):
        class Scores:
            def __init__(self,value):
                self.value=value
                self.calibration=a.Calibration(0,0,value,500)

            def apply(self,x,probabilities):
                return np.full(len(x),self.value),np.full(len(x),1-self.value)

        estimators={"price":Scores(.25),"book":Scores(.7)}
        dummy=data.Archive.__new__(data.Archive)
        dummy.available=np.array([True,False,True,False])
        dummy.price=np.ones((4,88))
        dummy.levels=np.ones((4,24))
        dummy.levels[~dummy.available]=np.nan
        dummy.risk=np.array([1.,2.,3.,4.])
        ids=np.arange(4)
        mean,prob,prior=fit.predict(dummy,estimators,"book",ids)
        np.testing.assert_allclose(mean,[.7,.5,2.1,1.])
        np.testing.assert_allclose(prob,[.3,.75,.3,.75])
        np.testing.assert_allclose(prior,[.7,.25,.7,.25])
        self.assertEqual(len(fit.names("sell","book")),120)
        self.assertEqual(len(fit.names("buy","price")),88)
        with patch.object(a.ready94,"load",return_value={"state":"waiting"}):
            with self.assertRaises(ValueError):
                fit.fit(dummy,None,"sell","price",a.folds("sell")[0])

    def test_feature_join_does_not_use_outcomes(self):
        dummy=data.Archive.__new__(data.Archive)
        n=data.PER_DAY*2
        dummy.price=np.ones((n,len(a.PRICE)),np.float32)
        dummy.levels=np.full((n,len(a.BOOK)),2.,np.float32)
        dummy.levels[3]=np.nan
        dummy.available=np.isfinite(dummy.levels[:,0])
        dummy.risk=np.ones(n)
        ids=np.array([0,2,3,7,data.PER_DAY])
        y=np.array([10,20,30,40,50])
        inputs=(ids,None,y)
        x,target,day=data.sample(dummy,inputs,slice(0,1),"book")
        self.assertEqual(x.shape,(3,112))
        np.testing.assert_array_equal(target,[10,20,40])
        np.testing.assert_array_equal(day,[0,0,0])
        x2,_,_=data.sample(dummy,(ids,None,-y),slice(0,1),"book")
        np.testing.assert_array_equal(x,x2)
        with self.assertRaises(ValueError):
            dummy.x(ids,"book")
        self.assertEqual(dummy.x(ids,"price").shape,(5,88))

    def test_buy_target_clock(self):
        first=a.folds("sell")[0].test.start
        net=np.zeros((len(a.DAYS)-first,8,o.N))
        net[7,4,126]=1.
        ids,_,y=data.buyer_examples(net)
        self.assertEqual(ids[int(y.argmax())],data.index(first+7,126,4))
        self.assertEqual(y.max(),1/125)
        self.assertEqual(ids[-1],data.index(len(a.DAYS)-1,o.N-1,7))
        self.assertEqual(len(ids),len(np.unique(ids)))
        net[3,1,1]=np.nan
        with self.assertRaises(ValueError):
            data.buyer_examples(net)

    def test_fold_exclusion_and_maturity(self):
        sell=a.folds("sell")
        buy=a.folds("buy")
        for series in (sell,buy):
            for fold in series:
                self.assertEqual(fold.fit.stop+1,fold.calibration.start)
                self.assertEqual(fold.calibration.stop+1,fold.test.start)
                self.assertEqual(len(a.DATE[fold.calibration]),45)
            for older,newer in zip(series,series[1:]):
                self.assertEqual(older.test.stop,newer.test.start)
        self.assertEqual(buy[0].fit.start,sell[0].test.start)
        self.assertEqual(sum(len(a.DATE[s.test]) for s in buy),263)
        with patch.object(a.ready94,"load",return_value={"state":"waiting"}):
            with self.assertRaises(ValueError):
                a.verified()

    def test_calibration_and_negative_slope(self):
        x=np.tile([.1,.9],100)
        y=np.tile([0,1,0,1,0,1,1,0],25)
        fit=a.calibrate(x,y)
        self.assertGreater(fit.slope,0)
        np.testing.assert_allclose(fit.apply([.1,.9]),[.25,.75],atol=.01)
        for z in [1-y,np.zeros_like(y),np.ones_like(y)]:
            constant=a.calibrate(x,z)
            self.assertEqual(constant.slope,0)
            np.testing.assert_array_equal(constant.apply(x),np.full(len(x),z.mean()))
        with self.assertRaises(ValueError):
            a.calibrate([0.,np.nan],[0,1])

    def test_support_counts(self):
        metrics=a.reliability([.75,.78,.79,1.],[1,1,0,1],[.5]*4,[1,1,2,2])
        self.assertEqual(metrics["days"],2)
        self.assertEqual(metrics["bands"][8][2:4],[3,2])
        self.assertEqual(metrics["bands"][-1][2:4],[1,1])
        self.assertIsNone(metrics["bands"][0][-1])


class PositionTests(unittest.TestCase):
    def setUp(self):
        self.day=a.DAYS[0]
        self.asset="BTC"
        self.q=np.zeros(1440)
        self.q[1::5]=10000
        self.q[3::5]=5000
        prints=[]
        for i in range(1440):
            if self.q[i]>0:
                prints.append((i,100,self.q[i]/100,0))
            prints.append((i,99+i%4,100,1))
        example=market(*prints,risk=71)
        self.marks=example.close[o.f.SALES-1]
        self.data=o.pack(example,self.q)

    def test_samples_known_until_cut(self):
        starts,t,states,values=p.seller_samples(self.day,self.asset,self.marks,self.data)
        self.assertTrue((t>starts).all())
        self.assertTrue((t<o.N).all())
        self.assertTrue((t*5<self.data["deadline"][0,starts]).all())
        self.assertTrue(np.isfinite(values).all())
        changed=self.marks.copy()
        changed[20:]*=2
        later={key:v.copy() for key,v in self.data.items()}
        later["net"]+=5.
        _,u,other,_=p.seller_samples(self.day,self.asset,changed,later)
        np.testing.assert_array_equal(t,u)
        np.testing.assert_array_equal(states[t<=20],other[t<=20])
        self.assertFalse(np.array_equal(states,other))
        self.assertAlmostEqual(values[0],(self.data["net"][0,0]-self.data["net"][0,1])/self.data["paid"][0,0])

    def test_batch_and_sequential_policies(self):
        marks=np.stack([self.marks,self.marks*1.1])
        group={key:np.stack([v,v]) for key,v in self.data.items()}
        def action(t,x):
            return (t%7==0)*1.+x[:,p.STATE.index("mark_net")]
        for scenario in o.SCENARIOS:
            chosen,net=p.batch_exits(scenario,marks,group,lambda d,t,x:action(t,x))
            for idx,prices in enumerate(marks):
                actual,cash,_=p.exits(scenario,prices,self.data,action)
                np.testing.assert_array_equal(chosen[idx],actual)
                np.testing.assert_array_equal(net[idx],cash)
        sell,_,_=p.exits("normal",self.marks,self.data,lambda t,x:-np.ones(len(x)))
        self.assertEqual(sell[0],15)
        self.assertEqual(sell[-1],o.N)

    def test_misses_are_zero_and_no_fake_hold(self):
        data=o.pack(market(),np.zeros(1440))
        inputs=p.seller_samples(self.day,self.asset,self.marks,data)
        self.assertEqual(inputs[2].shape,(0,len(p.STATE)))
        chosen,cash,_=p.exits("normal",self.marks,data,lambda t,x:self.fail("Empty position"))
        self.assertFalse(chosen.any())
        self.assertFalse(cash.any())
