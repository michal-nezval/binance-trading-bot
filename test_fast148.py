import unittest
from types import SimpleNamespace
import numpy as np
from test_fills93 import market
import readiness148 as r
import fast148 as f


class Fast(unittest.TestCase):
    def order(self,book,clock="early"):
        return f.checked(book,("2024-08-05",20,"ETH"),500,f.e.RULES["normal"],"ten",{},None,
                         f.CLOCKS[clock])

    def test_deadlines(self):
        book=market((20,90,1000,0),(20.25,100,100,0),(21,99,200,0),(21.75,99,1000,0),
                    (31,101,500,1))
        a=self.order(book)
        b=self.order(book,"equal")
        self.assertEqual((a.qty,b.qty),(1.,2.))
        self.assertEqual(a.buy_first,20*f.MIN+15*f.SEC)
        self.assertEqual(a.buy_first,a.buy_last)
        self.assertIsNone(self.order(book,"later"))

    def test_early_stop_and_partial_sell(self):
        book=market((20.5,100,200,0),(21,90,1000,0),(21.125,120,1000,1),
                    (21.25,96,100,1),(22,94,100,1),risk=20)
        a=self.order(book,"both")
        self.assertEqual((a.trigger,a.reason,a.qty,a.gross),(21,"risk",2.,-10.))
        sell=(1-f.FEE)*(1-f.e.RULES["normal"].slip)
        np.testing.assert_allclose(a.marks,np.array([194.,196.,190.])*sell-a.paid)

    def test_unmatched_and_price_split(self):
        a=SimpleNamespace(paid=200.,qty=2.,net=20.)
        b=SimpleNamespace(paid=100.,qty=1.1,net=10.)
        self.assertEqual(f.split(None,b),(-10.,0.,0.))
        np.testing.assert_allclose(f.split(a,b),(10.,-10.5,10.5))

    def test_standard_agrees_with_147(self):
        book=market((21,101,400,0),(21.5,100,300,0),(31,101,100,1),(32,102,1000,1))
        a=self.order(book,"standard")
        b=f.d.checked(book,("2024-08-05",20,"ETH"),500,f.e.RULES["normal"],"ten",{},None,(60,60))
        np.testing.assert_allclose(a.marks,b.marks)

    def test_observer_coverage(self):
        t=r.START+r.OPEN+r.MINUTE
        self.assertEqual([r.slots(i) for i in [t-1,t,t+r.STEP-1,t+r.STEP,t+r.DAY-1,t+r.DAY]],
                         [0,1,1,2,264,265])
        x=r.describe([(0,13000),(300000,314000),(600000,615001)])
        self.assertEqual((x["over13"],x["over15"]),(2,1))
