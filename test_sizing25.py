import math
import sqlite3
import unittest
from unittest.mock import patch

import numpy as np

from sizing25 import fraction,points,volatility,TARGET
from sizing25_replay import Sized
from sizing25_minutes import signal_vol
from sizing25_review import effect
from test_ws_paper import quote
from ws_minutes import Rule,simulate
from ws_paper import Trial,BUY,LIMIT,MIN,STEP,DAY


class SizingTests(unittest.TestCase):
    def setUp(self):
        self.t=DAY+STEP
        self.window=[(self.t-i*MIN,100 if i else 98,.65) for i in range(14,-1,-1)]
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_limit_cap(self):
        self.assertEqual(fraction("adaptive",0),LIMIT)
        self.assertEqual(fraction("adaptive",TARGET),LIMIT)
        self.assertAlmostEqual(fraction("adaptive",2*TARGET),LIMIT/2)
        self.assertAlmostEqual(fraction("fixed",.1),LIMIT*.75)
        for v in [-1,math.inf,math.nan]:
            with self.assertRaises(ValueError):
                fraction("adaptive",v)
        for prices in ([100]*14,[1]*14+[0],[1]*14+[math.nan]):
            with self.assertRaises(ValueError):
                volatility(prices)

    def test_prior_quotes_only(self):
        history=self.window.copy()
        history.insert(3,(history[2][0]+1,200,.55))
        p=points(history,self.t)
        self.assertEqual([x[:2] for x in self.window],p)
        self.assertAlmostEqual(volatility([bid for _,bid in p]),-math.log(.98))
        with self.assertRaises(ValueError):
            points(history[1:],self.t)
        with self.assertRaises(ValueError):
            points(history+[(self.t+1,200,.55)],self.t)
        history[0]=(history[0][0]-15001,110,.55)
        with self.assertRaises(ValueError):
            points(history,self.t)

    def test_stored_volatility_controls_only_notional(self):
        trial=Sized(self.db,"adaptive")
        trial.history["SOL"]=self.window
        trial.metrics["SOL"]={}
        trial.processed=self.t+5
        trial.state["day"]=self.t//DAY
        r=dict(quote(self.t,98),flow=dict(ready=True,buy=2,sell=1))
        trial.request(r,{},"reason")
        self.assertTrue(trial.state["pending"])
        self.window.append((self.t+1100,150,.9))
        trial.processed=self.t+1105
        trial.decide(quote(self.t+1100,150))
        self.assertAlmostEqual(trial.state["pos"]["cost"],125*TARGET/abs(math.log(.98)))
        self.assertEqual(trial.state["pos"]["deadline"],self.t+1100+60*MIN)

    def test_liquidity_and_invalid_limit(self):
        trial=Trial(self.db)
        r=dict(quote(self.t),buyers=500)
        with patch.object(trial,"position_limit",return_value=LIMIT+.0001):
            with self.assertRaises(ValueError):
                trial.buy(r)
        self.assertEqual(trial.state["cash"],10000.)
        trial.buy(r)
        self.assertAlmostEqual(trial.state["pos"]["cost"],50*BUY)

    def test_minute_fill_and_no_future_data(self):
        b=np.full((1,1440,8),100.)
        b[:,:,5]=20000
        b[0,14,3]=98
        vol=signal_vol(b,14,0)
        b[0,15:,3]=99
        self.assertEqual(vol,signal_vol(b,14,0))
        def run(sizing=None):
            return simulate(b,[(14,0)],Rule("normal"),10000,0,sizing=sizing)[0]
        self.assertEqual(run(),run(lambda i,a:LIMIT))
        self.assertAlmostEqual(run(lambda i,a:fraction("adaptive",signal_vol(b,i,a)))[0][6],125*TARGET/vol)
        with self.assertRaises(ValueError):
            run(lambda i,a:LIMIT*2)
        with self.assertRaises(ValueError):
            signal_vol(b,13,0)

    def test_paired_resampling(self):
        control=[dict(day="2026-03-0"+str(i),cost=100,net=i-3,risk=i) for i in range(2,7)]
        scaled=[dict(r,cost=50,net=r["net"]/2,risk=r["risk"]/2) for r in control]
        for field in ("cost","risk"):
            result=effect(scaled,control,False,field)
            self.assertEqual((result["low"],result["extra"],result["high"]),(0.,0.,0.))
        self.assertEqual(effect(scaled,control,True)["blocks"],1)
        with self.assertRaises(ValueError):
            effect(scaled,control[::-1],False)
        self.assertIsNone(effect([dict(scaled[0],cost=0)],control[:1],False)["extra"])
