import unittest
from unittest.mock import patch
from hashlib import sha256

import numpy as np

from calibration30 import features, analyze
from exits import Order, MARKETS
from hour29 import H, STEP, fit, target, train, stamp
from periodic27_data import indicators, LOOKBACK, NAMES
from review28 import reconcile
from second_replay import Trial, fill, COUNT
from transfer28 import quarters, capped, CAP
from usdc28 import verify


class Transfer(unittest.TestCase):
    def test_hash_and_name(self):
        body = b"abc"
        h = sha256(body).hexdigest()
        sig = (h+"  file.zip").encode()
        self.assertEqual(verify(body,sig,"file.zip"),h)
        with self.assertRaises(ValueError):
            verify(body+b"0",sig,"file.zip")
        with self.assertRaises(ValueError):
            verify(body,sig,"other.zip")

    def test_inactive_minutes_do_not_move_ohlc(self):
        m = np.tile([5.,5.,5.,5.,0.,0.,0.,0.],(30,1))
        m[3] = [9.,11.,8.,10.,1.,10.,3.,5.]
        m[7] = [10.,15.,9.,14.,1.,14.,6.,7.]
        q = quarters(m)
        np.testing.assert_array_equal(q[:,0],[9,15,8,14,24,12,9])
        np.testing.assert_array_equal(q[:,1],[5,5,5,5,0,0,0])
        m[4,5] = np.nan
        with self.assertRaises(ValueError):
            quarters(m)

    def test_shared_budget(self):
        batch = [Order(a,0,1,1e6,w) for a,w in (("ADAUSDC",.1),("BTCUSDC",.3))]
        self.assertAlmostEqual(sum(o.weight for o in capped(batch,CAP)),CAP)
        self.assertAlmostEqual(capped(batch,CAP)[0].weight,CAP/4)
        self.assertEqual(capped(batch,None),batch)

    def test_no_fill_with_no_buy_volume(self):
        ticks = np.tile([1.,1.,1.,1.,10000.,1.,10000.,0.],(COUNT,1))
        _,trade = fill(ticks,ticks,Trial(10,60,True,True),125,MARKETS[0],False)
        self.assertEqual(trade[-3:],["skip",0.,0.])

    def test_reject_concentration_and_missing_ledger(self):
        log = [dict(cost=100,planned_utc=f"2026-03-{i:02d}",net=1,residual=0) for i in range(1,31)]
        s = dict(trades=30,active_days=30,net=30,dd=.01,return_2026=.003,net_replay_ex3=27,
                 removed="2026-03-01 2026-03-02 2026-03-03",unfinished=0,passed="1")
        self.assertTrue(reconcile(s,log))
        self.assertFalse(reconcile(dict(s,net_replay_ex3=0),log))
        self.assertFalse(reconcile(dict(s,dd=.02),log))
        with self.assertRaises(ValueError):
            reconcile(s,log[1:])


class Forecast(unittest.TestCase):
    def test_slopes(self):
        x = np.arange(60.).reshape(10,6)
        m = x.mean(axis=1,keepdims=True)
        np.testing.assert_allclose(fit(x,1-2*m-3*(x-m)),[1,-2,-3])
        np.testing.assert_allclose(fit(x,x)[1:],[0,0])

    def test_gaps_and_empty_endpoints(self):
        t = np.arange(40)*STEP
        f = np.ones((40,8,2,3))
        f[H,:,0,0]=1.01
        np.testing.assert_allclose(target(t,f)[0],100.)
        f[H,1,0,2]=0
        self.assertTrue(np.isnan(target(t,f)[[0,H]]).all())
        t[10:]+=STEP
        self.assertTrue(np.isnan(target(t,f)[1:10]).all())
        self.assertTrue(np.isnan(target(t,f)[-H:]).all())

    @patch("hour29.YEARS",(2026,))
    def test_year_boundary(self):
        t = stamp("2026-01-01")+np.arange(-60,30)*STEP
        x = np.random.default_rng(42).normal(size=(90,8))
        f = np.ones((90,8,2,3))
        before = train(t,x,f)
        f[60:,:,0,0] *= 2
        x[60:] *= 3
        self.assertEqual(train(t,x,f),before)

    def test_chunk_boundary_and_future_independence(self):
        b = np.tile([10.,12.,8.,11.,1e5,5e4,10.],(LOOKBACK+4098,8,1))
        x = features(b)
        b[-2:]*=2
        changed = features(b)
        np.testing.assert_array_equal(changed[:-1],x[:-1])
        np.testing.assert_array_equal(changed[-1],indicators(b[-LOOKBACK-1:-1])[0])
        self.assertFalse(np.array_equal(changed[-1],x[-1]))

    def test_missing_target_is_reported(self):
        t = stamp("2026-01-01")+np.arange(100)*STEP
        x = np.zeros((100,8,len(NAMES)))
        p = np.zeros((100,8))
        p[:,1] = 50
        f = np.ones((100,8,2,3))
        f[96,1,0,2] = 0
        row = analyze("USDC",t,x,p,f)[10]
        self.assertEqual(row[3:8],[100,3,1,50.,0.])


if __name__=="__main__":
    unittest.main()
