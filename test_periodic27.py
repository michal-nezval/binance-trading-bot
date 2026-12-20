import json
import unittest
from unittest.mock import patch
import numpy as np

from periodic27_data import ASSETS,STEP,LOOKBACK,indicators,targets,HORIZONS,stamp
from periodic27 import decide,edge,replay,split,CAPITAL
import periodic27_watch as watch


def bars(n):
    a = np.tile([100.,102.,99.,101.,100000.,60000.,128.],(n,len(ASSETS),1))
    a[:,:,3] += np.random.default_rng(42).uniform(-.9,.9,(n,len(ASSETS)))
    return a


def quotes(t):
    return [(t,100.,100.01,10000.,10000.,300.)]*len(ASSETS)


class Continuous(unittest.TestCase):
    def test_feature_parity_and_future_independence(self):
        x = bars(120)
        history = indicators(x)
        np.testing.assert_array_equal(history[-1],indicators(x[-LOOKBACK:])[0])
        x[100:]*=2
        np.testing.assert_array_equal(history[:5],indicators(x)[:5])
        with self.assertRaises(ValueError):
            indicators(x[:95])

    def test_labels_and_year_purge(self):
        fills = np.ones((120,8,2,3))
        fills[4,0,0,0] = 1.04
        y = targets(fills)
        self.assertAlmostEqual(y[0,0],100.)
        self.assertTrue(np.isnan(y[-max(HORIZONS):]).all())
        t = stamp("2025-01-01")+np.arange(-110,10,dtype=np.int64)*STEP
        train,test = split(t,np.ones((120,8,2)),y,2025)
        self.assertEqual(train[:,0].sum(),14)
        self.assertEqual(test.sum(),10)
        self.assertFalse(train[test].any())

    def test_cost_band_hold_switch_and_sell(self):
        p = np.zeros(8)
        p[1] = edge()
        self.assertEqual(decide(p,None)[0],"cash")
        p[1] += 1
        self.assertEqual(decide(p,None)[:2],("buy",1))
        p[2] = p[1]+edge()-.01
        self.assertEqual(decide(p,1)[0],"hold")
        p[2] += .02
        self.assertEqual(decide(p,1),("sell",1,"alternative"))
        self.assertEqual(decide(p,1,True)[2],"risk")
        p[1] = -1
        self.assertEqual(decide(p,1)[2],"outlook")

    def test_no_mandatory_sale_or_midnight_reset(self):
        t = stamp("2024-12-31")+np.arange(128,dtype=np.int64)*STEP
        p = np.zeros((128,8))
        p[:,2] = 65.
        marks = np.full((128,8),100.)
        fills = np.tile([100.,1e6,1e6],(128,8,2,1))
        buys,tx,curve,held,*_ = replay(t,p,marks,fills)
        self.assertEqual((len(buys),len(tx),held),(1,0,2))
        self.assertLess(curve[-1],CAPITAL)
        self.assertEqual(replay(t,p,marks,fills,cap=4)[1][0][3],"time")
        p[-1,2] = -4
        self.assertEqual(replay(t,p,marks,fills)[1][0][4],31.75)
        t[-1]+=STEP
        with self.assertRaises(ValueError):
            replay(t,p,marks,fills)

    def test_paper_restart_later_fill_and_stale_price(self):
        t = stamp("2026-12-20")
        s = watch.initial(t,"test")
        s["pending"] = dict(time=t,index=0,action="buy")
        watch.settle(s,quotes(t+59999),t+59999)
        self.assertIsNone(s["pos"])
        s = json.loads(json.dumps(s))
        watch.settle(s,quotes(t+60000),t+60000)
        watch.settle(s,quotes(t+120000),t+120000)
        self.assertEqual(len(s["trades"]),1)
        s["pending"] = dict(time=t+STEP,index=0,action="sell")
        watch.settle(s,quotes(t+STEP+70000),t+STEP+70000)
        self.assertIsNone(s["pos"])
        self.assertLess(s["cash"],CAPITAL)
        s["pending"] = dict(time=t+2*STEP,index=1,action="buy")
        watch.settle(s,quotes(t+3*STEP),t+3*STEP)
        self.assertIsNone(s["pending"])
        self.assertEqual(s["skipped"],1)

    def test_no_duplicate_decisions_no_stale_buy(self):
        t = stamp("2026-12-20")
        s = watch.initial(t,"test")
        model = unittest.mock.Mock()
        model.predict.return_value = np.array([45.]+[0.]*7)
        with patch.object(watch,"snapshot",return_value=quotes(t)),patch.object(watch,"history",return_value=bars(96)):
            watch.step(s,model,None,t)
            watch.step(s,model,None,t+1000)
        self.assertEqual(len(s["actions"]),1)
        self.assertIsNotNone(s["pending"])
        db = unittest.mock.Mock()
        db.execute.return_value.fetchone.return_value = quotes(t)[0]
        with self.assertRaises(ValueError):
            watch.step(s,model,db,t+STEP)
        self.assertFalse(s["trades"])
        with patch.object(watch,"snapshot",return_value=quotes(t+STEP)),patch.object(watch,"history",side_effect=ValueError):
            with self.assertRaises(ValueError):
                watch.step(s,model,None,t+STEP)
        self.assertIsNone(s["pos"])
        self.assertEqual(len(s["actions"]),1)
