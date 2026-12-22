import unittest
import numpy as np
import replay124 as r
import intensity124 as w
from test_fills93 import market

v=r.v


class AlertTests(unittest.TestCase):
    def test_only_first_live_observation(self):
        marks=np.full(v.o.N,100.)
        marks[[1,3]]=98.5
        px=np.full(v.K,100.)
        qty=np.zeros(v.K)
        qty[:2]=1.
        end=np.full(v.K,1410)
        end[1]=10
        b,t=v.first(marks,px,qty,end)
        np.testing.assert_array_equal(b,[0])
        np.testing.assert_array_equal(t,[2])
        end[0]=10
        self.assertEqual(len(v.first(marks,px,qty,end)[0]),0)

    def test_end_of_day_label(self):
        n=v.o.N
        b=v.K-1
        data={k:np.zeros((3,n)) for k in ("qty","paid","price","deadline")}
        for k,value in (("qty",1.),("paid",100.),("price",100.),("deadline",1410)):
            data[k][0,b]=value
        data["net"]=np.zeros((3,len(v.o.I)))
        data["finish"]=np.zeros_like(data["net"])
        data["net"][0,v.o.position(b,b+1)]=-1.75
        data["net"][0,v.o.position(b,n)]=-3.25
        marks=np.full(n,100.)
        marks[b]=98.
        first=v.examples(marks,data)
        self.assertEqual(first[3][0,0],0.)
        marks[-1]=97.
        second=v.examples(marks,data)
        self.assertEqual(second[3][0,0],1.)
        np.testing.assert_array_equal(first[2],second[2])
        self.assertAlmostEqual(r.model.targets(second[3])[1][0],.015)

    def test_later_exit_has_no_effect_on_first_state(self):
        book=market((1,100,100,0),(11,99,100,1),(241,102,100,1))
        book.close[9]=98.
        seen=[]
        def predict(x):
            seen.append(x.copy())
            return np.array([[.25,.01,-.02,-.0125,.1]])
        x=np.zeros((288,len(v.u.NAMES)))
        tx,alert=r.trade(book,0,125,"normal",x,predict)
        self.assertEqual((tx.trigger,alert[0]),(10,10))
        self.assertEqual(seen[0][0,-1],230.)
        book.close[10:]=95.
        x[3:]=9.
        r.trade(book,0,125,"normal",x,predict)
        np.testing.assert_array_equal(seen[0],seen[1])

    def test_preceding_hour_excludes_now(self):
        ix=np.array([[0,1,1,2],[0,2,1,2],[0,2,2,3],[0,0,230,280],[1,1,1,2]])
        x=w.trailing(ix,2)
        self.assertEqual(x[0,2],0)
        self.assertEqual(x[0,3],2)
        self.assertEqual(x[0,14],3)
        self.assertEqual(x[0,15],1)
        self.assertEqual(x[1,2],0)

    def test_conditional_and_day_weight(self):
        self.assertAlmostEqual(r.model.combine(.25,.01,-.02),-.0125)
        values=np.array([1.,2.,3.,-4.])
        np.testing.assert_array_equal(r.model.by_day(np.array([0,0,0,1]),values,3),[2.,-4.,0.])
