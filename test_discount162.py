import unittest
import numpy as np
import discount162 as a
import score162 as s
from test_fills93 import market


class Discount(unittest.TestCase):
    def test_reference_excludes_target(self):
        x=np.array([[100,4,6,9,10,np.nan,np.nan,np.nan],[0,2,4,6,np.nan,np.nan,np.nan,np.nan]])
        res=a.reference(x)
        self.assertEqual(res[0,0],7.5)
        self.assertEqual(res[1,0],4)
        self.assertEqual(res[1,1],4)
        x[1,1]=np.nan
        self.assertTrue(np.isnan(a.reference(x)[1,0]))

    def test_same_second_and_no_future(self):
        c=np.ones((12,8,2,2))
        u=c.copy()
        c[9,0,0,0]=.99
        snap=a.evaluate(c[:10],u[:10])
        self.assertEqual(snap["directional"]["event"]["at"],10)
        self.assertEqual(snap["directional"]["event"]["asset"],a.m.ASSETS[0])
        c[10:,2:,0,0]=.5
        self.assertEqual(a.evaluate(c,u)["directional"]["event"],snap["directional"]["event"])
        u[9,0,1]=0
        self.assertIsNone(a.evaluate(c[:10],u[:10])["directional"]["event"])

    def test_lag_and_end_boundary(self):
        book=market((1,100,1000,0),(16,105,1000,1))
        self.assertTrue(s.order(book,60,101,0)["survived"])
        self.assertFalse(s.order(book,60,100,0)["survived"])
        self.assertFalse(s.order(book,60,101,1)["filled"])
        self.assertFalse(s.order(book,55,101,0)["filled"])
        self.assertGreater(s.order(book,60,101,0)["net"],0)
        self.assertTrue(s.order(market((1,100,1000,0)),60,101,0)["residual"])

    def test_peer_minimum(self):
        c=np.ones((10,8,2,2))
        c[:,3:]=0
        u=c.copy()
        c[9,0,0,0]=.9
        self.assertEqual(a.evaluate(c,u)["directional"]["valid"],0)
