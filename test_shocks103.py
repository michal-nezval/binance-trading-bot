import unittest
import numpy as np
import rebound103 as r


class Shocks(unittest.TestCase):
    def test_strictly_prior_and_fixed_asset(self):
        x=np.full((288,8),100.)
        valid=np.ones_like(x,bool)
        x[3,:4]=97
        x[3,1]=95
        x[4]=x[3]*1.005
        x[4,1]=94
        x[5]=x[4]*1.006
        x[50,:]=10
        ev=r.s.event(x,valid)
        self.assertEqual(ev["asset"],r.m.ASSETS[1])
        self.assertEqual(ev["immediate"],20)
        self.assertEqual(ev["confirmed"],30)
        self.assertIsNone(r.s.event(x[:5],valid[:5])["confirmed"])
        valid[0,0]=False
        self.assertIsNone(r.s.event(x[:4],valid[:4]))

    def test_late_event_and_timeout(self):
        x=np.full((288,8),100.)
        mask=np.ones_like(x,bool)
        x[267:]=90
        self.assertIsNone(r.s.event(x,mask))
        x[266]=90
        x[270:]=95
        self.assertIsNone(r.s.event(x,mask)["confirmed"])
        x[269]=95
        self.assertEqual(r.s.event(x,mask)["confirmed"],1350)

    def test_proxy_price_and_volume(self):
        x=np.zeros((1440,8))
        x[:,3]=100.
        x[1,4:8]=[10,1000,1,500]
        x[3,4:8]=[12,1440,1,0]
        market=r.minutes(x)
        buy=market.buy.take(1,2,125,.01)
        self.assertEqual(buy.used,5)
        self.assertAlmostEqual(buy.got,.05)
        sale=market.sell.take(1,np.array([2,3,4]),.08,.01)
        np.testing.assert_allclose(sale.got,[5,5,8.6])
        np.testing.assert_array_equal(sale.last_us//r.o.f.MINUTE,[1,1,3])
        x[1439,4:8]=[12,1440,1,0]
        late=r.minutes(x).sell.take(1439,1440,.08,.01)
        self.assertEqual(int(late.last_us),1439*r.o.f.MINUTE)
