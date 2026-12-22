import unittest
from types import SimpleNamespace
import numpy as np
from test_fills93 import market
import seller123 as z
import replay123 as sim
import ev123
import score123
import audit123


class SellerTests(unittest.TestCase):
    def test_sample_deadline_and_state(self):
        n=z.o.N
        arrays={key:np.zeros((3,n)) for key in ("paid","qty","price","deadline")}
        arrays["net"]=np.full((3,len(z.o.I)),np.nan)
        for key,val in (("qty",1.),("paid",100.),("price",100.)):
            arrays[key][0,:2]=val
        arrays["deadline"][0,:2]=[11,15]
        arrays["net"][0,z.o.position(0,2)]=3
        arrays["net"][0,z.o.position(0,48)]=-2
        marks=np.full(n,101.)
        marks[0]=102.
        age=np.full(z.K,2)
        t,state,y=z.samples(marks,arrays,age)
        np.testing.assert_array_equal(t,[2])
        self.assertAlmostEqual(state[0,4],101/102-1)
        self.assertAlmostEqual(y[0],.05)
        marks[2:]=1.
        arrays["net"][0,z.o.position(0,48)]=6
        _,after,target=z.samples(marks,arrays,age)
        np.testing.assert_array_equal(after,state)
        self.assertAlmostEqual(target[0],-.03)

    def test_scheduling(self):
        x=z.schedule("2026-02-01",2)
        np.testing.assert_array_equal(x,z.schedule("2026-02-01",2))
        self.assertTrue(((x>=1)&(x<48)).all())
        self.assertFalse(np.array_equal(x,z.schedule("2026-02-02",2)))

    def test_both_conditions(self):
        np.testing.assert_array_equal(z.decide(np.array([.50,.6,.4,.6]),np.array([.1,0.,.1,.1])),
                                      [False,False,False,True])
        self.assertEqual(ev123.first_positive([(5,.4,-.01,False),(10,.3,.01,False),(15,.8,.02,True)]),10)
        self.assertIsNone(ev123.first_positive([]))

    def test_matched_exits(self):
        book=market((1,100,100,0),(6,101,100,1),(61,104,100,1),(241,102,100,1))
        x=np.zeros((288,len(z.u.NAMES)))
        model=SimpleNamespace(evaluate=lambda x,s: (np.array([.6]),np.array([.01])))
        trades,signals=sim.compare(book,0,125,"normal",x,model,SimpleNamespace(prior=.5))
        self.assertEqual(len(signals),1)
        self.assertEqual([x.trigger for x in trades.values()],[240,60,5,5])
        self.assertAlmostEqual(trades["five"].net,trades["learned"].net)
        self.assertEqual(len({t.qty for t in trades.values()}),1)
        book.close[4]=96
        stopped,signals=sim.compare(book,0,125,"normal",x,model,SimpleNamespace(prior=.5))
        self.assertFalse(signals)
        self.assertTrue(all(v.reason=="risk" and v.trigger==5 for v in stopped.values()))

    def test_state_only_uses_known_marks(self):
        marks=np.full(z.o.N,100.)
        x=audit123.reconstruct(marks,0,100.,1.,"normal",np.array([5,10]))
        marks[2:]=80.
        y=audit123.reconstruct(marks,0,100.,1.,"normal",np.array([5,10]))
        np.testing.assert_array_equal(x,y)

    def test_differences_not_winners(self):
        x=np.zeros(len(sim.CLOCK))
        y=x.copy()
        x[:4]=[10.,3.,1.,-2.]
        y[:4]=[11.,0.,0.,-4.]
        got=score123.compare(dict(four=y,five=y,hour=y,learned=x),"learned")
        self.assertEqual(got["gain_ex3"],-1.)
        self.assertEqual(got["net_ex3"],10.)
        self.assertEqual(got["net_ex3_own"],-2.)
