import json
import unittest

from liquidity import RULES,settle
from market import STEP
from test_liquidity import quote

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from rebound_flow import observe
    from second_replay import Trial,fill,MARKETS
    from test_seconds import candle


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.state={"positions":{},"cash":10000.}
        self.t=20*STEP

    def step(self,ms,seq,due=False,*,volume=3000000,depth=300,stop=False,retry=True):
        s=quote(seq)
        s.time=self.t+ms
        s.bids=[(99.99,depth)]
        s.volume=volume
        return settle(self.state,{"BTC":s},["BTC"] if due else [],s.time,["BTC"] if stop else [],
                      staged=True,early=True,retry=retry,limits={"BTC":5000.},rsi_values={"BTC":60},
                      trend=True)

    def test_partial_is_retried_only_once_with_original_budget(self):
        self.step(10000,1,True,depth=50)
        pos=self.state["positions"]["BTC"]
        first=pos["cost"]
        self.assertAlmostEqual(pos["retry"]["left"],2000-first)
        self.assertFalse(self.step(59000,2))
        self.assertFalse(self.step(61000,1))
        self.state=json.loads(json.dumps(self.state))
        second=self.step(70000,3)[0]
        self.assertEqual(second[1],"BUY")
        self.assertAlmostEqual(second[3]+first,2000.)
        self.assertAlmostEqual(self.state["cash"],8000.)
        self.assertFalse(self.step(90000,4))
        self.assertNotIn("retry",self.state["positions"]["BTC"])
        sold=self.step(130000,5,stop=True)[0]
        self.assertAlmostEqual(self.state["cash"],10000.+sold[4])

    def test_volume_cap_cannot_be_bypassed(self):
        self.step(8000,1,True,depth=50,volume=750000)
        self.step(65000,2)
        self.assertAlmostEqual(10000-self.state["cash"],1000*RULES.costs.buy)

    def test_stop_preempts_second_purchase_even_for_partial_sale(self):
        self.step(8000,1,True,depth=50)
        self.assertEqual(self.step(70000,2,stop=True,depth=1)[0][1],"SELL")
        self.assertNotIn("retry",self.state["positions"]["BTC"])
        self.assertEqual(self.step(80000,3)[0][1],"SELL")
        self.assertFalse(self.state["positions"])

    def test_deadline_and_failed_second_attempt(self):
        for ms in (120000,69000):
            self.setUp()
            self.step(9000,1,True,depth=50)
            self.step(ms,2,depth=.01)
            self.assertNotIn("retry",self.state["positions"]["BTC"])
            self.assertFalse(self.step(ms+5000,3))

    def test_no_retry_for_old_account_full_buy_or_late_entry(self):
        for ms,depth,retry in ((9000,50,False),(9000,300,True),(70000,50,True)):
            self.setUp()
            self.step(ms,1,True,depth=depth,retry=retry)
            self.assertNotIn("retry",self.state["positions"]["BTC"])


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ConfirmationTests(unittest.TestCase):
    def test_observe_only_closed_candles(self):
        a=np.full((6,105),100.)
        a[5]=40
        a[1:4,99]=[103,99,102]
        value=observe(a,100)
        self.assertTrue(value.accept("absorb"))
        self.assertFalse(value.accept("buyers"))
        a[:,100:]=np.nan
        self.assertEqual(observe(a,100),value)
        a[5,99]=60
        self.assertTrue(observe(a,100).accept("turn"))
        self.assertFalse(observe(a,100).accept("absorb"))

    def test_split_releases_second_half_after_one_minute(self):
        ticks=[candle(qty=5000)]*180
        bars=[candle(qty=6000)]*301
        _,log=fill(ticks,bars,Trial(10,120,split=True),2000.,MARKETS[0],False)
        self.assertEqual(log[:2],[10,70])
        self.assertAlmostEqual(log[5],2000.)
        ticks[69]=candle(85)
        _,log=fill(ticks,bars,Trial(10,120,split=True),2000.,MARKETS[0],False)
        self.assertEqual(log[7],"stop")
        self.assertAlmostEqual(log[5],1000.)
        with self.assertRaises(ValueError):
            Trial(10,60,split=True)
