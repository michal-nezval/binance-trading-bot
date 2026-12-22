import unittest
from types import SimpleNamespace
import numpy as np
import joint164 as j


class Reservation(unittest.TestCase):
    def decision(self,last=20,asset="ETH",loss=0,limit=500):
        marks=np.zeros(20)
        marks[16:]=loss
        held=[("BTC",limit,SimpleNamespace(first=16,last=last,net=loss))]
        return j.available(10000.,10000.,0.,held,marks,20,asset)

    def test_same_minute_sale(self):
        self.assertEqual(self.decision(asset="BTC"),(0.,"same_asset"))
        self.assertEqual(self.decision(last=19,asset="BTC",loss=-50),(1990.,"free"))

    def test_reserved(self):
        self.assertEqual(self.decision(loss=-50),(1490.,"partial"))
        self.assertEqual(self.decision(loss=100),(1500.,"partial"))
        self.assertEqual(self.decision(limit=2000),(0.,"budget"))
        self.assertEqual(self.decision(loss=-201),(0.,"drawdown"))

    def test_overlap(self):
        acc=j.e.q.Account("reserve","normal",diagnostics=False)
        growth={"d":["ETH","BTC"]}
        shocks={"d":dict(immediate=20,asset="ADA")}
        def fill(d,k,kind,cap,cost):
            if k=="BTC":
                return None
            start=16 if kind=="growth" else 21
            return SimpleNamespace(first=start,last=25,marks=np.full(26-start,-10.),
                                   paid=100.,net=-10.,gross=-9.,fees=1.,slip=0.,left=0.)
        j.apply(acc,"d",growth,shocks,fill)
        self.assertEqual(acc.sales,[("d",20,"ADA",1498.,"partial")])
        self.assertEqual(acc.cash,9980.)
        j.verify(acc,["d"],growth,shocks)
        acc.sales[0]=("d",20,"ADA",1500.,"partial")
        with self.assertRaises(ValueError):
            j.verify(acc,["d"],growth,shocks)
