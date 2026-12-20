import sqlite3
import unittest

from test_ws_paper import quote
from ws_bounce import BREAK,Feed,RULES,Variant
from ws_paper import DAY,STEP
from ws_replay import ledger


class BounceTests(unittest.TestCase):
    def setUp(self):
        def db():
            conn=sqlite3.connect(":memory:")
            self.addCleanup(conn.close)
            return conn
        self.trials={k:Variant(db(),k) for k in RULES}
        self.feed=Feed(db(),list(self.trials.values()))
        self.t=DAY+STEP
        for i in range(-900,0):
            self.update(i,101 if i<-120 else 100.)

    def update(self,sec,bid):
        t=self.t+sec*1000
        self.feed.tick(quote(t,bid),t+10)

    def test_strong_waits_for_confirmed_cached_and_current_readings(self):
        self.update(0,100.2)
        self.update(1,100.4)
        self.assertTrue(self.trials["account23"].state["pos"])
        self.assertIsNone(self.trials["strong"].state["pending"])
        self.update(5,100.4)
        self.assertEqual(self.trials["strong"].state["pending"]["t"],self.t+5000)
        self.update(6,100.4)
        self.assertTrue(all(v.state["pos"] for v in self.trials.values()))

    def test_break_requires_strictly_lower_price_and_later_book(self):
        self.update(0,100.4)
        self.update(1,100.4)
        self.update(2,100.)
        self.assertTrue(all("exit" not in v.state["pos"] for v in self.trials.values()))
        self.update(3,99.99)
        for key in ("break","both"):
            self.assertEqual(self.trials[key].state["pos"]["reason"],BREAK)
        self.update(4,99.95)
        for key in ("break","both"):
            trade,=ledger(self.trials[key])
            self.assertEqual(trade[3:6],[self.t+3000,self.t+4000,BREAK])
        self.assertTrue(self.trials["account23"].state["pos"])
        self.assertTrue(self.trials["strong"].state["pos"])

    def test_stop_overrides_break_and_gap_invalidates_pending(self):
        self.update(0,100.4)
        self.feed.gap("SOL",self.t+500,"gap")
        self.update(1,100.4)
        self.assertTrue(all(v.state["pos"] is None for v in self.trials.values()))
        self.t+=2*STEP
        for i in range(-900,0):
            self.update(i,101 if i<-120 else 100.)
        self.update(0,100.4)
        self.update(1,100.4)
        self.update(2,98.)
        self.assertTrue(all(v.state["pos"]["reason"]=="Stop-loss" for v in self.trials.values()))

    def test_only_held_pair_outage_marks_open_exposure(self):
        self.update(0,100.2)
        self.update(1,100.2)
        self.feed.gap("ADA",self.t+1050,"other")
        self.assertTrue(all(not v.interruptions for v in self.trials.values()))
        self.feed.gap("SOL",self.t+1100,"held")
        self.assertEqual(self.trials["account23"].interruptions,[self.t+1000])
        self.assertEqual(self.trials["strong"].interruptions,[])
        self.update(2,99.99)
        self.assertEqual(self.trials["break"].state["pos"]["reason"],BREAK)
