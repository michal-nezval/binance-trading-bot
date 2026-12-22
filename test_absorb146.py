import unittest
import numpy as np
import absorb146 as h
import audit146 as a


class Demand(unittest.TestCase):
    def setUp(self):
        self.x=np.zeros((10,8,len(h.a.PRICE)),np.float32)
        self.x[3,1:3,h.a.PRICE.index("move_15m")]=np.log(.98)
        self.x[4,1:3,h.a.PRICE.index("pressure_5m")]=[-.4,-.5]
        self.x[4,1:3,h.a.PRICE.index("quote_5m")]=np.log1p(100000)
        self.x[4,1:3,h.a.PRICE.index("active_fraction_5m")]=1.

    def test_selection(self):
        self.assertIsNone(h.choose(self.x[:4]))
        self.assertEqual(h.choose(self.x[:5]),(4,2))
        self.x[4,2,h.a.PRICE.index("active_fraction_5m")]=.8
        self.assertEqual(h.choose(self.x),(4,1))
        self.x[4,1,h.a.PRICE.index("move_5m")]=-.0001
        self.assertIsNone(h.choose(self.x))

    def test_snapshot(self):
        levels=np.array([[101+i,1,100-i,2] for i in range(5)],float).ravel()
        other=levels.copy()
        other[3]+=1.
        t=np.array([300000,600000],dtype=np.int64)
        for tag in ("confirmed","rejected","missing"):
            data=np.stack([levels,other])
            features=h.data.book.predictors(t,data)
            self.assertEqual(h.classify(features[-1]),tag)
            self.assertEqual(a.state(data),tag)
            if tag=="confirmed":
                other[3]=.1
            else:
                other[:]=np.nan

    def test_non_overlapping_windows(self):
        self.x[3,:,h.a.PRICE.index("move_15m")]=0.
        self.x[4,:,h.a.PRICE.index("move_15m")]=-.05
        self.assertIsNone(h.choose(self.x))

    def test_btc_and_control_on_same_clock(self):
        day=h.DAYS[0]
        v=h.calendar({day:dict(minute=20,asset="ETH",state="confirmed")})[day]
        self.assertEqual(v["btc"],(20,0))
        self.assertEqual(v["base"],v["confirmed"])
        self.assertNotIn("rejected",v)
